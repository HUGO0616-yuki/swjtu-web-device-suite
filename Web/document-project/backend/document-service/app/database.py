"""
Document Backend - 数据库连接
"""
from sqlalchemy import create_engine, inspect, text
from sqlalchemy.orm import declarative_base, sessionmaker, Session
from typing import Generator

from app.config import settings

# 创建数据库引擎
engine = create_engine(
    settings.DATABASE_URL,
    pool_size=settings.DATABASE_POOL_SIZE,
    max_overflow=settings.DATABASE_MAX_OVERFLOW,
    pool_pre_ping=True,
    pool_recycle=3600,
    echo=settings.DEBUG,
)

# 创建会话工厂
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)

# 创建基类
Base = declarative_base()

DEFAULT_ARCHIVE_PROJECT_NAME = "历史文档归档"
DEFAULT_FOLDER_NAME = "默认文件夹"
DEFAULT_FOLDER_PATH_KEY = "default"
CRITICAL_TABLES = (
    "schema_migrations",
    "documents",
    "projects",
    "storage_disks",
    "project_members",
    "folders",
    "approval_records",
    "operation_logs",
)

from app.models import (  # noqa: E402
    ApprovalRecord,
    BackupRecord,
    CategoryApplication,
    CategoryPermission,
    Document,
    DocumentCategory,
    DocumentDownload,
    DocumentFavorite,
    DocumentFieldValue,
    DocumentTemplate,
    DocumentVersion,
    DocumentView,
    Folder,
    MemberRequest,
    Notification,
    OperationLog,
    Project,
    ProjectMember,
    StorageDisk,
    TemplateField,
)


def _has_column(inspector, table_name: str, column_name: str) -> bool:
    return any(column["name"] == column_name for column in inspector.get_columns(table_name))


def _ensure_mysql_schema_compatibility():
    if engine.dialect.name != "mysql":
        return

    with engine.begin() as connection:
        inspector = inspect(connection)

        if inspector.has_table("documents"):
            if not _has_column(inspector, "documents", "folder_id"):
                connection.execute(text("ALTER TABLE documents ADD COLUMN folder_id BIGINT NULL"))
            if not _has_column(inspector, "documents", "is_backed_up"):
                connection.execute(text("ALTER TABLE documents ADD COLUMN is_backed_up BOOLEAN NOT NULL DEFAULT FALSE"))
            if not _has_column(inspector, "documents", "backed_up_at"):
                connection.execute(text("ALTER TABLE documents ADD COLUMN backed_up_at DATETIME NULL"))
            if not _has_column(inspector, "documents", "backup_disk_id"):
                connection.execute(text("ALTER TABLE documents ADD COLUMN backup_disk_id BIGINT NULL"))

            status_row = connection.execute(text("SHOW COLUMNS FROM documents LIKE 'status'")).mappings().first()
            status_type = str(status_row["Type"]).lower() if status_row else ""
            if "approved" not in status_type or "published" in status_type:
                connection.execute(text(
                    "ALTER TABLE documents MODIFY COLUMN status "
                    "ENUM('draft','pending_approval','approved','published','rejected') "
                    "NOT NULL DEFAULT 'pending_approval'"
                ))
            connection.execute(text("UPDATE documents SET status = 'approved' WHERE status = 'published'"))
            if "published" in status_type or "approved" not in status_type:
                connection.execute(text(
                    "ALTER TABLE documents MODIFY COLUMN status "
                    "ENUM('draft','pending_approval','approved','rejected') "
                    "NOT NULL DEFAULT 'pending_approval'"
                ))

        inspector = inspect(connection)
        if inspector.has_table("member_requests") and not _has_column(inspector, "member_requests", "requested_role"):
            connection.execute(text(
                "ALTER TABLE member_requests "
                "ADD COLUMN requested_role ENUM('member','project_admin') "
                "NOT NULL DEFAULT 'member'"
            ))

        inspector = inspect(connection)
        if inspector.has_table("storage_disks"):
            if not _has_column(inspector, "storage_disks", "is_default"):
                connection.execute(text("ALTER TABLE storage_disks ADD COLUMN is_default BOOLEAN NOT NULL DEFAULT FALSE"))
            if not _has_column(inspector, "storage_disks", "is_backup"):
                connection.execute(text("ALTER TABLE storage_disks ADD COLUMN is_backup BOOLEAN NOT NULL DEFAULT FALSE"))


def _validate_critical_tables() -> None:
    inspector = inspect(engine)
    missing_tables = [table_name for table_name in CRITICAL_TABLES if not inspector.has_table(table_name)]
    if missing_tables:
        raise RuntimeError(
            "数据库缺少关键表，需先执行迁移/初始化: " + ", ".join(missing_tables)
        )


def _validate_schema_version() -> None:
    required_version = settings.REQUIRED_SCHEMA_VERSION
    with engine.connect() as connection:
        row = connection.execute(text("""
            SELECT version
            FROM schema_migrations
            WHERE status = 'success'
            ORDER BY version DESC
            LIMIT 1
        """)).mappings().first()

    current_version = row["version"] if row else None
    if current_version is None or current_version < required_version:
        raise RuntimeError(
            f"数据库版本过旧，当前版本={current_version or '无'}，要求至少 {required_version}。"
            " 请先执行迁移/初始化。"
        )


def _ensure_runtime_data_compatibility(db: Session) -> None:
    """Fill historical gaps for projects, folders and orphan documents."""

    def ensure_project_member(project: Project, user_id: int) -> None:
        existing = db.query(ProjectMember).filter(
            ProjectMember.project_id == project.id,
            ProjectMember.user_id == user_id
        ).first()
        if existing is None:
            db.add(ProjectMember(project_id=project.id, user_id=user_id, role="admin"))

    def ensure_default_folder(project: Project) -> Folder:
        folder = db.query(Folder).filter(
            Folder.project_id == project.id,
            Folder.parent_id.is_(None),
            Folder.name == DEFAULT_FOLDER_NAME
        ).first()
        if folder is None:
            folder = Folder(
                project_id=project.id,
                parent_id=None,
                name=DEFAULT_FOLDER_NAME,
                path_key=DEFAULT_FOLDER_PATH_KEY,
                target_count=0,
                cap_count=1000,
                status="active",
                created_by=project.created_by
            )
            db.add(folder)
            db.flush()
        return folder

    # Ensure each project creator is at least an admin member of their own project.
    projects = db.query(Project).all()
    for project in projects:
        ensure_project_member(project, project.created_by)
    db.flush()

    # Move orphan documents into a generated archive project when possible.
    orphan_documents = db.query(Document).filter(Document.project_id.is_(None)).all()
    if orphan_documents:
        archive_project = db.query(Project).filter(Project.name == DEFAULT_ARCHIVE_PROJECT_NAME).first()
        if archive_project is None:
            disk = db.query(StorageDisk).filter(StorageDisk.is_active == True).order_by(StorageDisk.id.asc()).first()
            if disk is not None:
                archive_project = Project(
                    name=DEFAULT_ARCHIVE_PROJECT_NAME,
                    description="系统自动创建的归档项目，用于承载升级前的历史文档。",
                    storage_disk_id=disk.id,
                    status="active",
                    created_by=1
                )
                db.add(archive_project)
                db.flush()
                ensure_project_member(archive_project, archive_project.created_by)

        if archive_project is not None:
            archive_folder = ensure_default_folder(archive_project)
            for document in orphan_documents:
                document.project_id = archive_project.id
                if document.folder_id is None:
                    document.folder_id = archive_folder.id

    # Ensure every project document belongs to a folder.
    project_ids = [
        project_id for project_id, in db.query(Document.project_id)
        .filter(Document.project_id.is_not(None), Document.folder_id.is_(None))
        .distinct()
        .all()
    ]
    for project_id in project_ids:
        project = db.query(Project).filter(Project.id == project_id).first()
        if project is None:
            continue
        default_folder = ensure_default_folder(project)
        db.query(Document).filter(
            Document.project_id == project_id,
            Document.folder_id.is_(None)
        ).update({"folder_id": default_folder.id}, synchronize_session=False)

    db.flush()

    # Rebuild folder counters so historical data matches the current model.
    folders = db.query(Folder).all()
    for folder in folders:
        folder.current_total_count = db.query(Document).filter(Document.folder_id == folder.id).count()
        folder.current_approved_count = db.query(Document).filter(
            Document.folder_id == folder.id,
            Document.status == "approved"
        ).count()

    db.commit()


def apply_schema_compatibility_repairs() -> None:
    _ensure_mysql_schema_compatibility()


def apply_runtime_data_repairs(db: Session) -> None:
    _ensure_runtime_data_compatibility(db)


def check_db_connection() -> bool:
    try:
        with engine.connect() as connection:
            connection.execute(text("SELECT 1"))
        return True
    except Exception:
        return False


def get_db() -> Generator[Session, None, None]:
    """
    获取数据库会话

    Yields:
        Session: 数据库会话
    """
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def init_db():
    """初始化数据库（创建所有表）"""
    should_run_repairs = settings.ENABLE_STARTUP_COMPAT_REPAIR or not settings.is_production_like()

    if not should_run_repairs:
        _validate_schema_version()
        _validate_critical_tables()
        return

    Base.metadata.create_all(bind=engine)
    apply_schema_compatibility_repairs()
    db = SessionLocal()
    try:
        apply_runtime_data_repairs(db)
    finally:
        db.close()

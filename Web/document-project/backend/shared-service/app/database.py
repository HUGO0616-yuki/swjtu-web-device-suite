"""
Shared Backend - 数据库连接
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
    pool_pre_ping=True,  # 检查连接有效性
    pool_recycle=3600,    # 1小时后回收连接
    echo=settings.DEBUG,  # 开发环境打印SQL
)

# 创建会话工厂
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)

# 创建基类
Base = declarative_base()
CRITICAL_TABLES = (
    "schema_migrations",
    "users",
    "roles",
    "user_roles",
    "operation_logs",
)

from app.models import OperationLog, Role, User, UserRole  # noqa: E402


def _has_column(inspector, table_name: str, column_name: str) -> bool:
    return any(column["name"] == column_name for column in inspector.get_columns(table_name))


def _ensure_mysql_schema_compatibility():
    if engine.dialect.name != "mysql":
        return

    with engine.begin() as connection:
        inspector = inspect(connection)

        if inspector.has_table("users"):
            if not _has_column(inspector, "users", "is_root"):
                connection.execute(text("ALTER TABLE users ADD COLUMN is_root BOOLEAN NOT NULL DEFAULT FALSE"))
            if not _has_column(inspector, "users", "failed_login_attempts"):
                connection.execute(text("ALTER TABLE users ADD COLUMN failed_login_attempts INT NOT NULL DEFAULT 0"))
            if not _has_column(inspector, "users", "locked_until"):
                connection.execute(text("ALTER TABLE users ADD COLUMN locked_until DATETIME NULL"))

        if inspector.has_table("operation_logs"):
            if not _has_column(inspector, "operation_logs", "project_id"):
                connection.execute(text("ALTER TABLE operation_logs ADD COLUMN project_id BIGINT NULL"))
            if not _has_column(inspector, "operation_logs", "resource_type"):
                connection.execute(text("ALTER TABLE operation_logs ADD COLUMN resource_type VARCHAR(50) NULL"))
            if not _has_column(inspector, "operation_logs", "resource_id"):
                connection.execute(text("ALTER TABLE operation_logs ADD COLUMN resource_id BIGINT NULL"))
            if not _has_column(inspector, "operation_logs", "resource_name"):
                connection.execute(text("ALTER TABLE operation_logs ADD COLUMN resource_name VARCHAR(255) NULL"))
            if not _has_column(inspector, "operation_logs", "details"):
                connection.execute(text("ALTER TABLE operation_logs ADD COLUMN details TEXT NULL"))
            if not _has_column(inspector, "operation_logs", "request_id"):
                connection.execute(text("ALTER TABLE operation_logs ADD COLUMN request_id VARCHAR(64) NULL"))

        if inspector.has_table("roles"):
            connection.execute(text(
                "INSERT INTO roles (name, code, description, level, is_system) "
                "VALUES "
                "('Root超级管理员', 'root_super_admin', '系统最高权限管理员', 200, 1), "
                "('项目管理员', 'projects_admin', '项目管理员', 50, 1), "
                "('普通用户', 'user', '普通用户', 1, 1) "
                "ON DUPLICATE KEY UPDATE updated_at = NOW()"
            ))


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


def apply_schema_compatibility_repairs() -> None:
    _ensure_mysql_schema_compatibility()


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

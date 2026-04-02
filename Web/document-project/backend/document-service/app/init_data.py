"""
Document Service 数据库初始化数据脚本
运行方式: python -m app.init_data

功能:
1. 初始化存储硬盘配置
2. 创建默认项目（容纳历史数据）
3. 迁移历史文档到默认项目
4. 验证迁移数据完整性
"""
from sqlalchemy.orm import Session
from sqlalchemy import text
from app.database import (
    SessionLocal,
    engine,
    Base,
    apply_schema_compatibility_repairs,
    apply_runtime_data_repairs,
)
from app.models import StorageDisk
from app.models.project import Project, ProjectMember
from app.models.notification import Notification


def init_storage_disks(db: Session):
    """初始化存储硬盘配置"""
    # 默认硬盘配置（根据实际部署情况修改）
    disks_data = [
        {"name": "disk1", "mount_path": "/disk1", "total_space": 1024 * 1024 * 1024 * 1024},  # 1TB
        {"name": "disk2", "mount_path": "/disk2", "total_space": 1024 * 1024 * 1024 * 1024},
        {"name": "disk3", "mount_path": "/disk3", "total_space": 1024 * 1024 * 1024 * 1024},
        {"name": "disk4", "mount_path": "/disk4", "total_space": 1024 * 1024 * 1024 * 1024},
        {"name": "disk5", "mount_path": "/disk5", "total_space": 1024 * 1024 * 1024 * 1024},
        {"name": "disk6", "mount_path": "/disk6", "total_space": 1024 * 1024 * 1024 * 1024},
    ]

    for disk_data in disks_data:
        existing = db.query(StorageDisk).filter(StorageDisk.name == disk_data["name"]).first()
        if not existing:
            disk = StorageDisk(**disk_data)
            db.add(disk)
            print(f"[INFO] 创建硬盘配置: {disk_data['name']} ({disk_data['mount_path']})")

    db.commit()


def get_or_create_default_project(db: Session, super_admin_id: int = 1) -> Project:
    """
    创建或获取默认项目（用于容纳历史数据）

    Args:
        db: 数据库会话
        super_admin_id: 超级管理员用户ID

    Returns:
        默认项目对象
    """
    DEFAULT_PROJECT_NAME = "历史文档归档"

    # 检查是否已存在默认项目
    existing = db.query(Project).filter(Project.name == DEFAULT_PROJECT_NAME).first()
    if existing:
        print(f"[INFO] 默认项目已存在: {existing.name} (ID: {existing.id})")
        return existing

    # 获取第一个可用的硬盘
    disk = db.query(StorageDisk).filter(StorageDisk.is_active == True).first()
    if not disk:
        print("[WARNING] 没有可用的硬盘配置，跳过创建默认项目")
        return None

    # 创建默认项目
    project = Project(
        name=DEFAULT_PROJECT_NAME,
        description="系统自动创建的默认项目，用于归档历史文档。此项目中的文档来自系统升级前的历史数据。",
        storage_disk_id=disk.id,
        status="active",
        created_by=super_admin_id
    )
    db.add(project)
    db.flush()

    print(f"[INFO] 创建默认项目: {project.name} (ID: {project.id})")
    db.commit()

    return project


def migrate_historical_documents(db: Session, default_project_id: int, super_admin_id: int = 1) -> dict:
    """
    迁移历史文档到默认项目

    将 project_id 为 NULL 的文档迁移到默认项目中

    Args:
        db: 数据库会话
        default_project_id: 默认项目ID
        super_admin_id: 超级管理员用户ID

    Returns:
        迁移统计信息
    """
    stats = {
        "total_found": 0,
        "migrated": 0,
        "skipped": 0,
        "errors": 0
    }

    # 查询所有没有项目ID的文档
    result = db.execute(
        text("SELECT id, title, created_by FROM documents WHERE project_id IS NULL")
    )
    historical_docs = result.fetchall()
    stats["total_found"] = len(historical_docs)

    if stats["total_found"] == 0:
        print("[INFO] 没有需要迁移的历史文档")
        return stats

    print(f"[INFO] 发现 {stats['total_found']} 个历史文档需要迁移")

    # 批量更新文档的项目ID
    for doc in historical_docs:
        try:
            db.execute(
                text("UPDATE documents SET project_id = :project_id WHERE id = :doc_id"),
                {"project_id": default_project_id, "doc_id": doc[0]}
            )
            stats["migrated"] += 1
            print(f"  - 迁移文档: {doc[1]} (ID: {doc[0]})")
        except Exception as e:
            stats["errors"] += 1
            print(f"  - 迁移失败: {doc[1]} (ID: {doc[0]}), 错误: {str(e)}")

    db.commit()

    return stats


def verify_migration(db: Session, default_project_id: int) -> dict:
    """
    验证迁移数据完整性

    Args:
        db: 数据库会话
        default_project_id: 默认项目ID

    Returns:
        验证结果
    """
    results = {
        "project_exists": False,
        "document_count": 0,
        "orphan_documents": 0,
        "is_valid": True
    }

    # 检查项目是否存在
    project = db.query(Project).filter(Project.id == default_project_id).first()
    results["project_exists"] = project is not None

    if not project:
        results["is_valid"] = False
        print("[ERROR] 默认项目不存在")
        return results

    # 统计项目中的文档数量
    result = db.execute(
        text("SELECT COUNT(*) FROM documents WHERE project_id = :project_id"),
        {"project_id": default_project_id}
    )
    results["document_count"] = result.scalar()

    # 检查是否还有孤立文档（没有项目ID的文档）
    result = db.execute(
        text("SELECT COUNT(*) FROM documents WHERE project_id IS NULL")
    )
    results["orphan_documents"] = result.scalar()

    if results["orphan_documents"] > 0:
        results["is_valid"] = False
        print(f"[WARNING] 仍有 {results['orphan_documents']} 个孤立文档未迁移")

    # 打印验证结果
    print("\n" + "=" * 50)
    print("迁移验证结果:")
    print("=" * 50)
    print(f"  项目存在: {'是' if results['project_exists'] else '否'}")
    print(f"  项目中文档数: {results['document_count']}")
    print(f"  孤立文档数: {results['orphan_documents']}")
    print(f"  迁移完整性: {'通过' if results['is_valid'] else '失败'}")
    print("=" * 50)

    return results


def init_all():
    """执行所有初始化"""
    print("=" * 50)
    print("开始初始化 Document Service 数据库...")
    print("=" * 50)

    # 创建所有表
    Base.metadata.create_all(bind=engine)
    apply_schema_compatibility_repairs()
    print("[INFO] 数据库表创建/更新完成")

    db = SessionLocal()
    try:
        # 初始化硬盘配置
        print("\n[1/4] 初始化存储硬盘配置...")
        init_storage_disks(db)

        # 创建默认项目
        print("\n[2/4] 创建默认项目...")
        default_project = get_or_create_default_project(db, super_admin_id=1)

        # 迁移历史文档
        print("\n[3/4] 迁移历史文档...")
        if default_project:
            stats = migrate_historical_documents(db, default_project.id, super_admin_id=1)
            print(f"\n迁移统计:")
            print(f"  发现文档: {stats['total_found']}")
            print(f"  成功迁移: {stats['migrated']}")
            print(f"  跳过: {stats['skipped']}")
            print(f"  错误: {stats['errors']}")

        # 验证迁移
        print("\n[4/4] 验证数据完整性...")
        if default_project:
            verify_migration(db, default_project.id)

        print("\n[附加] 统一修复历史兼容数据...")
        apply_runtime_data_repairs(db)

        print("\n" + "=" * 50)
        print("数据库初始化完成!")
        print("=" * 50)
    finally:
        db.close()


if __name__ == "__main__":
    init_all()

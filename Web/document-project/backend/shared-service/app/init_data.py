"""
数据库初始化数据脚本
运行方式: python -m app.init_data
"""
from typing import Optional

from sqlalchemy.orm import Session
from app.database import SessionLocal, engine, Base, apply_schema_compatibility_repairs
from app.models.user import User, Role, UserRole
from app.core.security import get_password_hash
from app.config import settings


def _normalized(value: Optional[str]) -> Optional[str]:
    if value is None:
        return None
    value = value.strip()
    return value or None


def _resolve_bootstrap_identity(prefix: str) -> Optional[dict]:
    username = _normalized(getattr(settings, f"{prefix}_USERNAME", None))
    password = _normalized(getattr(settings, f"{prefix}_PASSWORD", None))

    if not username and not password:
        return None
    if not username or not password:
        raise RuntimeError(f"{prefix}_USERNAME 和 {prefix}_PASSWORD 必须同时配置")
    if len(password) < 12:
        raise RuntimeError(f"{prefix}_PASSWORD 长度至少需要 12 位")

    default_nickname = "超级管理员" if prefix == "BOOTSTRAP_ADMIN" else "ROOT超级管理员"
    default_email = "admin@example.com" if prefix == "BOOTSTRAP_ADMIN" else "root@example.com"

    return {
        "username": username,
        "password": password,
        "email": _normalized(getattr(settings, f"{prefix}_EMAIL", None)) or default_email,
        "nickname": _normalized(getattr(settings, f"{prefix}_NICKNAME", None)) or default_nickname,
    }


def _ensure_user_role(db: Session, user: User, role: Role) -> None:
    existing_link = db.query(UserRole).filter(
        UserRole.user_id == user.id,
        UserRole.role_id == role.id
    ).first()
    if existing_link is None:
        db.add(UserRole(user_id=user.id, role_id=role.id))


def init_roles(db: Session):
    """初始化角色数据"""
    roles_data = [
        {"name": "ROOT超级管理员", "code": "root_super_admin", "description": "系统最高权限管理员，可执行删除操作", "level": 200, "is_system": 1},
        {"name": "超级管理员", "code": "super_admin", "description": "系统超级管理员，拥有所有权限", "level": 100, "is_system": 1},
        {"name": "项目管理员", "code": "projects_admin", "description": "项目管理员，可管理所属项目成员与审批", "level": 50, "is_system": 1},
        {"name": "项目成员", "code": "project_member", "description": "项目成员，可上传和访问所属项目的文档", "level": 10, "is_system": 1},
        {"name": "普通用户", "code": "user", "description": "注册用户，需要申请加入项目", "level": 1, "is_system": 1},
    ]

    for role_data in roles_data:
        existing = db.query(Role).filter(Role.code == role_data["code"]).first()
        if not existing:
            role = Role(**role_data)
            db.add(role)
            print(f"[INFO] 创建角色: {role_data['name']}")

    db.commit()


def init_super_admin(db: Session):
    """创建默认超级管理员"""
    # 检查是否已存在超级管理员
    super_admin_role = db.query(Role).filter(Role.code == "super_admin").first()
    if not super_admin_role:
        print("[WARNING] 超级管理员角色不存在，请先运行 init_roles")
        return

    # 检查是否已有超级管理员用户
    existing_admin = db.query(UserRole).filter(UserRole.role_id == super_admin_role.id).first()
    if existing_admin:
        print("[INFO] 超级管理员已存在，跳过创建")
        return

    bootstrap = _resolve_bootstrap_identity("BOOTSTRAP_ADMIN")
    if bootstrap is None:
        print("[WARNING] 未配置 BOOTSTRAP_ADMIN_USERNAME/BOOTSTRAP_ADMIN_PASSWORD，跳过创建超级管理员")
        return

    admin_user = db.query(User).filter(User.username == bootstrap["username"]).first()
    if admin_user is None:
        admin_user = User(
            username=bootstrap["username"],
            password_hash=get_password_hash(bootstrap["password"]),
            email=bootstrap["email"],
            nickname=bootstrap["nickname"],
            status=1
        )
        db.add(admin_user)
        db.flush()

    _ensure_user_role(db, admin_user, super_admin_role)
    db.commit()

    print("[INFO] 已创建/绑定超级管理员账号:")
    print(f"       用户名: {admin_user.username}")


def init_root_admin(db: Session):
    """创建默认ROOT超级管理员"""
    root_role = db.query(Role).filter(Role.code == "root_super_admin").first()
    if not root_role:
        print("[WARNING] ROOT超级管理员角色不存在，请先运行 init_roles")
        return

    # 检查是否已有ROOT超级管理员用户
    existing_root = db.query(UserRole).filter(UserRole.role_id == root_role.id).first()
    if existing_root:
        print("[INFO] ROOT超级管理员已存在，跳过创建")
        return

    bootstrap = _resolve_bootstrap_identity("BOOTSTRAP_ROOT")
    if bootstrap is None:
        print("[WARNING] 未配置 BOOTSTRAP_ROOT_USERNAME/BOOTSTRAP_ROOT_PASSWORD，跳过创建ROOT超级管理员")
        return

    root_user = db.query(User).filter(User.username == bootstrap["username"]).first()
    if root_user is None:
        root_user = User(
            username=bootstrap["username"],
            password_hash=get_password_hash(bootstrap["password"]),
            email=bootstrap["email"],
            nickname=bootstrap["nickname"],
            status=1
        )
        db.add(root_user)
        db.flush()

    _ensure_user_role(db, root_user, root_role)
    db.commit()

    print("[INFO] 已创建/绑定ROOT超级管理员账号:")
    print(f"       用户名: {root_user.username}")


def init_storage_disks(db: Session):
    """初始化存储硬盘配置（document-service）"""
    # 这个函数在 shared-service 中不需要实现
    # 硬盘配置在 document-service 中管理
    pass


def init_all():
    """执行所有初始化"""
    print("=" * 50)
    print("开始初始化数据库...")
    print("=" * 50)

    # 创建所有表
    Base.metadata.create_all(bind=engine)
    apply_schema_compatibility_repairs()
    print("[INFO] 数据库表创建/更新完成")

    db = SessionLocal()
    try:
        # 初始化角色
        print("\n[1/3] 初始化角色...")
        init_roles(db)

        # 初始化超级管理员
        print("\n[2/3] 初始化超级管理员...")
        init_super_admin(db)

        # 初始化ROOT超级管理员
        print("\n[3/3] 初始化ROOT超级管理员...")
        init_root_admin(db)

        print("\n" + "=" * 50)
        print("数据库初始化完成!")
        print("=" * 50)
    finally:
        db.close()


if __name__ == "__main__":
    init_all()

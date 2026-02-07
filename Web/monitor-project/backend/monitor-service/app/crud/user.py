"""
用户 CRUD 操作
"""
from typing import Optional, List, Dict, Any
from sqlalchemy.orm import Session
from sqlalchemy import or_, and_, desc, func
from datetime import datetime

from app.database import Base
from app.schemas.user import UserCreate, UserUpdate


class UserCRUD:
    """用户CRUD操作"""

    def __init__(self, model: Base):
        self.model = model

    def get_by_id(self, db: Session, user_id: int) -> Optional[Base]:
        """根据ID获取用户"""
        return db.query(self.model).filter(self.model.id == user_id).first()

    def get_by_username(self, db: Session, username: str) -> Optional[Base]:
        """根据用户名获取用户"""
        return db.query(self.model).filter(self.model.username == username).first()

    def get_by_email(self, db: Session, email: str) -> Optional[Base]:
        """根据邮箱获取用户"""
        return db.query(self.model).filter(self.model.email == email).first()

    def get_by_phone(self, db: Session, phone: str) -> Optional[Base]:
        """根据手机号获取用户"""
        return db.query(self.model).filter(self.model.phone == phone).first()

    def get_by_identifier(self, db: Session, identifier: str) -> Optional[Base]:
        """根据用户名/邮箱/手机号获取用户"""
        return db.query(self.model).filter(
            or_(
                self.model.username == identifier,
                self.model.email == identifier,
                self.model.phone == identifier
            )
        ).first()

    def create(self, db: Session, obj_in: UserCreate) -> Base:
        """创建用户"""
        from app.core.security import get_password_hash

        db_obj = self.model(
            username=obj_in.username,
            password_hash=get_password_hash(obj_in.password),
            email=obj_in.email,
            phone=obj_in.phone,
            nickname=obj_in.nickname or obj_in.username,
            status=1
        )
        db.add(db_obj)
        db.commit()
        db.refresh(db_obj)
        return db_obj

    def update(self, db: Session, db_obj: Base, obj_in: UserUpdate) -> Base:
        """更新用户"""
        obj_data = obj_in.dict(exclude_unset=True)
        for field, value in obj_data.items():
            setattr(db_obj, field, value)
        db.commit()
        db.refresh(db_obj)
        return db_obj

    def update_status(self, db: Session, db_obj: Base, status: int) -> Base:
        """更新用户状态"""
        db_obj.status = status
        db.commit()
        db.refresh(db_obj)
        return db_obj

    def update_password(self, db: Session, db_obj: Base, new_password_hash: str) -> Base:
        """更新用户密码"""
        db_obj.password_hash = new_password_hash
        db.commit()
        db.refresh(db_obj)
        return db_obj

    def soft_delete(self, db: Session, db_obj: Base) -> Base:
        """软删除用户"""
        db_obj.deleted_at = datetime.utcnow()
        db_obj.status = 0
        db.commit()
        db.refresh(db_obj)
        return db_obj

    def delete(self, db: Session, db_obj: Base) -> None:
        """硬删除用户"""
        db.delete(db_obj)
        db.commit()

    def update_last_login(self, db: Session, db_obj: Base, ip_address: str) -> Base:
        """更新最后登录信息"""
        db_obj.last_login_at = datetime.utcnow()
        db_obj.last_login_ip = ip_address
        db.commit()
        db.refresh(db_obj)
        return db_obj

    def list(self, db: Session, skip: int = 0, limit: int = 100,
             status: Optional[int] = None,
             keyword: Optional[str] = None,
             order_by: Optional[str] = None) -> List[Base]:
        """获取用户列表"""
        query = db.query(self.model).filter(self.model.deleted_at.is_(None))

        if status is not None:
            query = query.filter(self.model.status == status)

        if keyword:
            query = query.filter(
                or_(
                    self.model.username.like(f"%{keyword}%"),
                    self.model.nickname.like(f"%{keyword}%"),
                    self.model.email.like(f"%{keyword}%"),
                    self.model.phone.like(f"%{keyword}%")
                )
            )

        if order_by:
            if order_by.startswith("-"):
                field = getattr(self.model, order_by[1:])
                query = query.order_by(desc(field))
            else:
                field = getattr(self.model, order_by)
                query = query.order_by(field)
        else:
            query = query.order_by(desc(self.model.id))

        return query.offset(skip).limit(limit).all()

    def count(self, db: Session, status: Optional[int] = None,
              keyword: Optional[str] = None) -> int:
        """统计用户数量"""
        query = db.query(func.count(self.model.id)).filter(self.model.deleted_at.is_(None))

        if status is not None:
            query = query.filter(self.model.status == status)

        if keyword:
            query = query.filter(
                or_(
                    self.model.username.like(f"%{keyword}%"),
                    self.model.nickname.like(f"%{keyword}%"),
                    self.model.email.like(f"%{keyword}%"),
                    self.model.phone.like(f"%{keyword}%")
                )
            )

        return query.scalar() or 0


class RoleCRUD:
    """角色CRUD操作"""

    def __init__(self, model: Base):
        self.model = model

    def get_by_id(self, db: Session, role_id: int) -> Optional[Base]:
        """根据ID获取角色"""
        return db.query(self.model).filter(self.model.id == role_id).first()

    def get_by_code(self, db: Session, code: str) -> Optional[Base]:
        """根据代码获取角色"""
        return db.query(self.model).filter(self.model.code == code).first()

    def create(self, db: Session, name: str, code: str, description: Optional[str] = None,
               level: int = 0, is_system: bool = False) -> Base:
        """创建角色"""
        db_obj = self.model(
            name=name,
            code=code,
            description=description,
            level=level,
            is_system=is_system
        )
        db.add(db_obj)
        db.commit()
        db.refresh(db_obj)
        return db_obj

    def update(self, db: Session, db_obj: Base, **kwargs) -> Base:
        """更新角色"""
        for key, value in kwargs.items():
            if value is not None and hasattr(db_obj, key):
                setattr(db_obj, key, value)
        db.commit()
        db.refresh(db_obj)
        return db_obj

    def delete(self, db: Session, db_obj: Base) -> None:
        """删除角色"""
        db.delete(db_obj)
        db.commit()

    def list(self, db: Session, skip: int = 0, limit: int = 100) -> List[Base]:
        """获取角色列表"""
        return db.query(self.model).order_by(self.model.level).offset(skip).limit(limit).all()

    def count(self, db: Session) -> int:
        """统计角色数量"""
        return db.query(self.model).count()


class UserRoleCRUD:
    """用户角色关联CRUD操作"""

    def __init__(self, model: Base):
        self.model = model

    def get_user_roles(self, db: Session, user_id: int) -> List[Any]:
        """获取用户的所有角色"""
        from app.models.user import Role

        return db.query(Role).join(
            self.model, self.model.role_id == Role.id
        ).filter(self.model.user_id == user_id).all()

    def get_user_role_codes(self, db: Session, user_id: int) -> List[str]:
        """获取用户的所有角色代码"""
        roles = self.get_user_roles(db, user_id)
        return [role.code for role in roles]

    def assign_role(self, db: Session, user_id: int, role_id: int,
                    assigned_by: Optional[int] = None) -> Base:
        """分配角色给用户"""
        # 检查是否已存在
        existing = db.query(self.model).filter(
            and_(self.model.user_id == user_id, self.model.role_id == role_id)
        ).first()

        if existing:
            return existing

        db_obj = self.model(
            user_id=user_id,
            role_id=role_id,
            assigned_by=assigned_by
        )
        db.add(db_obj)
        db.commit()
        db.refresh(db_obj)
        return db_obj

    def remove_role(self, db: Session, user_id: int, role_id: int) -> bool:
        """移除用户的角色"""
        db_obj = db.query(self.model).filter(
            and_(self.model.user_id == user_id, self.model.role_id == role_id)
        ).first()

        if db_obj:
            db.delete(db_obj)
            db.commit()
            return True
        return False

    def set_user_roles(self, db: Session, user_id: int, role_ids: List[int],
                       assigned_by: Optional[int] = None) -> List[Base]:
        """设置用户的角色列表（替换现有角色）"""
        from app.models.user import Role

        # 删除所有现有角色
        db.query(self.model).filter(self.model.user_id == user_id).delete()

        # 添加新角色
        result = []
        for role_id in role_ids:
            # 验证角色存在
            role = db.query(Role).filter(Role.id == role_id).first()
            if role:
                db_obj = self.model(
                    user_id=user_id,
                    role_id=role_id,
                    assigned_by=assigned_by
                )
                db.add(db_obj)
                result.append(db_obj)

        db.commit()
        return result

    def list(self, db: Session, user_id: Optional[int] = None,
             skip: int = 0, limit: int = 100) -> List[Any]:
        """获取用户角色关联列表"""
        from app.models.user import Role

        query = db.query(
            self.model.id,
            self.model.user_id,
            self.model.role_id,
            self.model.assigned_by,
            self.model.assigned_at,
            Role.name.label("role_name"),
            Role.code.label("role_code")
        ).join(Role, self.model.role_id == Role.id)

        if user_id:
            query = query.filter(self.model.user_id == user_id)

        return query.offset(skip).limit(limit).all()

    def count(self, db: Session, user_id: Optional[int] = None) -> int:
        """统计用户角色关联数量"""
        query = db.query(func.count(self.model.id))

        if user_id:
            query = query.filter(self.model.user_id == user_id)

        return query.scalar() or 0


# 创建实例（在模型定义后导入）
_user_crud_instance = None
_role_crud_instance = None
_user_role_crud_instance = None


def get_user_crud():
    """获取UserCRUD实例"""
    global _user_crud_instance
    if _user_crud_instance is None:
        from app.models.user import User
        _user_crud_instance = UserCRUD(User)
    return _user_crud_instance


def get_role_crud():
    """获取RoleCRUD实例"""
    global _role_crud_instance
    if _role_crud_instance is None:
        from app.models.user import Role
        _role_crud_instance = RoleCRUD(Role)
    return _role_crud_instance


def get_user_role_crud():
    """获取UserRoleCRUD实例"""
    global _user_role_crud_instance
    if _user_role_crud_instance is None:
        from app.models.user import UserRole
        _user_role_crud_instance = UserRoleCRUD(UserRole)
    return _user_role_crud_instance

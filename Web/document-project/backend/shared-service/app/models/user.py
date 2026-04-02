"""
用户数据模型
"""
from sqlalchemy import Boolean, Column, BigInteger, DateTime, Integer, String
from sqlalchemy.sql import func
from app.database import Base

ID_TYPE = BigInteger().with_variant(Integer, "sqlite")


class User(Base):
    """用户表"""
    __tablename__ = "users"

    id = Column(ID_TYPE, primary_key=True, autoincrement=True, comment="用户ID")
    username = Column(String(50), nullable=False, unique=True, comment="用户名")
    password_hash = Column(String(255), nullable=False, comment="密码哈希")
    email = Column(String(100), nullable=True, unique=True, comment="邮箱")
    phone = Column(String(20), nullable=True, unique=True, comment="手机号")
    nickname = Column(String(50), nullable=True, comment="昵称")
    avatar = Column(String(255), nullable=True, comment="头像URL")
    status = Column(Integer, nullable=False, default=1, comment="状态：1=正常，0=禁用")
    is_root = Column(Boolean, nullable=False, default=False, comment="是否root超级管理员")
    failed_login_attempts = Column(Integer, nullable=False, default=0, comment="连续登录失败次数")
    locked_until = Column(DateTime, nullable=True, comment="账户锁定截止时间")
    last_login_at = Column(DateTime, nullable=True, comment="最后登录时间")
    last_login_ip = Column(String(45), nullable=True, comment="最后登录IP")
    created_at = Column(DateTime, nullable=False, server_default=func.now(), comment="创建时间")
    updated_at = Column(DateTime, nullable=False, server_default=func.now(), onupdate=func.now(), comment="更新时间")

    def __repr__(self):
        return f"<User(id={self.id}, username={self.username})>"


class Role(Base):
    """角色表"""
    __tablename__ = "roles"

    id = Column(ID_TYPE, primary_key=True, autoincrement=True, comment="角色ID")
    name = Column(String(50), nullable=False, comment="角色名称")
    code = Column(String(50), nullable=False, unique=True, comment="角色代码")
    description = Column(String(255), nullable=True, comment="角色描述")
    level = Column(Integer, nullable=False, default=0, comment="角色级别")
    is_system = Column(Integer, nullable=False, default=0, comment="是否系统角色")
    created_at = Column(DateTime, nullable=False, server_default=func.now(), comment="创建时间")
    updated_at = Column(DateTime, nullable=False, server_default=func.now(), onupdate=func.now(), comment="更新时间")

    def __repr__(self):
        return f"<Role(id={self.id}, code={self.code})>"


class UserRole(Base):
    """用户角色关联表"""
    __tablename__ = "user_roles"

    id = Column(ID_TYPE, primary_key=True, autoincrement=True, comment="主键ID")
    user_id = Column(ID_TYPE, nullable=False, comment="用户ID")
    role_id = Column(ID_TYPE, nullable=False, comment="角色ID")
    assigned_by = Column(ID_TYPE, nullable=True, comment="分配人ID")
    assigned_at = Column(DateTime, nullable=False, server_default=func.now(), comment="分配时间")

    def __repr__(self):
        return f"<UserRole(id={self.id}, user_id={self.user_id}, role_id={self.role_id})>"

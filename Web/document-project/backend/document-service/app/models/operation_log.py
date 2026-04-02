"""
Operation log model for document service.
"""
from sqlalchemy import Column, DateTime, Integer, String, Text, BigInteger
from sqlalchemy.sql import func

from app.database import Base

ID_TYPE = BigInteger().with_variant(Integer, "sqlite")


class OperationLog(Base):
    __tablename__ = "operation_logs"

    id = Column(ID_TYPE, primary_key=True, autoincrement=True, comment="日志ID")
    user_id = Column(ID_TYPE, nullable=True, comment="用户ID")
    username = Column(String(50), nullable=True, comment="用户名")
    service = Column(String(50), nullable=False, comment="服务名称")
    action = Column(String(100), nullable=False, comment="操作类型")
    project_id = Column(ID_TYPE, nullable=True, comment="项目ID")
    resource_type = Column(String(50), nullable=True, comment="资源类型")
    resource_id = Column(ID_TYPE, nullable=True, comment="资源ID")
    resource_name = Column(String(255), nullable=True, comment="资源名称")
    details = Column(Text, nullable=True, comment="补充详情(JSON)")
    request_id = Column(String(64), nullable=True, comment="请求ID")
    method = Column(String(10), nullable=True, comment="HTTP方法")
    path = Column(String(500), nullable=True, comment="请求路径")
    ip_address = Column(String(50), nullable=True, comment="IP地址")
    user_agent = Column(Text, nullable=True, comment="用户代理")
    status_code = Column(Integer, nullable=True, comment="HTTP状态码")
    response_time_ms = Column(Integer, nullable=True, comment="响应耗时")
    error_message = Column(Text, nullable=True, comment="错误信息")
    created_at = Column(DateTime, nullable=False, server_default=func.now(), comment="创建时间")

    def __repr__(self):
        return f"<OperationLog(id={self.id}, action={self.action}, user={self.username})>"

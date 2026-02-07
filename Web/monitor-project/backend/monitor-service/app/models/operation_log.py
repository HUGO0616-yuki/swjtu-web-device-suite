"""
操作日志数据库模型
"""
from sqlalchemy import Column, BigInteger, String, DateTime, Integer, Text, func
from app.database import Base


class OperationLog(Base):
    """操作日志表"""
    __tablename__ = "operation_logs"

    id = Column(BigInteger, primary_key=True, autoincrement=True, comment="日志ID")
    user_id = Column(BigInteger, nullable=True, comment="用户ID")
    username = Column(String(50), nullable=False, comment="用户名")
    operation = Column(String(50), nullable=False, comment="操作类型")
    module = Column(String(50), nullable=False, comment="模块名称")
    description = Column(String(255), nullable=True, comment="操作描述")
    method = Column(String(10), nullable=False, comment="请求方法")
    url = Column(String(500), nullable=False, comment="请求URL")
    ip_address = Column(String(45), nullable=True, comment="IP地址")
    user_agent = Column(String(500), nullable=True, comment="用户代理")
    request_params = Column(Text, nullable=True, comment="请求参数")
    response_status = Column(Integer, nullable=True, comment="响应状态码")
    error_message = Column(Text, nullable=True, comment="错误信息")
    execution_time = Column(Integer, nullable=True, comment="执行时长(毫秒)")
    created_at = Column(DateTime, nullable=False, server_default=func.now(), comment="创建时间")

    def __repr__(self):
        return f"<OperationLog(id={self.id}, user={self.username}, operation={self.operation})>"

"""
操作日志 CRUD 操作
"""
from typing import Optional, List, Dict, Any
from sqlalchemy.orm import Session
from sqlalchemy import and_, or_, desc, func, cast, Date
from datetime import datetime, timedelta

from app.database import Base
from app.schemas.operation_log import OperationLogCreate, OperationLogQuery


class OperationLogCRUD:
    """操作日志CRUD操作"""

    def __init__(self, model: Base):
        self.model = model

    def create(self, db: Session, obj_in: OperationLogCreate) -> Base:
        """创建操作日志"""
        db_obj = self.model(
            user_id=obj_in.user_id,
            username=obj_in.username,
            operation=obj_in.operation,
            module=obj_in.module,
            description=obj_in.description,
            method=obj_in.method,
            url=obj_in.url,
            ip_address=obj_in.ip_address,
            user_agent=obj_in.user_agent,
            request_params=obj_in.request_params,
            response_status=obj_in.response_status,
            error_message=obj_in.error_message,
            execution_time=obj_in.execution_time
        )
        db.add(db_obj)
        db.commit()
        db.refresh(db_obj)
        return db_obj

    def get_by_id(self, db: Session, log_id: int) -> Optional[Base]:
        """根据ID获取日志"""
        return db.query(self.model).filter(self.model.id == log_id).first()

    def list(self, db: Session, skip: int = 0, limit: int = 100,
             user_id: Optional[int] = None,
             username: Optional[str] = None,
             operation: Optional[str] = None,
             module: Optional[str] = None,
             start_date: Optional[datetime] = None,
             end_date: Optional[datetime] = None,
             response_status: Optional[int] = None,
             order_by: Optional[str] = None) -> List[Base]:
        """获取操作日志列表"""
        query = db.query(self.model)

        # 用户筛选
        if user_id:
            query = query.filter(self.model.user_id == user_id)

        # 用户名筛选
        if username:
            query = query.filter(self.model.username.like(f"%{username}%"))

        # 操作类型筛选
        if operation:
            query = query.filter(self.model.operation == operation)

        # 模块筛选
        if module:
            query = query.filter(self.model.module == module)

        # 时间范围筛选
        if start_date:
            query = query.filter(self.model.created_at >= start_date)
        if end_date:
            query = query.filter(self.model.created_at <= end_date)

        # 响应状态筛选
        if response_status is not None:
            query = query.filter(self.model.response_status == response_status)

        # 排序
        if order_by:
            if order_by.startswith("-"):
                field = getattr(self.model, order_by[1:])
                query = query.order_by(desc(field))
            else:
                field = getattr(self.model, order_by)
                query = query.order_by(field)
        else:
            query = query.order_by(desc(self.model.created_at))

        return query.offset(skip).limit(limit).all()

    def count(self, db: Session,
              user_id: Optional[int] = None,
              username: Optional[str] = None,
              operation: Optional[str] = None,
              module: Optional[str] = None,
              start_date: Optional[datetime] = None,
              end_date: Optional[datetime] = None,
              response_status: Optional[int] = None) -> int:
        """统计操作日志数量"""
        query = db.query(func.count(self.model.id))

        # 用户筛选
        if user_id:
            query = query.filter(self.model.user_id == user_id)

        # 用户名筛选
        if username:
            query = query.filter(self.model.username.like(f"%{username}%"))

        # 操作类型筛选
        if operation:
            query = query.filter(self.model.operation == operation)

        # 模块筛选
        if module:
            query = query.filter(self.model.module == module)

        # 时间范围筛选
        if start_date:
            query = query.filter(self.model.created_at >= start_date)
        if end_date:
            query = query.filter(self.model.created_at <= end_date)

        # 响应状态筛选
        if response_status is not None:
            query = query.filter(self.model.response_status == response_status)

        return query.scalar() or 0

    def get_stats(self, db: Session) -> Dict[str, Any]:
        """获取操作日志统计信息"""
        # 总数
        total = db.query(func.count(self.model.id)).scalar() or 0

        # 今日数量
        today_start = datetime.utcnow().replace(hour=0, minute=0, second=0, microsecond=0)
        today_count = db.query(func.count(self.model.id)).filter(
            self.model.created_at >= today_start
        ).scalar() or 0

        # 成功数量 (状态码 200-299)
        success_count = db.query(func.count(self.model.id)).filter(
            self.model.response_status.between(200, 299)
        ).scalar() or 0

        # 错误数量 (状态码 >= 400)
        error_count = db.query(func.count(self.model.id)).filter(
            self.model.response_status >= 400
        ).scalar() or 0

        # 模块统计
        module_stats = {}
        module_query = db.query(
            self.model.module,
            func.count(self.model.id).label('count')
        ).group_by(self.model.module).all()
        for module, count in module_query:
            module_stats[module] = count

        # 操作类型统计
        operation_stats = {}
        operation_query = db.query(
            self.model.operation,
            func.count(self.model.id).label('count')
        ).group_by(self.model.operation).all()
        for operation, count in operation_query:
            operation_stats[operation] = count

        return {
            "total": total,
            "today_count": today_count,
            "success_count": success_count,
            "error_count": error_count,
            "module_stats": module_stats,
            "operation_stats": operation_stats
        }

    def delete_old_logs(self, db: Session, days: int = 90) -> int:
        """删除旧日志"""
        cutoff_date = datetime.utcnow() - timedelta(days=days)
        deleted = db.query(self.model).filter(
            self.model.created_at < cutoff_date
        ).delete()
        db.commit()
        return deleted


# 创建实例（在模型定义后导入）
_operation_log_crud_instance = None


def get_operation_log_crud():
    """获取OperationLogCRUD实例"""
    global _operation_log_crud_instance
    if _operation_log_crud_instance is None:
        from app.models.operation_log import OperationLog
        _operation_log_crud_instance = OperationLogCRUD(OperationLog)
    return _operation_log_crud_instance

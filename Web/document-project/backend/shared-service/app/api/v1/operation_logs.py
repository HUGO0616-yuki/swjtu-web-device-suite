"""
操作日志API
"""
from typing import Optional
from fastapi import APIRouter, Depends, HTTPException, status, Query
from sqlalchemy.orm import Session

from app.database import get_db
from app.core.deps import get_current_user, require_admin
from app.models.user import User
from app.models.operation_log import OperationLog
from app.schemas.log import OperationLogListResponse

router = APIRouter()


@router.get("/", response_model=OperationLogListResponse)
async def get_operation_logs(
    page: int = Query(1, ge=1, description="页码"),
    page_size: int = Query(20, ge=1, le=100, description="每页数量"),
    service: Optional[str] = Query(None, description="服务名称筛选"),
    operation: Optional[str] = Query(None, description="操作类型筛选"),
    user_id: Optional[int] = Query(None, description="用户ID筛选"),
    current_user: User = Depends(require_admin),
    db: Session = Depends(get_db)
):
    """
    获取操作日志列表（管理员）
    """
    # 构建查询
    query = db.query(OperationLog)

    if service:
        query = query.filter(OperationLog.service == service)
    if operation:
        query = query.filter(OperationLog.operation.like(f"%{operation}%"))
    if user_id:
        query = query.filter(OperationLog.user_id == user_id)

    # 按创建时间倒序
    query = query.order_by(OperationLog.created_at.desc())

    # 分页
    total = query.count()
    logs = query.offset((page - 1) * page_size).limit(page_size).all()

    return OperationLogListResponse(
        items=logs,
        total=total,
        page=page,
        page_size=page_size
    )


@router.post("/log")
async def create_operation_log(
    service: str,
    operation: str,
    resource: Optional[str] = None,
    method: Optional[str] = None,
    path: Optional[str] = None,
    ip_address: Optional[str] = None,
    status_code: Optional[int] = None,
    response_time_ms: Optional[int] = None,
    error_message: Optional[str] = None,
    user_id: Optional[int] = None,
    db: Session = Depends(get_db)
):
    """
    创建操作日志（内部调用）
    """
    log = OperationLog(
        user_id=user_id,
        service=service,
        operation=operation,
        resource=resource,
        method=method,
        path=path,
        ip_address=ip_address,
        status_code=status_code,
        response_time_ms=response_time_ms,
        error_message=error_message
    )

    db.add(log)
    db.commit()

    return {"message": "Log created successfully", "log_id": log.id}

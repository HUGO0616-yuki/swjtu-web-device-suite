"""
操作日志API
"""
import json
import time
from typing import Optional, Callable
from functools import wraps
from fastapi import APIRouter, Depends, HTTPException, status, Query, Request
from sqlalchemy.orm import Session

from app.database import get_db
from app.models.user import User
from app.schemas.operation_log import (
    OperationLogResponse, OperationLogListResponse,
    OperationLogStats
)
from app.crud.operation_log import get_operation_log_crud
from app.schemas.operation_log import OperationLogCreate
from app.api.deps import get_current_active_user

router = APIRouter(prefix="/operation-logs", tags=["操作日志"])


# ==================== 日志记录装饰器 ====================

def log_operation(operation: str, module: str, description: Optional[str] = None):
    """
    操作日志记录装饰器

    Args:
        operation: 操作类型（create, update, delete, query, export等）
        module: 模块名称（user, device, process, alert等）
        description: 操作描述
    """
    def decorator(func: Callable):
        @wraps(func)
        async def async_wrapper(*args, **kwargs):
            # 获取request对象（可能在kwargs中）
            request = None
            for key, value in kwargs.items():
                if key == 'request' or isinstance(value, Request):
                    request = value
                    break

            # 获取current_user
            current_user = None
            for key, value in kwargs.items():
                if key == 'current_user' or isinstance(value, User):
                    current_user = value
                    break

            # 记录开始时间
            start_time = time.time()

            # 执行原函数
            try:
                result = await func(*args, **kwargs)
                response_status = 200
                error_message = None
            except HTTPException as e:
                response_status = e.status_code
                error_message = e.detail
                raise
            except Exception as e:
                response_status = 500
                error_message = str(e)
                raise
            finally:
                # 计算执行时间
                execution_time = int((time.time() - start_time) * 1000)

                # 记录日志（异步执行，不影响主流程）
                if request:
                    try:
                        from app.database import SessionLocal
                        db = SessionLocal()

                        # 获取请求参数
                        request_params = None
                        if request.method in ["POST", "PUT", "PATCH"]:
                            try:
                                if hasattr(request, '_json'):
                                    request_params = json.dumps(request._json, ensure_ascii=False)
                            except:
                                pass
                        elif request.method == "GET":
                            params = dict(request.query_params)
                            if params:
                                request_params = json.dumps(params, ensure_ascii=False)

                        # 构建日志对象
                        log_data = OperationLogCreate(
                            user_id=current_user.id if current_user else None,
                            username=current_user.username if current_user else "system",
                            operation=operation,
                            module=module,
                            description=description or f"{operation} {module}",
                            method=request.method,
                            url=str(request.url.path),
                            ip_address=request.client.host if request.client else None,
                            user_agent=request.headers.get("user-agent"),
                            request_params=request_params,
                            response_status=response_status,
                            error_message=error_message,
                            execution_time=execution_time
                        )

                        log_crud = get_operation_log_crud()
                        log_crud.create(db, log_data)
                        db.close()
                    except Exception as log_error:
                        # 日志记录失败不影响主流程
                        print(f"[ERROR] 记录操作日志失败: {log_error}")

            return result

        @wraps(func)
        def sync_wrapper(*args, **kwargs):
            # 获取request对象（可能在kwargs中）
            request = None
            for key, value in kwargs.items():
                if key == 'request' or isinstance(value, Request):
                    request = value
                    break

            # 获取current_user
            current_user = None
            for key, value in kwargs.items():
                if key == 'current_user' or isinstance(value, User):
                    current_user = value
                    break

            # 记录开始时间
            start_time = time.time()

            # 执行原函数
            try:
                result = func(*args, **kwargs)
                response_status = 200
                error_message = None
            except HTTPException as e:
                response_status = e.status_code
                error_message = e.detail
                raise
            except Exception as e:
                response_status = 500
                error_message = str(e)
                raise
            finally:
                # 计算执行时间
                execution_time = int((time.time() - start_time) * 1000)

                # 记录日志（同步执行，不影响主流程）
                if request:
                    try:
                        from app.database import SessionLocal
                        db = SessionLocal()

                        # 获取请求参数
                        request_params = None
                        if request.method in ["POST", "PUT", "PATCH"]:
                            try:
                                if hasattr(request, '_json'):
                                    request_params = json.dumps(request._json, ensure_ascii=False)
                            except:
                                pass
                        elif request.method == "GET":
                            params = dict(request.query_params)
                            if params:
                                request_params = json.dumps(params, ensure_ascii=False)

                        # 构建日志对象
                        log_data = OperationLogCreate(
                            user_id=current_user.id if current_user else None,
                            username=current_user.username if current_user else "system",
                            operation=operation,
                            module=module,
                            description=description or f"{operation} {module}",
                            method=request.method,
                            url=str(request.url.path),
                            ip_address=request.client.host if request.client else None,
                            user_agent=request.headers.get("user-agent"),
                            request_params=request_params,
                            response_status=response_status,
                            error_message=error_message,
                            execution_time=execution_time
                        )

                        log_crud = get_operation_log_crud()
                        log_crud.create(db, log_data)
                        db.close()
                    except Exception as log_error:
                        # 日志记录失败不影响主流程
                        print(f"[ERROR] 记录操作日志失败: {log_error}")

            return result

        # 根据原函数类型返回相应的包装器
        import asyncio
        if asyncio.iscoroutinefunction(func):
            return async_wrapper
        else:
            return sync_wrapper

    return decorator


# ==================== 操作日志查询 ====================

@router.get("", response_model=OperationLogListResponse, summary="获取操作日志列表")
async def list_operation_logs(
    page: int = Query(1, ge=1, description="页码"),
    page_size: int = Query(20, ge=1, le=100, description="每页数量"),
    user_id: Optional[int] = Query(None, description="用户ID筛选"),
    username: Optional[str] = Query(None, description="用户名筛选"),
    operation: Optional[str] = Query(None, description="操作类型筛选"),
    module: Optional[str] = Query(None, description="模块筛选"),
    start_date: Optional[str] = Query(None, description="开始日期(ISO格式)"),
    end_date: Optional[str] = Query(None, description="结束日期(ISO格式)"),
    response_status: Optional[int] = Query(None, description="响应状态码筛选"),
    order_by: Optional[str] = Query(None, description="排序字段，-开头表示倒序"),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user)
):
    """
    获取操作日志列表

    支持多种筛选条件和排序
    """
    from datetime import datetime

    log_crud = get_operation_log_crud()

    # 转换日期格式
    start_dt = None
    end_dt = None
    if start_date:
        try:
            start_dt = datetime.fromisoformat(start_date.replace('Z', '+00:00'))
        except:
            pass
    if end_date:
        try:
            end_dt = datetime.fromisoformat(end_date.replace('Z', '+00:00'))
        except:
            pass

    skip = (page - 1) * page_size

    # 获取日志列表
    logs = log_crud.list(
        db,
        skip=skip,
        limit=page_size,
        user_id=user_id,
        username=username,
        operation=operation,
        module=module,
        start_date=start_dt,
        end_date=end_dt,
        response_status=response_status,
        order_by=order_by
    )

    # 获取总数
    total = log_crud.count(
        db,
        user_id=user_id,
        username=username,
        operation=operation,
        module=module,
        start_date=start_dt,
        end_date=end_dt,
        response_status=response_status
    )

    # 构建响应数据
    items = [
        OperationLogResponse(
            id=log.id,
            user_id=log.user_id,
            username=log.username,
            operation=log.operation,
            module=log.module,
            description=log.description,
            method=log.method,
            url=log.url,
            ip_address=log.ip_address,
            user_agent=log.user_agent,
            request_params=log.request_params,
            response_status=log.response_status,
            error_message=log.error_message,
            execution_time=log.execution_time,
            created_at=log.created_at
        )
        for log in logs
    ]

    return OperationLogListResponse(total=total, items=items)


@router.get("/stats", response_model=OperationLogStats, summary="获取操作日志统计")
async def get_operation_log_stats(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user)
):
    """
    获取操作日志统计信息

    包括总数、今日数量、成功/失败数量、模块统计、操作类型统计
    """
    log_crud = get_operation_log_crud()
    stats = log_crud.get_stats(db)

    return OperationLogStats(**stats)


@router.get("/{log_id}", response_model=OperationLogResponse, summary="获取操作日志详情")
async def get_operation_log_detail(
    log_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user)
):
    """
    获取操作日志详情

    需要登录
    """
    log_crud = get_operation_log_crud()

    log = log_crud.get_by_id(db, log_id)
    if not log:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="日志不存在"
        )

    return OperationLogResponse(
        id=log.id,
        user_id=log.user_id,
        username=log.username,
        operation=log.operation,
        module=log.module,
        description=log.description,
        method=log.method,
        url=log.url,
        ip_address=log.ip_address,
        user_agent=log.user_agent,
        request_params=log.request_params,
        response_status=log.response_status,
        error_message=log.error_message,
        execution_time=log.execution_time,
        created_at=log.created_at
    )


@router.delete("/old", summary="删除旧操作日志")
async def delete_old_operation_logs(
    days: int = Query(90, ge=1, le=365, description="保留天数"),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user)
):
    """
    删除指定天数之前的操作日志

    需要登录
    """
    from app.models.user import Role
    from app.crud.user import get_user_role_crud

    # 检查是否有管理员权限
    user_role_crud = get_user_role_crud()
    role_codes = user_role_crud.get_user_role_codes(db, current_user.id)
    admin_roles = {"admin", "super_admin"}
    if not admin_roles.intersection(role_codes):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="需要管理员权限"
        )

    log_crud = get_operation_log_crud()
    deleted_count = log_crud.delete_old_logs(db, days)

    return {
        "message": f"已删除 {deleted_count} 条旧日志",
        "deleted_count": deleted_count
    }


@router.get("/my/logs", response_model=OperationLogListResponse, summary="获取当前用户操作日志")
async def get_my_operation_logs(
    page: int = Query(1, ge=1, description="页码"),
    page_size: int = Query(20, ge=1, le=100, description="每页数量"),
    operation: Optional[str] = Query(None, description="操作类型筛选"),
    module: Optional[str] = Query(None, description="模块筛选"),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user)
):
    """
    获取当前用户的操作日志

    需要登录
    """
    log_crud = get_operation_log_crud()

    skip = (page - 1) * page_size

    # 获取日志列表
    logs = log_crud.list(
        db,
        skip=skip,
        limit=page_size,
        user_id=current_user.id,
        operation=operation,
        module=module
    )

    # 获取总数
    total = log_crud.count(
        db,
        user_id=current_user.id,
        operation=operation,
        module=module
    )

    # 构建响应数据
    items = [
        OperationLogResponse(
            id=log.id,
            user_id=log.user_id,
            username=log.username,
            operation=log.operation,
            module=log.module,
            description=log.description,
            method=log.method,
            url=log.url,
            ip_address=log.ip_address,
            user_agent=log.user_agent,
            request_params=log.request_params,
            response_status=log.response_status,
            error_message=log.error_message,
            execution_time=log.execution_time,
            created_at=log.created_at
        )
        for log in logs
    ]

    return OperationLogListResponse(total=total, items=items)

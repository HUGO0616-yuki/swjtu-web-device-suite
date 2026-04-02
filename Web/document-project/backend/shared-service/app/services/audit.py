"""
Audit logging helpers.
"""
from __future__ import annotations

import json
import logging
from typing import Any, Optional

from sqlalchemy.orm import Session

from app.config import settings
from app.core.request_context import get_request_context
from app.models.operation_log import OperationLog
from app.models.user import User

logger = logging.getLogger(__name__)


def _serialize_details(details: Optional[dict[str, Any]]) -> Optional[str]:
    if not details:
        return None
    return json.dumps(details, ensure_ascii=False)


def write_operation_log(
    db: Session,
    *,
    operation: str,
    current_user: Optional[User] = None,
    username: Optional[str] = None,
    project_id: Optional[int] = None,
    resource_type: Optional[str] = None,
    resource_id: Optional[int] = None,
    resource_name: Optional[str] = None,
    details: Optional[dict[str, Any]] = None,
    status_code: Optional[int] = None,
    error_message: Optional[str] = None,
) -> None:
    context = get_request_context()
    log = OperationLog(
        user_id=getattr(current_user, "id", None),
        username=(getattr(current_user, "username", None) or username),
        service=settings.SERVICE_NAME,
        operation=operation,
        project_id=project_id,
        resource=resource_name,
        resource_type=resource_type,
        resource_id=resource_id,
        resource_name=resource_name,
        details=_serialize_details(details),
        request_id=context.get("request_id"),
        method=context.get("method"),
        path=context.get("path"),
        ip_address=context.get("ip_address"),
        user_agent=context.get("user_agent"),
        status_code=status_code,
        response_time_ms=context.get("response_time_ms"),
        error_message=error_message,
    )

    try:
        db.add(log)
        db.commit()
    except Exception:
        db.rollback()
        logger.exception("Failed to persist operation log", extra={"operation": operation})

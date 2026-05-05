"""
Backup management APIs.
"""
from __future__ import annotations

import os
import shutil
from typing import List, Optional

from fastapi import APIRouter, Depends, HTTPException, Query, status
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.core.deps import get_current_user, require_super_admin
from app.core.response import ErrorCode, paginated, success
from app.database import get_db
from app.models import BackupRecord, Document, StorageDisk
from app.models.document import BackupSchedule
from app.services.backup import (
    FAILURE_STATUSES,
    SUCCESS_STATUSES,
    backup_document,
    backup_documents_batch,
    get_default_backup_disk,
    get_backup_disks,
    get_backup_history,
    get_backup_statistics,
    restore_from_backup,
    verify_backup,
)
from app.services import invalidate_statistics_cache
from app.services.audit import write_operation_log

router = APIRouter()


class BackupDiskCreate(BaseModel):
    name: str
    mount_path: str
    is_default: bool = False


class BackupDiskUpdate(BaseModel):
    name: Optional[str] = None
    is_default: Optional[bool] = None
    is_active: Optional[bool] = None


class BatchBackupRequest(BaseModel):
    document_ids: List[int]
    backup_disk_id: Optional[int] = None


class BackupTriggerRequest(BaseModel):
    backup_disk_id: Optional[int] = None


def _frontend_status(raw_status: str) -> str:
    if raw_status in SUCCESS_STATUSES:
        return "success"
    if raw_status in FAILURE_STATUSES:
        return "failed"
    return "pending"


def _refresh_disk_space(disk: StorageDisk) -> None:
    try:
        if os.path.exists(disk.mount_path):
            total, used, _ = shutil.disk_usage(disk.mount_path)
            disk.total_space = int(total)
            disk.used_space = int(used)
    except OSError:
        pass


def _serialize_disk(db: Session, disk: StorageDisk) -> dict:
    _refresh_disk_space(disk)
    backup_count = db.query(BackupRecord).filter(
        BackupRecord.backup_disk_id == disk.id,
        BackupRecord.status.in_(tuple(SUCCESS_STATUSES)),
    ).count()

    return {
        "id": disk.id,
        "name": disk.name,
        "mount_path": disk.mount_path,
        "is_default": bool(disk.is_default),
        "is_active": bool(disk.is_active),
        "backup_count": backup_count,
        "total_size": int(disk.total_space or 0),
        "used_size": int(disk.used_space or 0),
        "free_size": int(disk.free_space),
        "usage_percentage": round(disk.usage_percentage, 2),
        "created_at": disk.created_at.isoformat() if disk.created_at else None,
    }


def _get_backup_disk_or_404(db: Session, disk_id: int) -> StorageDisk:
    disk = db.query(StorageDisk).filter(
        StorageDisk.id == disk_id,
        StorageDisk.is_backup.is_(True),
    ).first()
    if disk is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=ErrorCode.NOT_FOUND.value,
        )
    return disk


@router.get("/disks")
async def list_backup_disks(
    current_user: dict = Depends(require_super_admin),
    db: Session = Depends(get_db),
):
    del current_user

    disks = get_backup_disks(db, include_inactive=True)
    items = [_serialize_disk(db, disk) for disk in disks]
    db.commit()
    return paginated(items, len(items), 1, max(len(items), 1))


@router.get("/availability")
async def get_backup_availability(
    current_user: dict = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    del current_user

    available_disk = get_default_backup_disk(db)

    return success({
        "available": available_disk is not None,
        "default_disk_id": available_disk.id if available_disk else None,
        "default_disk_name": available_disk.name if available_disk else None,
    })


@router.get("/disks/{disk_id}")
async def get_backup_disk(
    disk_id: int,
    current_user: dict = Depends(require_super_admin),
    db: Session = Depends(get_db),
):
    del current_user

    disk = _get_backup_disk_or_404(db, disk_id)
    payload = _serialize_disk(db, disk)
    db.commit()
    return success(payload)


@router.post("/disks", status_code=status.HTTP_201_CREATED)
async def create_backup_disk(
    disk_data: BackupDiskCreate,
    current_user: dict = Depends(require_super_admin),
    db: Session = Depends(get_db),
):
    del current_user

    duplicate = db.query(StorageDisk).filter(
        (StorageDisk.name == disk_data.name) | (StorageDisk.mount_path == disk_data.mount_path)
    ).first()
    if duplicate is not None:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=ErrorCode.DUPLICATE_ERROR.value,
        )

    os.makedirs(disk_data.mount_path, exist_ok=True)

    if disk_data.is_default:
        db.query(StorageDisk).filter(StorageDisk.is_backup.is_(True)).update({"is_default": False})

    disk = StorageDisk(
        name=disk_data.name,
        mount_path=disk_data.mount_path,
        is_default=disk_data.is_default,
        is_backup=True,
        is_active=True,
        total_space=0,
        used_space=0,
    )
    _refresh_disk_space(disk)
    db.add(disk)
    db.commit()
    db.refresh(disk)
    invalidate_statistics_cache()

    return success(_serialize_disk(db, disk))


@router.put("/disks/{disk_id}")
async def update_backup_disk(
    disk_id: int,
    disk_data: BackupDiskUpdate,
    current_user: dict = Depends(require_super_admin),
    db: Session = Depends(get_db),
):
    del current_user

    disk = _get_backup_disk_or_404(db, disk_id)

    if disk_data.name is not None and disk_data.name != disk.name:
        duplicate = db.query(StorageDisk).filter(
            StorageDisk.name == disk_data.name,
            StorageDisk.id != disk_id,
        ).first()
        if duplicate is not None:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=ErrorCode.DUPLICATE_ERROR.value,
            )
        disk.name = disk_data.name

    if disk_data.is_default:
        db.query(StorageDisk).filter(
            StorageDisk.is_backup.is_(True),
            StorageDisk.id != disk_id,
        ).update({"is_default": False})
        disk.is_default = True
    elif disk_data.is_default is False and disk.is_default:
        disk.is_default = False

    if disk_data.is_active is not None:
        disk.is_active = disk_data.is_active

    _refresh_disk_space(disk)
    db.commit()
    db.refresh(disk)
    invalidate_statistics_cache()

    return success(_serialize_disk(db, disk))


@router.patch("/disks/{disk_id}/default")
async def set_default_backup_disk(
    disk_id: int,
    current_user: dict = Depends(require_super_admin),
    db: Session = Depends(get_db),
):
    del current_user

    disk = _get_backup_disk_or_404(db, disk_id)
    db.query(StorageDisk).filter(StorageDisk.is_backup.is_(True)).update({"is_default": False})
    disk.is_default = True
    db.commit()
    db.refresh(disk)
    invalidate_statistics_cache()

    return success(_serialize_disk(db, disk))


@router.delete("/disks/{disk_id}")
async def delete_backup_disk(
    disk_id: int,
    current_user: dict = Depends(require_super_admin),
    db: Session = Depends(get_db),
):
    del current_user

    disk = _get_backup_disk_or_404(db, disk_id)
    backup_count = db.query(BackupRecord).filter(BackupRecord.backup_disk_id == disk_id).count()
    if backup_count > 0:
        disk.is_active = False
        db.commit()
        invalidate_statistics_cache()
        return success({
            "message": f"备份盘中已有 {backup_count} 条备份记录，已停用",
            "disk_id": disk_id,
            "is_active": False,
        })

    db.delete(disk)
    db.commit()
    invalidate_statistics_cache()
    return success({
        "message": "备份盘已删除",
        "disk_id": disk_id,
    })


@router.get("/records")
async def list_backup_records(
    disk_id: Optional[int] = Query(None),
    document_id: Optional[int] = Query(None),
    status_filter: Optional[str] = Query(None, alias="status"),
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    current_user: dict = Depends(require_super_admin),
    db: Session = Depends(get_db),
):
    del current_user

    history = get_backup_history(
        db,
        document_id=document_id,
        page=page,
        page_size=page_size,
        backup_disk_id=disk_id,
        status=status_filter,
    )

    serialized = []
    for item in history["items"]:
        serialized.append({
            **item,
            "status": _frontend_status(item["status"]),
        })

    return paginated(serialized, history["total"], page, page_size)


@router.get("/statistics")
async def get_backup_statistics_api(
    current_user: dict = Depends(require_super_admin),
    db: Session = Depends(get_db),
):
    del current_user
    return success(get_backup_statistics(db))


@router.post("/documents/{document_id}")
async def backup_single_document(
    document_id: int,
    request: BackupTriggerRequest,
    current_user: dict = Depends(require_super_admin),
    db: Session = Depends(get_db),
):
    document = db.query(Document).filter(Document.id == document_id).first()
    if document is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=ErrorCode.NOT_FOUND.value,
        )

    result = backup_document(db, document, request.backup_disk_id)
    if not result["success"]:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=result["error"],
        )
    invalidate_statistics_cache()

    write_operation_log(
        db,
        operation="document_backup",
        current_user=current_user,
        project_id=document.project_id,
        resource_type="document",
        resource_id=document.id,
        resource_name=document.title,
        details={
            "backup_record_id": result.get("backup_record_id"),
            "backup_disk_id": result.get("backup_disk_id"),
        },
        status_code=status.HTTP_200_OK,
    )

    return success(result)


@router.post("/documents/batch")
async def backup_documents(
    request: BatchBackupRequest,
    current_user: dict = Depends(require_super_admin),
    db: Session = Depends(get_db),
):
    result = backup_documents_batch(db, request.document_ids, request.backup_disk_id)
    invalidate_statistics_cache()
    write_operation_log(
        db,
        operation="document_backup_batch",
        current_user=current_user,
        resource_type="document_batch",
        resource_name="batch_backup",
        details={
            "document_ids": request.document_ids,
            "backup_disk_id": request.backup_disk_id,
            "result": result,
        },
        status_code=status.HTTP_200_OK,
    )
    return success(result)


@router.post("/records/{backup_id}/verify")
async def verify_backup_record(
    backup_id: int,
    current_user: dict = Depends(require_super_admin),
    db: Session = Depends(get_db),
):
    del current_user

    result = verify_backup(db, backup_id)
    return success({
        "valid": result["success"],
        "message": "备份校验成功" if result["success"] else result["error"],
        "backup_record_id": backup_id,
    })


@router.post("/records/{backup_id}/restore")
async def restore_backup_record(
    backup_id: int,
    current_user: dict = Depends(require_super_admin),
    db: Session = Depends(get_db),
):
    backup_record = db.query(BackupRecord).filter(BackupRecord.id == backup_id).first()
    if backup_record is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=ErrorCode.NOT_FOUND.value,
        )

    result = restore_from_backup(db, backup_record.document_id, backup_id)
    if not result["success"]:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=result["error"],
        )
    invalidate_statistics_cache()

    document = db.query(Document).filter(Document.id == backup_record.document_id).first()
    write_operation_log(
        db,
        operation="document_restore",
        current_user=current_user,
        project_id=document.project_id if document else None,
        resource_type="document",
        resource_id=backup_record.document_id,
        resource_name=document.title if document else f"document_{backup_record.document_id}",
        details={"backup_record_id": backup_id},
        status_code=status.HTTP_200_OK,
    )

    return success({
        "message": "备份恢复成功",
        **result,
    })


# ============ 备份计划管理 ============

class BackupScheduleRequest(BaseModel):
    name: str
    frequency: str = "daily"  # daily / weekly / monthly
    backup_disk_id: int
    project_id: Optional[int] = None
    is_active: bool = True


@router.get("/schedules")
async def list_backup_schedules(
    current_user: dict = Depends(require_super_admin),
    db: Session = Depends(get_db),
):
    """获取所有备份计划"""
    schedules = db.query(BackupSchedule).order_by(BackupSchedule.id.desc()).all()
    items = []
    for s in schedules:
        disk = db.query(StorageDisk).filter(StorageDisk.id == s.backup_disk_id).first()
        items.append({
            "id": s.id,
            "name": s.name,
            "frequency": s.frequency,
            "backup_disk_id": s.backup_disk_id,
            "backup_disk_name": disk.name if disk else "-",
            "project_id": s.project_id,
            "is_active": s.is_active,
            "last_run_at": s.last_run_at,
            "created_at": s.created_at,
        })
    return success(items)


@router.post("/schedules")
async def create_backup_schedule(
    data: BackupScheduleRequest,
    current_user: dict = Depends(require_super_admin),
    db: Session = Depends(get_db),
):
    """创建备份计划"""
    disk = db.query(StorageDisk).filter(StorageDisk.id == data.backup_disk_id).first()
    if not disk:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="备份盘不存在"
        )

    schedule = BackupSchedule(
        name=data.name,
        frequency=data.frequency,
        backup_disk_id=data.backup_disk_id,
        project_id=data.project_id,
        is_active=data.is_active,
        created_by=current_user["user_id"],
    )
    db.add(schedule)
    db.commit()
    db.refresh(schedule)
    return success({
        "id": schedule.id,
        "message": "备份计划已创建",
    })


@router.put("/schedules/{schedule_id}")
async def update_backup_schedule(
    schedule_id: int,
    data: BackupScheduleRequest,
    current_user: dict = Depends(require_super_admin),
    db: Session = Depends(get_db),
):
    """更新备份计划"""
    schedule = db.query(BackupSchedule).filter(BackupSchedule.id == schedule_id).first()
    if not schedule:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="计划不存在")

    schedule.name = data.name
    schedule.frequency = data.frequency
    schedule.backup_disk_id = data.backup_disk_id
    schedule.project_id = data.project_id
    schedule.is_active = data.is_active
    db.commit()
    return success({"message": "备份计划已更新", "id": schedule.id})


@router.delete("/schedules/{schedule_id}")
async def delete_backup_schedule(
    schedule_id: int,
    current_user: dict = Depends(require_super_admin),
    db: Session = Depends(get_db),
):
    """删除备份计划"""
    schedule = db.query(BackupSchedule).filter(BackupSchedule.id == schedule_id).first()
    if not schedule:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="计划不存在")
    db.delete(schedule)
    db.commit()
    return success({"message": "备份计划已删除"})

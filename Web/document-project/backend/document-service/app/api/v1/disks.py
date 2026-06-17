"""
硬盘管理 API
包含主存储硬盘和备份硬盘管理
"""
from fastapi import APIRouter, Depends, HTTPException, status, Query
from sqlalchemy.orm import Session
from sqlalchemy import func
from typing import Optional, List
from datetime import datetime
from pydantic import BaseModel, ConfigDict
import os
import shutil
import hashlib

from app.database import get_db
from app.core.deps import (
    get_current_user,
    require_super_admin,
    require_root_admin,
    is_super_admin_or_higher
)
from app.models import StorageDisk, Project, Document, Folder
from app.schemas.project import (
    StorageDiskCreate,
    StorageDiskUpdate,
    StorageDiskResponse,
    StorageDiskListResponse
)
from app.core.response import success, paginated, ErrorCode
from app.config import settings
from app.services import invalidate_statistics_cache
from app.services.audit import write_operation_log

router = APIRouter()


# =====================================================
# 备份硬盘 Schema
# =====================================================

class BackupDiskCreate(BaseModel):
    """创建备份硬盘配置"""
    name: str
    mount_path: str
    is_default: bool = False


class BackupDiskUpdate(BaseModel):
    """更新备份硬盘配置"""
    name: Optional[str] = None
    is_default: Optional[bool] = None
    is_active: Optional[bool] = None


class BackupDiskResponse(BaseModel):
    """备份硬盘响应"""
    id: int
    name: str
    mount_path: str
    is_default: bool
    is_active: bool
    backup_count: int = 0
    total_size: int = 0
    used_size: int = 0
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)


class BackupRecordResponse(BaseModel):
    """备份记录响应"""
    id: int
    document_id: int
    document_title: str
    backup_disk_id: int
    backup_disk_name: str
    file_size: int
    checksum: str
    status: str
    created_at: datetime


@router.post("", status_code=status.HTTP_201_CREATED)
async def create_disk(
    disk_data: StorageDiskCreate,
    current_user: dict = Depends(require_super_admin),
    db: Session = Depends(get_db)
):
    """
    添加硬盘配置（仅超级管理员）
    """
    # 检查硬盘名称是否已存在
    existing = db.query(StorageDisk).filter(
        StorageDisk.name == disk_data.name
    ).first()
    if existing:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=ErrorCode.DUPLICATE_ERROR.value
        )

    # 检查挂载路径是否已存在
    existing = db.query(StorageDisk).filter(
        StorageDisk.mount_path == disk_data.mount_path
    ).first()
    if existing:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=ErrorCode.DUPLICATE_ERROR.value
        )

    # 创建硬盘配置
    disk = StorageDisk(
        name=disk_data.name,
        mount_path=disk_data.mount_path,
        total_space=disk_data.total_space,
        used_space=0,
        is_active=True
    )
    db.add(disk)
    db.commit()
    db.refresh(disk)
    invalidate_statistics_cache()

    write_operation_log(
        db,
        operation="disk_create",
        current_user=current_user,
        resource_type="disk",
        resource_id=disk.id,
        resource_name=disk.name,
        details={
            "mount_path": disk.mount_path,
            "total_space": disk.total_space,
        },
        status_code=status.HTTP_201_CREATED,
    )

    return success(_enrich_disk_response(disk, db))


@router.get("")
async def list_disks(
    current_user: dict = Depends(require_super_admin),
    db: Session = Depends(get_db)
):
    """
    获取硬盘列表（仅超级管理员）
    """
    disks = db.query(StorageDisk).order_by(StorageDisk.id).all()
    items = [_enrich_disk_response(d, db) for d in disks]

    return paginated(items, len(items), 1, len(items))


@router.get("/scan")
async def scan_available_paths(
    current_user: dict = Depends(require_super_admin)
):
    """
    扫描系统可用的存储路径（仅超级管理员）

    返回可用的磁盘/目录列表，供管理员选择挂载
    """
    import platform
    import os
    from typing import List, Dict

    available_paths: List[Dict] = []

    # 根据操作系统扫描不同的路径
    if platform.system() == 'Windows':
        # Windows: 扫描所有盘符
        for letter in 'CDEFGHIJKLMNOPQRSTUVWXYZ':
            drive = f"{letter}:\\"
            try:
                if os.path.exists(drive):
                    usage = os.statvfs(drive) if hasattr(os, 'statvfs') else None
                    if usage:
                        total = usage.f_blocks * usage.f_bsize
                        free = usage.f_bavail * usage.f_bsize
                        used = total - free
                    else:
                        # Windows 下使用 shutil 获取磁盘信息
                        try:
                            import shutil
                            total, used, free = shutil.disk_usage(drive)
                        except:
                            total, used, free = 0, 0, 0

                    available_paths.append({
                        "path": drive,
                        "name": f"本地磁盘 {letter}",
                        "total_space": total,
                        "free_space": free,
                        "used_space": used,
                        "type": "local_disk"
                    })
            except Exception:
                pass
    else:
        # Linux/Unix: 扫描 /mnt 和 /media 目录
        common_mount_points = [
            '/mnt', '/media', '/storage', '/data',
            '/disk1', '/disk2', '/disk3', '/disk4', '/disk5', '/disk6'
        ]
        for mount_base in common_mount_points:
            if os.path.exists(mount_base):
                try:
                    usage = os.statvfs(mount_base)
                    total = usage.f_blocks * usage.f_bsize
                    free = usage.f_bavail * usage.f_bsize
                    used = total - free

                    available_paths.append({
                        "path": mount_base,
                        "name": mount_base.split('/')[-1] or mount_base,
                        "total_space": total,
                        "free_space": free,
                        "used_space": used,
                        "type": "mount_point"
                    })
                except Exception:
                    pass

    return success({
        "items": available_paths,
        "total": len(available_paths)
    })


@router.get("/{disk_id}")
async def get_disk(
    disk_id: int,
    current_user: dict = Depends(require_super_admin),
    db: Session = Depends(get_db)
):
    """
    获取硬盘详情（仅超级管理员）
    """
    disk = db.query(StorageDisk).filter(StorageDisk.id == disk_id).first()
    if not disk:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=ErrorCode.NOT_FOUND.value
        )

    return success(_enrich_disk_response(disk, db))


@router.put("/{disk_id}")
async def update_disk(
    disk_id: int,
    disk_data: StorageDiskUpdate,
    current_user: dict = Depends(require_super_admin),
    db: Session = Depends(get_db)
):
    """
    更新硬盘信息（仅超级管理员）
    """
    disk = db.query(StorageDisk).filter(StorageDisk.id == disk_id).first()
    if not disk:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=ErrorCode.NOT_FOUND.value
        )

    # 更新字段
    if disk_data.name is not None:
        # 检查名称是否被其他硬盘使用
        existing = db.query(StorageDisk).filter(
            StorageDisk.name == disk_data.name,
            StorageDisk.id != disk_id
        ).first()
        if existing:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=ErrorCode.DUPLICATE_ERROR.value
            )
        disk.name = disk_data.name

    if disk_data.total_space is not None:
        if disk_data.total_space < disk.used_space:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=ErrorCode.VALIDATION_ERROR.value
            )
        disk.total_space = disk_data.total_space

    if disk_data.is_active is not None:
        disk.is_active = disk_data.is_active

    db.commit()
    db.refresh(disk)
    invalidate_statistics_cache()

    write_operation_log(
        db,
        operation="disk_update",
        current_user=current_user,
        resource_type="disk",
        resource_id=disk.id,
        resource_name=disk.name,
        details=disk_data.model_dump(exclude_none=True),
        status_code=status.HTTP_200_OK,
    )

    return success(_enrich_disk_response(disk, db))


@router.delete("/{disk_id}")
async def delete_disk(
    disk_id: int,
    current_user: dict = Depends(require_root_admin),
    db: Session = Depends(get_db)
):
    """
    删除/停用硬盘（仅 root 管理员）

    注意：只能删除没有项目使用的硬盘
    """
    disk = db.query(StorageDisk).filter(StorageDisk.id == disk_id).first()
    if not disk:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=ErrorCode.NOT_FOUND.value
        )

    # 检查是否有项目使用
    project_count = db.query(Project).filter(
        Project.storage_disk_id == disk_id
    ).count()

    if project_count > 0:
        # 不删除，只是停用
        disk.is_active = False
        db.commit()
        invalidate_statistics_cache()
        write_operation_log(
            db,
            operation="disk_disable",
            current_user=current_user,
            resource_type="disk",
            resource_id=disk.id,
            resource_name=disk.name,
            details={"project_count": project_count},
            status_code=status.HTTP_200_OK,
        )
        return success({
            "message": f"硬盘被 {project_count} 个项目使用，已停用",
            "disk_id": disk_id,
            "is_active": False
        })

    # 没有项目使用，可以删除
    disk_name = disk.name
    db.delete(disk)
    db.commit()
    invalidate_statistics_cache()

    write_operation_log(
        db,
        operation="disk_delete",
        current_user=current_user,
        resource_type="disk",
        resource_id=disk_id,
        resource_name=disk_name,
        status_code=status.HTTP_200_OK,
    )

    return success({
        "message": "硬盘已删除",
        "disk_id": disk_id
    })


# =====================================================
# 辅助函数
# =====================================================

def _enrich_disk_response(disk: StorageDisk, db: Session) -> StorageDiskResponse:
    """丰富硬盘响应数据"""
    # 获取使用该硬盘的项目数量
    project_count = db.query(Project).filter(
        Project.storage_disk_id == disk.id
    ).count()

    return StorageDiskResponse(
        id=disk.id,
        name=disk.name,
        mount_path=disk.mount_path,
        total_space=disk.total_space,
        used_space=disk.used_space,
        free_space=disk.free_space,
        usage_percentage=disk.usage_percentage,
        is_active=disk.is_active,
        project_count=project_count,
        created_at=disk.created_at
    )

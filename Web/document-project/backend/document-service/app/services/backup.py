"""
Backup service helpers.
"""
from __future__ import annotations

from datetime import datetime, timezone
import hashlib
import logging
import os
import shutil
from typing import Dict, List, Optional

from sqlalchemy import func
from sqlalchemy.orm import Session

from app.models import BackupRecord, Document, Project, StorageDisk

logger = logging.getLogger(__name__)

SUCCESS_STATUSES = {"completed", "verified"}
FAILURE_STATUSES = {"failed", "corrupted"}


def get_default_backup_disk(db: Session) -> Optional[StorageDisk]:
    return db.query(StorageDisk).filter(
        StorageDisk.is_backup.is_(True),
        StorageDisk.is_default.is_(True),
        StorageDisk.is_active.is_(True),
    ).order_by(StorageDisk.id.asc()).first()


def get_backup_disks(db: Session, include_inactive: bool = True) -> List[StorageDisk]:
    query = db.query(StorageDisk).filter(StorageDisk.is_backup.is_(True))
    if not include_inactive:
        query = query.filter(StorageDisk.is_active.is_(True))
    return query.order_by(StorageDisk.id.asc()).all()


def calculate_checksum(file_path: str) -> str:
    hash_md5 = hashlib.md5()
    with open(file_path, "rb") as file_obj:
        for chunk in iter(lambda: file_obj.read(8192), b""):
            hash_md5.update(chunk)
    return hash_md5.hexdigest()


def _remove_file_quietly(file_path: Optional[str]) -> None:
    if not file_path:
        return
    try:
        if os.path.exists(file_path):
            os.remove(file_path)
    except OSError:
        pass


def backup_document(db: Session, document: Document, backup_disk_id: Optional[int] = None) -> Dict:
    backup_path: Optional[str] = None
    temp_backup_path: Optional[str] = None
    try:
        if not os.path.exists(document.file_path):
            return {
                "success": False,
                "error": "源文件不存在",
                "document_id": document.id,
            }

        if backup_disk_id is not None:
            backup_disk = db.query(StorageDisk).filter(
                StorageDisk.id == backup_disk_id,
                StorageDisk.is_backup.is_(True),
                StorageDisk.is_active.is_(True),
            ).first()
        else:
            backup_disk = get_default_backup_disk(db)

        if backup_disk is None:
            return {
                "success": False,
                "error": "没有可用的备份盘",
                "document_id": document.id,
            }

        file_size = int(document.file_size or os.path.getsize(document.file_path))
        if backup_disk.free_space < file_size:
            return {
                "success": False,
                "error": "备份盘空间不足",
                "document_id": document.id,
            }

        backup_dir = os.path.join(
            backup_disk.mount_path,
            "backups",
            f"project_{document.project_id}",
            f"doc_{document.id}",
        )
        os.makedirs(backup_dir, exist_ok=True)

        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        backup_filename = f"{timestamp}_{document.file_name}"
        backup_path = os.path.join(backup_dir, backup_filename)
        temp_backup_path = f"{backup_path}.part"
        shutil.copy2(document.file_path, temp_backup_path)
        os.replace(temp_backup_path, backup_path)

        checksum = calculate_checksum(backup_path)
        backup_record = BackupRecord(
            document_id=document.id,
            backup_disk_id=backup_disk.id,
            backup_path=backup_path,
            file_size=file_size,
            checksum=checksum,
            status="completed",
        )
        db.add(backup_record)

        document.is_backed_up = 1
        document.backed_up_at = datetime.now(timezone.utc)
        document.backup_disk_id = backup_disk.id
        backup_disk.used_space = int(backup_disk.used_space or 0) + file_size

        db.commit()
        db.refresh(backup_record)

        logger.info("Document %s backed up to disk %s", document.id, backup_disk.id)

        return {
            "success": True,
            "document_id": document.id,
            "backup_record_id": backup_record.id,
            "backup_path": backup_path,
            "backup_disk_id": backup_disk.id,
            "backup_disk_name": backup_disk.name,
            "file_size": file_size,
            "checksum": checksum,
            "status": backup_record.status,
            "backed_up_at": document.backed_up_at.isoformat() if document.backed_up_at else None,
        }
    except Exception as exc:
        db.rollback()
        _remove_file_quietly(temp_backup_path)
        _remove_file_quietly(backup_path)
        logger.exception("Backup failed for document %s", document.id)
        return {
            "success": False,
            "error": str(exc),
            "document_id": document.id,
        }


def backup_documents_batch(db: Session, document_ids: List[int], backup_disk_id: Optional[int] = None) -> Dict:
    results: List[Dict] = []
    success_count = 0
    failure_count = 0

    for document_id in document_ids:
        document = db.query(Document).filter(Document.id == document_id).first()
        if document is None:
            results.append({
                "document_id": document_id,
                "success": False,
                "error": "文档不存在",
            })
            failure_count += 1
            continue

        result = backup_document(db, document, backup_disk_id)
        results.append(result)
        if result["success"]:
            success_count += 1
        else:
            failure_count += 1

    return {
        "total": len(document_ids),
        "success_count": success_count,
        "failure_count": failure_count,
        "results": results,
    }


def verify_backup(db: Session, backup_record_id: int) -> Dict:
    backup_record = db.query(BackupRecord).filter(BackupRecord.id == backup_record_id).first()
    if backup_record is None:
        return {
            "success": False,
            "error": "备份记录不存在",
        }

    if not os.path.exists(backup_record.backup_path):
        backup_record.status = "failed"
        backup_record.error_message = "备份文件不存在"
        backup_record.verified_at = datetime.now(timezone.utc)
        db.commit()
        return {
            "success": False,
            "error": "备份文件不存在",
            "backup_record_id": backup_record_id,
        }

    current_checksum = calculate_checksum(backup_record.backup_path)
    actual_size = os.path.getsize(backup_record.backup_path)

    if current_checksum != backup_record.checksum or actual_size != backup_record.file_size:
        backup_record.status = "corrupted"
        backup_record.error_message = "备份文件校验失败"
        backup_record.verified_at = datetime.now(timezone.utc)
        db.commit()
        return {
            "success": False,
            "error": "备份文件校验失败",
            "backup_record_id": backup_record_id,
        }

    backup_record.status = "verified"
    backup_record.error_message = None
    backup_record.verified_at = datetime.now(timezone.utc)
    db.commit()

    return {
        "success": True,
        "backup_record_id": backup_record_id,
        "checksum": current_checksum,
        "verified_at": backup_record.verified_at.isoformat() if backup_record.verified_at else None,
    }


def restore_from_backup(db: Session, document_id: int, backup_record_id: Optional[int] = None) -> Dict:
    document = db.query(Document).filter(Document.id == document_id).first()
    if document is None:
        return {
            "success": False,
            "error": "文档不存在",
        }

    query = db.query(BackupRecord).filter(BackupRecord.document_id == document_id)
    if backup_record_id is not None:
        query = query.filter(BackupRecord.id == backup_record_id)
    else:
        query = query.filter(BackupRecord.status.in_(tuple(SUCCESS_STATUSES)))

    backup_record = query.order_by(BackupRecord.created_at.desc()).first()
    if backup_record is None:
        return {
            "success": False,
            "error": "没有可用的备份记录",
        }

    if not os.path.exists(backup_record.backup_path):
        return {
            "success": False,
            "error": "备份文件不存在",
        }

    try:
        os.makedirs(os.path.dirname(document.file_path), exist_ok=True)
        temp_restore_path = f"{document.file_path}.restore.part"
        shutil.copy2(backup_record.backup_path, temp_restore_path)
        if os.path.exists(document.file_path):
            shutil.move(document.file_path, f"{document.file_path}.corrupted")

        os.replace(temp_restore_path, document.file_path)
        document.is_backed_up = 1
        document.backup_disk_id = backup_record.backup_disk_id
        document.backed_up_at = document.backed_up_at or datetime.now(timezone.utc)
        db.commit()

        return {
            "success": True,
            "document_id": document_id,
            "backup_record_id": backup_record.id,
            "restored_at": datetime.now(timezone.utc).isoformat(),
        }
    except Exception as exc:
        db.rollback()
        _remove_file_quietly(f"{document.file_path}.restore.part")
        logger.exception("Restore failed for document %s", document_id)
        return {
            "success": False,
            "error": str(exc),
            "document_id": document_id,
        }


def get_backup_statistics(db: Session) -> Dict:
    disks = get_backup_disks(db, include_inactive=True)
    total_records = db.query(BackupRecord).count()
    total_backup_size = db.query(func.sum(BackupRecord.file_size)).filter(
        BackupRecord.status.in_(tuple(SUCCESS_STATUSES))
    ).scalar() or 0
    failure_count = db.query(BackupRecord).filter(
        BackupRecord.status.in_(tuple(FAILURE_STATUSES))
    ).count()
    success_count = db.query(BackupRecord).filter(
        BackupRecord.status.in_(tuple(SUCCESS_STATUSES))
    ).count()
    last_backup = db.query(BackupRecord).order_by(BackupRecord.created_at.desc()).first()

    return {
        "total_disks": len(disks),
        "active_disks": sum(1 for disk in disks if disk.is_active),
        "total_backups": total_records,
        "total_backup_size": int(total_backup_size),
        "success_rate": round((success_count / total_records) * 100, 2) if total_records else 100.0,
        "recent_failures": failure_count,
        "last_backup_time": last_backup.created_at.isoformat() if last_backup and last_backup.created_at else None,
    }


def get_backup_history(
    db: Session,
    document_id: Optional[int] = None,
    page: int = 1,
    page_size: int = 20,
    backup_disk_id: Optional[int] = None,
    status: Optional[str] = None,
) -> Dict:
    query = db.query(BackupRecord)

    if document_id is not None:
        query = query.filter(BackupRecord.document_id == document_id)
    if backup_disk_id is not None:
        query = query.filter(BackupRecord.backup_disk_id == backup_disk_id)
    if status:
        if status == "success":
            query = query.filter(BackupRecord.status.in_(tuple(SUCCESS_STATUSES)))
        elif status == "failed":
            query = query.filter(BackupRecord.status.in_(tuple(FAILURE_STATUSES)))
        elif status == "pending":
            query = query.filter(~BackupRecord.status.in_(tuple(SUCCESS_STATUSES | FAILURE_STATUSES)))
        else:
            query = query.filter(BackupRecord.status == status)

    total = query.count()
    records = query.order_by(BackupRecord.created_at.desc()).offset(
        (page - 1) * page_size
    ).limit(page_size).all()

    items = []
    for record in records:
        document = db.query(Document).filter(Document.id == record.document_id).first()
        disk = db.query(StorageDisk).filter(StorageDisk.id == record.backup_disk_id).first()
        project_name = None
        if document is not None and document.project_id is not None:
            project = db.query(Project).filter(Project.id == document.project_id).first()
            project_name = project.name if project else None

        items.append({
            "id": record.id,
            "document_id": record.document_id,
            "document_title": document.title if document else "未知文档",
            "project_name": project_name or "未知项目",
            "backup_disk_id": record.backup_disk_id,
            "backup_disk_name": disk.name if disk else "未知备份盘",
            "file_size": int(record.file_size or 0),
            "checksum": record.checksum,
            "status": record.status,
            "error_message": record.error_message,
            "created_at": record.created_at.isoformat() if record.created_at else None,
            "verified_at": record.verified_at.isoformat() if record.verified_at else None,
        })

    return {
        "items": items,
        "total": total,
        "page": page,
        "page_size": page_size,
    }

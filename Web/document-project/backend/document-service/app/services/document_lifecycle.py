"""
Document lifecycle helpers for counters, disk usage and staged file deletion.
"""
from __future__ import annotations

import os
from typing import Optional
from uuid import uuid4

from sqlalchemy.orm import Session

from app.models import Document, Folder, StorageDisk


def adjust_folder_counts(
    db: Session,
    folder_id: Optional[int],
    *,
    total_delta: int = 0,
    approved_delta: int = 0,
) -> None:
    if folder_id is None or (total_delta == 0 and approved_delta == 0):
        return

    folder = db.query(Folder).filter(Folder.id == folder_id).first()
    if folder is None:
        return

    folder.current_total_count = max(int(folder.current_total_count or 0) + total_delta, 0)
    folder.current_approved_count = max(int(folder.current_approved_count or 0) + approved_delta, 0)


def adjust_disk_usage_in_session(db: Session, disk_id: Optional[int], delta_bytes: int) -> None:
    if disk_id is None or delta_bytes == 0:
        return

    disk = db.query(StorageDisk).filter(StorageDisk.id == disk_id).first()
    if disk is None:
        return

    new_used_space = int(disk.used_space or 0) + int(delta_bytes)
    if new_used_space < 0:
        new_used_space = 0
    elif disk.total_space and new_used_space > int(disk.total_space):
        raise ValueError(f"硬盘空间不足：需要调整 {delta_bytes} 字节")

    disk.used_space = new_used_space


def transition_document_status(db: Session, document: Document, new_status: str) -> None:
    old_status = document.status
    if old_status == new_status:
        return

    approved_delta = 0
    if old_status == "approved":
        approved_delta -= 1
    if new_status == "approved":
        approved_delta += 1

    adjust_folder_counts(db, document.folder_id, approved_delta=approved_delta)
    document.status = new_status


def stage_file_for_removal(file_path: Optional[str]) -> Optional[str]:
    if not file_path or not os.path.exists(file_path):
        return None

    staged_path = f"{file_path}.deleting.{uuid4().hex}"
    os.replace(file_path, staged_path)
    return staged_path


def restore_staged_file(original_path: Optional[str], staged_path: Optional[str]) -> None:
    if not original_path or not staged_path or not os.path.exists(staged_path):
        return
    try:
        os.replace(staged_path, original_path)
    except OSError:
        pass


def finalize_staged_file(staged_path: Optional[str]) -> None:
    if not staged_path or not os.path.exists(staged_path):
        return
    try:
        os.remove(staged_path)
    except OSError:
        pass

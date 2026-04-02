"""
Folder metric helpers based on live document aggregation.
"""
from __future__ import annotations

from typing import Iterable

from sqlalchemy import case, func
from sqlalchemy.orm import Session

from app.models import Document


def get_folder_live_metrics(db: Session, folder_ids: Iterable[int]) -> dict[int, dict[str, int]]:
    normalized_ids = sorted({int(folder_id) for folder_id in folder_ids if folder_id is not None})
    if not normalized_ids:
        return {}

    approved_case = case((Document.status == "approved", 1), else_=0)
    rows = db.query(
        Document.folder_id,
        func.count(Document.id),
        func.sum(approved_case),
    ).filter(
        Document.folder_id.in_(normalized_ids)
    ).group_by(Document.folder_id).all()

    result = {
        folder_id: {
            "current_total_count": 0,
            "current_approved_count": 0,
        }
        for folder_id in normalized_ids
    }

    for folder_id, total_count, approved_count in rows:
        result[int(folder_id)] = {
            "current_total_count": int(total_count or 0),
            "current_approved_count": int(approved_count or 0),
        }

    return result

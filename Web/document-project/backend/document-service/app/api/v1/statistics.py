"""
统计监控 API
支持文件夹级别的进度统计（target_count/cap_count）
"""
from fastapi import APIRouter, Depends, HTTPException, status, Query
from sqlalchemy.orm import Session
from sqlalchemy import func
from typing import Optional, List
from datetime import datetime, timedelta
import json

from app.database import get_db
from app.core.deps import (
    get_current_user,
    require_super_admin,
    require_project_admin,
    require_project_access,
    is_super_admin_or_higher,
    is_project_admin_or_higher,
    is_super_admin
)
from app.models import (
    ApprovalRecord,
    OperationLog,
    Project,
    StorageDisk,
    ProjectMember,
    Document,
    DocumentTemplate,
    MemberRequest,
    DocumentView,
    DocumentDownload,
    Folder,
)
from app.services import (
    get_disk_usage_warning,
    get_folder_live_metrics,
    get_statistics_cache,
    set_statistics_cache,
)
from app.core.response import success, paginated, ErrorCode

router = APIRouter()


def _folder_metric_map(db: Session, folders: list[Folder]) -> dict[int, dict[str, int]]:
    return get_folder_live_metrics(db, [folder.id for folder in folders])


def _folder_counts(metrics_map: dict[int, dict[str, int]], folder_id: int) -> tuple[int, int]:
    metrics = metrics_map.get(folder_id, {})
    return (
        int(metrics.get("current_total_count", 0)),
        int(metrics.get("current_approved_count", 0)),
    )


def _serialize_operation_log(log: OperationLog) -> dict:
    details = None
    if log.details:
        try:
            details = json.loads(log.details)
        except json.JSONDecodeError:
            details = {"raw": log.details}

    return {
        "id": str(log.id),
        "action": log.action,
        "user_id": int(log.user_id) if log.user_id is not None else 0,
        "project_id": int(log.project_id) if log.project_id is not None else None,
        "resource_type": log.resource_type or "unknown",
        "resource_id": int(log.resource_id) if log.resource_id is not None else 0,
        "resource_name": log.resource_name or "-",
        "details": details,
        "created_at": log.created_at.isoformat() if log.created_at else None,
    }


@router.get("/overview")
async def get_overview_statistics(
    current_user: dict = Depends(require_super_admin),
    db: Session = Depends(get_db)
):
    """
    总览统计（仅超级管理员）
    """
    cache_key = "statistics_overview"
    cached = get_statistics_cache(cache_key)
    if cached:
        return success(cached)

    # 项目统计
    total_projects = db.query(Project).count()
    active_projects = db.query(Project).filter(Project.status == "active").count()
    archived_projects = db.query(Project).filter(Project.status == "archived").count()

    # 成员统计
    total_members = db.query(ProjectMember).distinct(ProjectMember.user_id).count()
    pending_requests = db.query(MemberRequest).filter(
        MemberRequest.status == "pending"
    ).count()

    # 文档统计
    total_documents = db.query(Document).count()
    pending_approval = db.query(Document).filter(
        Document.status == "pending_approval"
    ).count()
    approved_documents = db.query(Document).filter(
        Document.status == "approved"
    ).count()

    # 存储统计
    total_storage = db.query(func.sum(StorageDisk.total_space)).scalar() or 0
    used_storage = db.query(func.sum(StorageDisk.used_space)).scalar() or 0

    # 硬盘告警
    disk_warnings = get_disk_usage_warning(db, threshold=80.0)

    result = {
        "projects": {
            "total": total_projects,
            "active": active_projects,
            "archived": archived_projects
        },
        "members": {
            "total": total_members,
            "pending_requests": pending_requests
        },
        "documents": {
            "total": total_documents,
            "pending_approval": pending_approval,
            "approved": approved_documents
        },
        "storage": {
            "total": total_storage,
            "used": used_storage,
            "free": total_storage - used_storage,
            "usage_percentage": (used_storage / total_storage * 100) if total_storage > 0 else 0
        },
        "disk_warnings": disk_warnings,
        "updated_at": datetime.now().isoformat()
    }

    set_statistics_cache(cache_key, result)
    return success(result)


@router.get("/projects/{project_id}/completion")
async def get_project_completion(
    project_id: int,
    current_user: dict = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """
    项目上传完整度统计

    计算方式：已上传文档数 / 模板要求数
    """
    user_id = current_user["user_id"]

    # 检查项目访问权限
    require_project_access(user_id, project_id, db, current_user)

    # 获取项目信息
    project = db.query(Project).filter(Project.id == project_id).first()
    if not project:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=ErrorCode.NOT_FOUND.value
        )

    # 获取模板列表
    templates = db.query(DocumentTemplate).filter(
        DocumentTemplate.project_id == project_id
    ).all()

    # 统计每个模板的上传情况
    template_status = []
    for template in templates:
        doc_count = db.query(Document).filter(
            Document.project_id == project_id,
            Document.template_id == template.id
        ).count()

        template_status.append({
            "template_id": template.id,
            "template_name": template.name,
            "is_required": template.is_required,
            "uploaded": doc_count > 0,
            "document_count": doc_count
        })

    # 计算完整度
    required_templates = [t for t in template_status if t["is_required"]]
    uploaded_required = [t for t in required_templates if t["uploaded"]]

    completion_rate = 0
    if required_templates:
        completion_rate = len(uploaded_required) / len(required_templates) * 100

    return success({
        "project_id": project_id,
        "project_name": project.name,
        "total_templates": len(templates),
        "required_templates": len(required_templates),
        "uploaded_required": len(uploaded_required),
        "completion_rate": round(completion_rate, 2),
        "template_status": template_status
    })


@router.get("/documents/popular")
async def get_popular_documents(
    days: int = Query(7, ge=1, le=30, description="统计天数"),
    limit: int = Query(10, ge=1, le=50, description="返回数量"),
    current_user: dict = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """
    热门文档排行

    基于浏览量和下载量综合计算
    """
    user_id = current_user["user_id"]

    start_date = datetime.now() - timedelta(days=days)

    # 构建基础查询（只能看到有权限的文档）
    query = db.query(Document)
    if not is_super_admin(current_user):
        member_project_ids = db.query(ProjectMember.project_id).filter(
            ProjectMember.user_id == user_id
        ).subquery()
        query = query.filter(Document.project_id.in_(member_project_ids))

    documents = query.all()

    # 统计每个文档的浏览量和下载量
    doc_stats = []
    for doc in documents:
        view_count = db.query(DocumentView).filter(
            DocumentView.document_id == doc.id,
            DocumentView.created_at >= start_date
        ).count()

        download_count = db.query(DocumentDownload).filter(
            DocumentDownload.document_id == doc.id,
            DocumentDownload.created_at >= start_date
        ).count()

        # 综合评分：浏览量 + 下载量 * 2
        score = view_count + download_count * 2

        if score > 0:
            doc_stats.append({
                "document_id": doc.id,
                "title": doc.title,
                "file_name": doc.file_name,
                "view_count": view_count,
                "download_count": download_count,
                "score": score
            })

    # 按评分排序
    doc_stats.sort(key=lambda x: x["score"], reverse=True)

    return success({
        "period_days": days,
        "items": doc_stats[:limit],
        "total": len(doc_stats)
    })


@router.get("/storage")
async def get_storage_statistics(
    current_user: dict = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """
    存储空间监控

    - 超级管理员：看到所有硬盘信息
    - 普通用户：只能看到自己参与项目所在硬盘的信息
    """
    user_id = current_user["user_id"]

    if is_super_admin(current_user):
        disks = db.query(StorageDisk).all()
    else:
        # 获取用户参与项目的硬盘
        member_project_ids = db.query(ProjectMember.project_id).filter(
            ProjectMember.user_id == user_id
        ).subquery()
        disk_ids = db.query(Project.storage_disk_id).filter(
            Project.id.in_(member_project_ids)
        ).distinct().subquery()
        disks = db.query(StorageDisk).filter(StorageDisk.id.in_(disk_ids)).all()

    disk_info = []
    for disk in disks:
        # 获取使用该硬盘的项目数量
        project_count = db.query(Project).filter(
            Project.storage_disk_id == disk.id
        ).count()

        disk_info.append({
            "id": disk.id,
            "name": disk.name,
            "mount_path": disk.mount_path,
            "total_space": disk.total_space,
            "used_space": disk.used_space,
            "free_space": disk.free_space,
            "usage_percentage": round(disk.usage_percentage, 2),
            "is_active": disk.is_active,
            "project_count": project_count,
            "warning": disk.usage_percentage >= 80
        })

    total_space = sum(d["total_space"] for d in disk_info)
    used_space = sum(d["used_space"] for d in disk_info)

    return success({
        "disks": disk_info,
        "summary": {
            "total_disks": len(disk_info),
            "active_disks": len([d for d in disk_info if d["is_active"]]),
            "warning_disks": len([d for d in disk_info if d["warning"]]),
            "total_space": total_space,
            "used_space": used_space,
            "free_space": total_space - used_space,
            "usage_percentage": round((used_space / total_space * 100) if total_space > 0 else 0, 2)
        }
    })


@router.get("/logs")
async def get_operation_logs(
    project_id: Optional[int] = Query(None, description="项目ID过滤"),
    user_id: Optional[int] = Query(None, description="用户ID过滤"),
    action: Optional[str] = Query(None, description="操作类型"),
    start_date: Optional[datetime] = Query(None, description="开始日期"),
    end_date: Optional[datetime] = Query(None, description="结束日期"),
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    current_user: dict = Depends(require_super_admin),
    db: Session = Depends(get_db)
):
    """操作日志查询（仅超级管理员）"""
    query = db.query(OperationLog)

    if project_id:
        query = query.filter(OperationLog.project_id == project_id)
    if user_id:
        query = query.filter(OperationLog.user_id == user_id)
    if action:
        query = query.filter(OperationLog.action == action)
    if start_date:
        query = query.filter(OperationLog.created_at >= start_date)
    if end_date:
        query = query.filter(OperationLog.created_at <= end_date)

    total = query.count()
    logs = query.order_by(OperationLog.created_at.desc(), OperationLog.id.desc()).offset(
        (page - 1) * page_size
    ).limit(page_size).all()

    return paginated([_serialize_operation_log(log) for log in logs], total, page, page_size)


@router.get("/export")
async def export_statistics(
    format: str = Query("json", description="导出格式：json 或 csv"),
    current_user: dict = Depends(require_super_admin),
    db: Session = Depends(get_db)
):
    """
    导出统计数据（仅超级管理员）
    """
    from fastapi.responses import Response

    # 直接查询统计数据（避免调用其他API导致的响应格式问题）
    # 项目统计
    total_projects = db.query(Project).count()
    active_projects = db.query(Project).filter(Project.status == "active").count()

    # 成员统计
    total_members = db.query(ProjectMember).distinct(ProjectMember.user_id).count()
    pending_requests = db.query(MemberRequest).filter(
        MemberRequest.status == "pending"
    ).count()

    # 文档统计
    total_documents = db.query(Document).count()
    pending_approval = db.query(Document).filter(
        Document.status == "pending_approval"
    ).count()

    # 存储统计
    total_storage = db.query(func.sum(StorageDisk.total_space)).scalar() or 0
    used_storage = db.query(func.sum(StorageDisk.used_space)).scalar() or 0

    overview = {
        "projects": {
            "total": total_projects,
            "active": active_projects
        },
        "documents": {
            "total": total_documents,
            "pending_approval": pending_approval
        },
        "members": {
            "total": total_members,
            "pending_requests": pending_requests
        },
        "storage": {
            "total": total_storage,
            "used": used_storage,
            "usage_percentage": (used_storage / total_storage * 100) if total_storage > 0 else 0
        }
    }

    # 硬盘列表
    disks = db.query(StorageDisk).all()
    disk_info = []
    for disk in disks:
        disk_info.append({
            "name": disk.name,
            "usage_percentage": round(disk.usage_percentage, 2)
        })

    if format == "csv":
        # 生成 CSV 格式
        lines = [
            "类型,指标,数值",
            f"项目,总数,{overview['projects']['total']}",
            f"项目,活跃,{overview['projects']['active']}",
            f"文档,总数,{overview['documents']['total']}",
            f"文档,待审批,{overview['documents']['pending_approval']}",
            f"成员,总数,{overview['members']['total']}",
            f"成员,待审批申请,{overview['members']['pending_requests']}",
            f"存储,总空间,{overview['storage']['total']}",
            f"存储,已用空间,{overview['storage']['used']}",
            f"存储,使用率,{overview['storage']['usage_percentage']:.2f}%"
        ]

        for disk in disk_info:
            lines.append(f"硬盘,{disk['name']},{disk['usage_percentage']:.2f}%")

        csv_content = "\n".join(lines)

        return Response(
            content=csv_content,
            media_type="text/csv",
            headers={
                "Content-Disposition": f"attachment; filename=statistics_{datetime.now().strftime('%Y%m%d')}.csv"
            }
        )
    else:
        # 返回 JSON 格式
        return success({
            "overview": overview,
            "storage": {"disks": disk_info},
            "exported_at": datetime.now().isoformat()
        })


# =====================================================
# 项目级统计 API
# =====================================================

@router.get("/projects/{project_id}")
async def get_project_statistics(
    project_id: int,
    current_user: dict = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """
    获取项目级别统计数据

    包含文件夹进度、文档统计等
    """
    user_id = current_user.get("user_id")

    # 检查项目访问权限
    require_project_access(user_id, project_id, db, current_user)

    # 获取项目
    project = db.query(Project).filter(Project.id == project_id).first()
    if not project:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="项目不存在"
        )

    # 获取项目文件夹
    folders = db.query(Folder).filter(Folder.project_id == project_id).all()

    # 文档统计
    total_docs = db.query(Document).filter(Document.project_id == project_id).count()
    pending_docs = db.query(Document).filter(
        Document.project_id == project_id,
        Document.status == "pending_approval"
    ).count()
    approved_docs = db.query(Document).filter(
        Document.project_id == project_id,
        Document.status == "approved"
    ).count()
    rejected_docs = db.query(Document).filter(
        Document.project_id == project_id,
        Document.status == "rejected"
    ).count()
    draft_docs = db.query(Document).filter(
        Document.project_id == project_id,
        Document.status == "draft"
    ).count()

    # 成员统计
    member_count = db.query(ProjectMember).filter(
        ProjectMember.project_id == project_id
    ).count()

    metrics_map = _folder_metric_map(db, folders)

    # 构建文件夹统计
    folder_stats = []
    total_target = 0
    total_approved = 0
    total_capacity = 0
    total_current = 0

    for folder in folders:
        current_total_count, current_approved_count = _folder_counts(metrics_map, folder.id)
        progress = round(current_approved_count / folder.target_count * 100, 2) if folder.target_count > 0 else 0
        capacity_usage = round(current_total_count / folder.cap_count * 100, 2) if folder.cap_count > 0 else 0

        folder_stats.append({
            "id": folder.id,
            "name": folder.name,
            "target_count": folder.target_count,
            "cap_count": folder.cap_count,
            "current_total_count": current_total_count,
            "current_approved_count": current_approved_count,
            "progress_percentage": progress,
            "capacity_percentage": capacity_usage,
            "status": folder.status
        })

        total_target += folder.target_count
        total_approved += current_approved_count
        total_capacity += folder.cap_count
        total_current += current_total_count

    return success({
        "project": {
            "id": project.id,
            "name": project.name,
            "status": project.status
        },
        "documents": {
            "total": total_docs,
            "pending": pending_docs,
            "approved": approved_docs,
            "rejected": rejected_docs,
            "draft": draft_docs
        },
        "members": {
            "count": member_count
        },
        "folders": {
            "count": len(folders),
            "items": folder_stats
        },
        "progress": {
            "target_count": total_target,
            "approved_count": total_approved,
            "progress_percentage": round(total_approved / total_target * 100, 2) if total_target > 0 else 0
        },
        "capacity": {
            "total": total_capacity,
            "used": total_current,
            "usage_percentage": round(total_current / total_capacity * 100, 2) if total_capacity > 0 else 0
        }
    })


# =====================================================
# 文件夹级统计 API
# =====================================================

@router.get("/folders/{folder_id}")
async def get_folder_statistics(
    folder_id: int,
    current_user: dict = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """
    获取文件夹级别统计数据

    包含目标进度、容量使用等
    """
    user_id = current_user.get("user_id")

    # 获取文件夹
    folder = db.query(Folder).filter(Folder.id == folder_id).first()
    if not folder:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="文件夹不存在"
        )

    # 检查项目访问权限
    require_project_access(user_id, folder.project_id, db, current_user)

    # 获取子文件夹
    child_folders = db.query(Folder).filter(Folder.parent_id == folder_id).all()

    # 文档统计
    total_docs = db.query(Document).filter(Document.folder_id == folder_id).count()
    pending_docs = db.query(Document).filter(
        Document.folder_id == folder_id,
        Document.status == "pending_approval"
    ).count()
    approved_docs = db.query(Document).filter(
        Document.folder_id == folder_id,
        Document.status == "approved"
    ).count()
    rejected_docs = db.query(Document).filter(
        Document.folder_id == folder_id,
        Document.status == "rejected"
    ).count()

    metrics_map = get_folder_live_metrics(db, [folder.id])
    current_total_count, current_approved_count = _folder_counts(metrics_map, folder.id)
    progress = round(current_approved_count / folder.target_count * 100, 2) if folder.target_count > 0 else 0
    capacity_usage = round(current_total_count / folder.cap_count * 100, 2) if folder.cap_count > 0 else 0

    return success({
        "folder": {
            "id": folder.id,
            "name": folder.name,
            "path_key": folder.path_key,
            "status": folder.status,
            "parent_id": folder.parent_id
        },
        "targets": {
            "target_count": folder.target_count,
            "cap_count": folder.cap_count,
            "current_total_count": current_total_count,
            "current_approved_count": current_approved_count,
            "progress_percentage": progress,
            "capacity_percentage": capacity_usage,
            "available_slots": folder.cap_count - current_total_count,
            "is_at_capacity": current_total_count >= folder.cap_count
        },
        "documents": {
            "total": total_docs,
            "pending": pending_docs,
            "approved": approved_docs,
            "rejected": rejected_docs
        },
        "children": {
            "count": len(child_folders),
            "folders": [{"id": f.id, "name": f.name, "status": f.status} for f in child_folders]
        }
    })


# =====================================================
# 全局进度概览 API
# =====================================================

@router.get("/global-progress")
async def get_global_progress(
    current_user: dict = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """
    获取全局进度概览

    显示所有项目的进度汇总（总目标/已审批）
    """
    user_id = current_user.get("user_id")

    # 只有超级管理员或项目管理员可以查看
    if not is_super_admin_or_higher(current_user):
        # 检查是否是任意项目的管理员
        admin_projects = db.query(ProjectMember).filter(
            ProjectMember.user_id == user_id,
            ProjectMember.role == "admin"
        ).count()
        if admin_projects == 0:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="需要管理员权限"
            )

    # 获取所有活跃项目的文件夹统计
    folders = db.query(Folder).join(Project).filter(
        Project.status == "active"
    ).all()

    metrics_map = _folder_metric_map(db, folders)

    # 汇总统计
    total_target = sum(f.target_count for f in folders)
    total_approved = sum(_folder_counts(metrics_map, f.id)[1] for f in folders)
    total_current = sum(_folder_counts(metrics_map, f.id)[0] for f in folders)
    total_capacity = sum(f.cap_count for f in folders)

    # 项目级别分组
    project_stats = {}
    for folder in folders:
        current_total_count, current_approved_count = _folder_counts(metrics_map, folder.id)
        if folder.project_id not in project_stats:
            project_stats[folder.project_id] = {
                "project_id": folder.project_id,
                "project_name": folder.project.name,
                "target_count": 0,
                "approved_count": 0,
                "current_count": 0,
                "progress_percentage": 0
            }
        project_stats[folder.project_id]["target_count"] += folder.target_count
        project_stats[folder.project_id]["approved_count"] += current_approved_count
        project_stats[folder.project_id]["current_count"] += current_total_count

    for project_stat in project_stats.values():
        target_count = project_stat["target_count"]
        project_stat["progress_percentage"] = round(
            project_stat["approved_count"] / target_count * 100, 2
        ) if target_count > 0 else 0

    return success({
        "summary": {
            "project_count": len(project_stats),
            "total_target": total_target,
            "total_approved": total_approved,
            "total_current": total_current,
            "total_capacity": total_capacity,
            "progress_percentage": round(total_approved / total_target * 100, 2) if total_target > 0 else 0,
            "capacity_percentage": round(total_current / total_capacity * 100, 2) if total_capacity > 0 else 0
        },
        "projects": list(project_stats.values())
    })


def _build_folder_tree(
    folders: list,
    metrics_map: dict[int, dict[str, int]],
    parent_id: int = None
) -> list:
    """
    递归构建文件夹树结构

    Args:
        folders: 文件夹列表
        parent_id: 父文件夹ID，None表示根目录

    Returns:
        树形结构的文件夹列表
    """
    tree = []
    for folder in folders:
        if folder.parent_id == parent_id:
            current_total_count, current_approved_count = _folder_counts(metrics_map, folder.id)
            node = {
                "id": folder.id,
                "name": folder.name,
                "parent_id": folder.parent_id,
                "target_count": folder.target_count,
                "cap_count": folder.cap_count,
                "current_total_count": current_total_count,
                "current_approved_count": current_approved_count,
                "progress_percentage": round(
                    current_approved_count / folder.target_count * 100, 2
                ) if folder.target_count > 0 else 0,
                "capacity_percentage": round(
                    current_total_count / folder.cap_count * 100, 2
                ) if folder.cap_count > 0 else 0,
                "status": folder.status
            }
            # 递归获取子文件夹
            children = _build_folder_tree(folders, metrics_map, folder.id)
            if children:
                node["children"] = children
            tree.append(node)
    return tree


@router.get("/folder-hierarchy")
async def get_folder_hierarchy_statistics(
    current_user: dict = Depends(require_super_admin),
    db: Session = Depends(get_db)
):
    """
    获取文件夹层级统计（仅超级管理员）

    返回所有项目的文件夹树结构，包含进度和容量统计
    支持缓存（5分钟TTL）
    """
    cache_key = "statistics_folder_hierarchy"
    cached = get_statistics_cache(cache_key)
    if cached:
        return success(cached)

    # 获取所有活跃项目
    projects = db.query(Project).filter(Project.status == "active").all()

    result = {"projects": []}

    for project in projects:
        # 获取该项目的所有文件夹
        folders = db.query(Folder).filter(
            Folder.project_id == project.id,
            Folder.status == "active"
        ).order_by(Folder.sort_order, Folder.name).all()

        if not folders:
            continue

        metrics_map = _folder_metric_map(db, folders)

        # 构建文件夹树（从根目录开始）
        folder_tree = _build_folder_tree(folders, metrics_map, None)

        # 计算项目汇总统计
        total_target = sum(f.target_count for f in folders)
        total_approved = sum(_folder_counts(metrics_map, f.id)[1] for f in folders)
        total_current = sum(_folder_counts(metrics_map, f.id)[0] for f in folders)
        total_capacity = sum(f.cap_count for f in folders)

        project_data = {
            "project_id": project.id,
            "project_name": project.name,
            "folders": folder_tree,
            "summary": {
                "total_target": total_target,
                "total_approved": total_approved,
                "total_current": total_current,
                "total_capacity": total_capacity,
                "progress_percentage": round(
                    total_approved / total_target * 100, 2
                ) if total_target > 0 else 0,
                "capacity_percentage": round(
                    total_current / total_capacity * 100, 2
                ) if total_capacity > 0 else 0
            }
        }
        result["projects"].append(project_data)

    set_statistics_cache(cache_key, result)
    return success(result)

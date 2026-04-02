"""
项目管理 API
"""
from fastapi import APIRouter, Depends, HTTPException, status, Query
from sqlalchemy.orm import Session
from sqlalchemy import or_
from typing import Optional
from pydantic import BaseModel

from app.database import get_db
from app.core.deps import (
    get_current_user,
    is_super_admin_or_higher,
    require_project_access,
    require_super_admin,
    require_root_admin
)
from app.models import Document, DocumentTemplate, MemberRequest, Project, ProjectMember, StorageDisk
from app.schemas.project import (
    ProjectCreate,
    ProjectUpdate,
    ProjectResponse,
    ProjectListResponse,
    ProjectDetailResponse,
    ProjectStatusUpdate
)
from app.core.response import success, error, paginated, ErrorCode
from app.services import calculate_project_storage, invalidate_statistics_cache
from app.services.audit import write_operation_log

router = APIRouter()


@router.post("", status_code=status.HTTP_201_CREATED)
async def create_project(
    project_data: ProjectCreate,
    current_user: dict = Depends(require_super_admin),
    db: Session = Depends(get_db)
):
    """
    创建项目（仅超级管理员）
    """
    # 检查硬盘是否存在且启用
    disk = db.query(StorageDisk).filter(
        StorageDisk.id == project_data.storage_disk_id,
        StorageDisk.is_active == True
    ).first()
    if not disk:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=ErrorCode.VALIDATION_ERROR.value
        )

    # 创建项目
    project = Project(
        name=project_data.name,
        description=project_data.description,
        storage_disk_id=project_data.storage_disk_id,
        created_by=current_user["user_id"]
    )
    db.add(project)
    db.commit()
    db.refresh(project)
    invalidate_statistics_cache()

    write_operation_log(
        db,
        operation="project_create",
        current_user=current_user,
        project_id=project.id,
        resource_type="project",
        resource_id=project.id,
        resource_name=project.name,
        details={
            "storage_disk_id": project.storage_disk_id,
            "status": project.status,
        },
        status_code=status.HTTP_201_CREATED,
    )

    # 返回时添加额外信息
    return success(_enrich_project_response(project, db))


@router.get("")
async def list_projects(
    status_filter: Optional[str] = Query(None, alias="status", description="状态过滤"),
    keyword: Optional[str] = Query(None, description="关键词（项目名称/描述）"),
    role: Optional[str] = Query(None, description="角色过滤：admin-用户是管理员的项目"),
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    current_user: dict = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """
    获取项目列表

    - 已登录用户：可以看到所有已创建项目
    - 同时返回当前用户在每个项目中的状态（是否已加入/是否待审批）
    - role=admin: 只返回当前用户作为管理员的项目
    """
    user_id = current_user["user_id"]

    # 如果需要按角色过滤
    if role == "admin":
        # 获取用户作为管理员的项目ID列表
        admin_project_ids = db.query(ProjectMember.project_id).filter(
            ProjectMember.user_id == user_id,
            ProjectMember.role == "admin"
        ).all()
        admin_project_ids = [p[0] for p in admin_project_ids]

        # 超级管理员可以看到所有项目
        if is_super_admin_or_higher(current_user):
            query = db.query(Project)
        else:
            # 非超级管理员只能看到自己管理的项目
            query = db.query(Project).filter(Project.id.in_(admin_project_ids))
    else:
        query = db.query(Project)

    # 状态过滤
    if status_filter:
        query = query.filter(Project.status == status_filter)

    # 关键词过滤
    if keyword:
        query = query.filter(
            or_(
                Project.name.contains(keyword),
                Project.description.contains(keyword)
            )
        )

    # 统计总数
    total = query.count()

    # 分页
    projects = query.order_by(Project.created_at.desc()).offset(
        (page - 1) * page_size
    ).limit(page_size).all()

    # 丰富响应数据
    items = [_enrich_project_response(p, db, current_user["user_id"]) for p in projects]

    return paginated(items, total, page, page_size)


@router.get("/{project_id}")
async def get_project(
    project_id: int,
    current_user: dict = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """
    获取项目详情
    """
    project = db.query(Project).filter(Project.id == project_id).first()
    if not project:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=ErrorCode.NOT_FOUND.value
        )

    # 权限检查：超级管理员或项目成员可访问
    require_project_access(current_user["user_id"], project_id, db, current_user)

    return success(_enrich_project_detail_response(project, db))


@router.put("/{project_id}")
async def update_project(
    project_id: int,
    project_data: ProjectUpdate,
    current_user: dict = Depends(require_super_admin),
    db: Session = Depends(get_db)
):
    """
    更新项目信息（仅超级管理员）
    """
    project = db.query(Project).filter(Project.id == project_id).first()
    if not project:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=ErrorCode.NOT_FOUND.value
        )

    # 更新字段
    if project_data.name is not None:
        project.name = project_data.name
    if project_data.description is not None:
        project.description = project_data.description
    if project_data.status is not None:
        project.status = project_data.status

    db.commit()
    db.refresh(project)
    invalidate_statistics_cache()

    write_operation_log(
        db,
        operation="project_update",
        current_user=current_user,
        project_id=project.id,
        resource_type="project",
        resource_id=project.id,
        resource_name=project.name,
        details=project_data.model_dump(exclude_none=True),
        status_code=status.HTTP_200_OK,
    )

    return success(_enrich_project_response(project, db))


@router.delete("/{project_id}")
async def delete_project(
    project_id: int,
    current_user: dict = Depends(require_root_admin),
    db: Session = Depends(get_db)
):
    """
    删除项目（仅 root 管理员）

    注意：只能删除没有文档的项目
    """
    project = db.query(Project).filter(Project.id == project_id).first()
    if not project:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=ErrorCode.NOT_FOUND.value
        )

    # 检查是否有文档
    doc_count = db.query(Document).filter(Document.project_id == project_id).count()
    if doc_count > 0:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="项目下存在文档，不能删除"
        )

    project_name = project.name
    db.delete(project)
    db.commit()
    invalidate_statistics_cache()

    write_operation_log(
        db,
        operation="project_delete",
        current_user=current_user,
        project_id=project_id,
        resource_type="project",
        resource_id=project_id,
        resource_name=project_name,
        details={"document_count": doc_count},
        status_code=status.HTTP_200_OK,
    )

    return success({
        "message": "项目已删除",
        "project_id": project_id
    })


@router.patch("/{project_id}/status")
async def update_project_status(
    project_id: int,
    status_data: ProjectStatusUpdate,
    current_user: dict = Depends(require_super_admin),
    db: Session = Depends(get_db)
):
    """
    更新项目状态（仅超级管理员）
    """
    project = db.query(Project).filter(Project.id == project_id).first()
    if not project:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=ErrorCode.NOT_FOUND.value
        )

    project.status = status_data.status
    db.commit()
    db.refresh(project)
    invalidate_statistics_cache()

    write_operation_log(
        db,
        operation="project_status_update",
        current_user=current_user,
        project_id=project.id,
        resource_type="project",
        resource_id=project.id,
        resource_name=project.name,
        details={"status": project.status},
        status_code=status.HTTP_200_OK,
    )

    return success({
        "message": "项目状态已更新",
        "project_id": project_id,
        "status": project.status
    })


class MigrateProjectRequestSchema(BaseModel):
    """项目迁移请求 Schema"""
    target_disk_id: int


@router.post("/{project_id}/migrate")
async def migrate_project(
    project_id: int,
    migrate_data: MigrateProjectRequestSchema,
    current_user: dict = Depends(require_super_admin),
    db: Session = Depends(get_db)
):
    """
    迁移项目到其他硬盘（仅超级管理员）

    注意：此操作仅更新数据库中的硬盘关联，不迁移实际文件。
    文件迁移需要手动操作或通过其他脚本完成。
    """

    # 检查项目是否存在
    project = db.query(Project).filter(Project.id == project_id).first()
    if not project:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=ErrorCode.NOT_FOUND.value
        )

    # 检查目标硬盘是否存在
    target_disk = db.query(StorageDisk).filter(
        StorageDisk.id == migrate_data.target_disk_id,
        StorageDisk.is_active == True
    ).first()
    if not target_disk:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=ErrorCode.VALIDATION_ERROR.value
        )

    # 检查是否已在目标硬盘
    if project.storage_disk_id == migrate_data.target_disk_id:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=ErrorCode.VALIDATION_ERROR.value
        )

    # 计算项目存储使用量
    project_storage = calculate_project_storage(db, project_id)

    # 检查目标硬盘是否有足够空间
    if target_disk.free_space < project_storage:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="目标硬盘空间不足"
        )

    # 获取原硬盘
    old_disk = db.query(StorageDisk).filter(
        StorageDisk.id == project.storage_disk_id
    ).first()

    # 更新项目硬盘关联
    old_disk_id = project.storage_disk_id
    project.storage_disk_id = migrate_data.target_disk_id

    # 更新硬盘使用量
    if old_disk:
        old_disk.used_space = max(0, old_disk.used_space - project_storage)
    target_disk.used_space += project_storage

    db.commit()
    invalidate_statistics_cache()

    write_operation_log(
        db,
        operation="project_migrate",
        current_user=current_user,
        project_id=project.id,
        resource_type="project",
        resource_id=project.id,
        resource_name=project.name,
        details={
            "old_disk_id": old_disk_id,
            "new_disk_id": migrate_data.target_disk_id,
            "storage_size": project_storage,
        },
        status_code=status.HTTP_200_OK,
    )

    return success({
        "message": "项目迁移成功（仅数据库关联已更新，请手动迁移文件）",
        "project_id": project_id,
        "old_disk_id": old_disk_id,
        "new_disk_id": migrate_data.target_disk_id,
        "storage_size": project_storage,
        "note": "文件仍存储在原硬盘路径，请手动迁移文件后更新数据库中的文件路径"
    })


# =====================================================
# 辅助函数
# =====================================================

def _enrich_project_response(project: Project, db: Session, current_user_id: int = None) -> dict:
    """丰富项目响应数据"""
    # 获取硬盘名称
    disk = db.query(StorageDisk).filter(StorageDisk.id == project.storage_disk_id).first()

    # 获取成员数量
    member_count = db.query(ProjectMember).filter(
        ProjectMember.project_id == project.id
    ).count()

    # 获取文档数量
    document_count = db.query(Document).filter(
        Document.project_id == project.id
    ).count()

    # 检查当前用户是否是项目成员
    is_member = False
    has_pending_request = False
    if current_user_id:
        is_member = db.query(ProjectMember).filter(
            ProjectMember.project_id == project.id,
            ProjectMember.user_id == current_user_id
        ).first() is not None
        has_pending_request = db.query(MemberRequest).filter(
            MemberRequest.project_id == project.id,
            MemberRequest.user_id == current_user_id,
            MemberRequest.status == "pending"
        ).first() is not None

    return ProjectResponse(
        id=project.id,
        name=project.name,
        description=project.description,
        storage_disk_id=project.storage_disk_id,
        disk_name=disk.name if disk else None,
        status=project.status,
        created_by=project.created_by,
        member_count=member_count,
        document_count=document_count,
        is_member=is_member,
        has_pending_request=has_pending_request,
        created_at=project.created_at,
        updated_at=project.updated_at
    )


def _enrich_project_detail_response(project: Project, db: Session) -> ProjectDetailResponse:
    """丰富项目详情响应数据"""
    # 获取硬盘信息
    disk = db.query(StorageDisk).filter(StorageDisk.id == project.storage_disk_id).first()

    # 获取成员数量
    member_count = db.query(ProjectMember).filter(
        ProjectMember.project_id == project.id
    ).count()

    # 获取文档数量
    document_count = db.query(Document).filter(
        Document.project_id == project.id
    ).count()

    template_count = db.query(DocumentTemplate).filter(
        DocumentTemplate.project_id == project.id
    ).count()

    # 计算存储使用量
    documents = db.query(Document).filter(Document.project_id == project.id).all()
    storage_used = sum(doc.file_size for doc in documents if doc.file_size)

    return ProjectDetailResponse(
        id=project.id,
        name=project.name,
        description=project.description,
        storage_disk_id=project.storage_disk_id,
        disk_name=disk.name if disk else None,
        disk_mount_path=disk.mount_path if disk else None,
        status=project.status,
        created_by=project.created_by,
        created_at=project.created_at,
        updated_at=project.updated_at,
        member_count=member_count,
        document_count=document_count,
        template_count=template_count,
        storage_used=storage_used
    )

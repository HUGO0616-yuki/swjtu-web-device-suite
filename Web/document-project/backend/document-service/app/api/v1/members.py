"""
成员管理 API
支持角色申请（普通成员/项目管理员）和分层审批
"""
import asyncio
from fastapi import APIRouter, Body, Depends, HTTPException, status, Query
from sqlalchemy.orm import Session
from datetime import datetime, timezone
from typing import Optional
from pydantic import BaseModel

from app.database import get_db
from app.core.deps import (
    get_current_user,
    get_current_user_id,
    require_super_admin,
    require_project_admin,
    is_super_admin,
    is_super_admin_or_higher,
    is_project_admin_or_higher,
    is_project_admin,
    is_project_member,
    auth_client,
)
from app.models import Project, ProjectMember, MemberRequest
from app.schemas.project import (
    ProjectMemberCreate,
    ProjectMemberResponse,
    ProjectMemberListResponse,
    MemberRequestCreate,
    MemberRequestResponse,
    MemberRequestListResponse,
    BatchApproveRequest,
    MoveMemberRequest,
    RequestedRole,
)
from app.core.response import success, paginated, ErrorCode
from app.services import invalidate_statistics_cache
from app.services.audit import write_operation_log

router = APIRouter()


class RejectMemberRequestPayload(BaseModel):
    reason: Optional[str] = None


def _get_project_admin_membership(user_id: int, project_id: int, db: Session) -> Optional[ProjectMember]:
    return db.query(ProjectMember).filter(
        ProjectMember.user_id == user_id,
        ProjectMember.project_id == project_id,
        ProjectMember.role == "admin"
    ).first()


# =====================================================
# 首次用户检测 API
# =====================================================

@router.get("/users/me/first-time-status")
async def get_first_time_status(
    current_user: dict = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """
    获取当前用户的首次使用状态

    用于判断是否需要显示新手引导

    Returns:
        is_first_time: 是否是首次使用（没有任何项目成员记录）
        has_pending_request: 是否有待审批的申请
        joined_projects_count: 已加入的项目数量
        pending_requests_count: 待审批申请数量
    """
    user_id = current_user["user_id"]

    # 检查是否已有项目成员记录
    member_count = db.query(ProjectMember).filter(
        ProjectMember.user_id == user_id
    ).count()

    # 检查是否有待审批的申请
    pending_requests = db.query(MemberRequest).filter(
        MemberRequest.user_id == user_id,
        MemberRequest.status == "pending"
    ).count()

    is_first_time = member_count == 0 and pending_requests == 0

    return success({
        "is_first_time": is_first_time,
        "has_pending_request": pending_requests > 0,
        "joined_projects_count": member_count,
        "pending_requests_count": pending_requests,
        "should_show_guide": is_first_time  # 前端可据此判断是否显示引导
    })


# =====================================================
# 成员申请 API
# =====================================================

@router.post("/member-requests", status_code=status.HTTP_201_CREATED)
async def create_member_request(
    request_data: MemberRequestCreate,
    current_user: dict = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """
    提交加入项目申请

    支持申请普通成员或项目管理员角色
    - 申请项目管理员需要超级管理员审批
    - 申请普通成员可由项目管理员或超级管理员审批
    """
    user_id = current_user["user_id"]

    # 检查项目是否存在且活跃
    project = db.query(Project).filter(
        Project.id == request_data.project_id,
        Project.status == "active"
    ).first()
    if not project:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="项目不存在或已关闭"
        )

    # 检查是否已经是成员
    existing_member = db.query(ProjectMember).filter(
        ProjectMember.user_id == user_id,
        ProjectMember.project_id == request_data.project_id
    ).first()
    if existing_member:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="您已经是项目成员"
        )

    # 检查是否有待处理的申请
    existing_request = db.query(MemberRequest).filter(
        MemberRequest.user_id == user_id,
        MemberRequest.project_id == request_data.project_id,
        MemberRequest.status == "pending"
    ).first()
    if existing_request:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="已有待处理的申请，请等待审批"
        )

    # 获取申请角色
    requested_role_value = request_data.requested_role.value if hasattr(request_data.requested_role, 'value') else request_data.requested_role

    # 创建申请
    member_request = MemberRequest(
        user_id=user_id,
        project_id=request_data.project_id,
        requested_role=requested_role_value,
        reason=request_data.reason,
        status="pending"
    )
    db.add(member_request)
    db.commit()
    invalidate_statistics_cache()
    db.refresh(member_request)

    write_operation_log(
        db,
        operation="member_request_create",
        current_user=current_user,
        project_id=member_request.project_id,
        resource_type="member_request",
        resource_id=member_request.id,
        resource_name=f"project_{member_request.project_id}",
        details={
            "requested_role": requested_role_value,
            "reason": request_data.reason,
        },
        status_code=status.HTTP_201_CREATED,
    )

    member_user_info = await auth_client.get_user(member_request.user_id)
    return success(_enrich_member_request_response(member_request, db, member_user_info))


@router.get("/member-requests/pending")
async def list_pending_requests(
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    current_user: dict = Depends(require_super_admin),
    db: Session = Depends(get_db)
):
    """
    获取待审批的成员申请列表（仅超级管理员）
    """
    query = db.query(MemberRequest).filter(
        MemberRequest.status == "pending"
    )

    total = query.count()

    requests = query.order_by(MemberRequest.created_at.asc()).offset(
        (page - 1) * page_size
    ).limit(page_size).all()

    users_map = await _fetch_users_map([r.user_id for r in requests])
    items = [_enrich_member_request_response(r, db, users_map.get(r.user_id)) for r in requests]

    return paginated(items, total, page, page_size)


@router.get("/member-requests")
async def list_member_requests(
    project_id: Optional[int] = Query(None, description="项目ID"),
    status_filter: Optional[str] = Query(None, alias="status", description="状态过滤"),
    requested_role: Optional[str] = Query(None, description="申请角色过滤"),
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    current_user: dict = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """
    获取成员申请列表（支持按项目、状态、角色过滤）

    权限规则：
    - 超级管理员可查看所有申请
    - 项目管理员只能查看自己管理项目的普通成员申请
    """
    user_id = current_user["user_id"]
    query = db.query(MemberRequest)

    if not is_super_admin_or_higher(current_user):
        if project_id is None:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="项目管理员查询申请列表时必须指定项目"
            )

        project_member = _get_project_admin_membership(user_id, project_id, db)
        if not project_member:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="需要项目管理员或超级管理员权限"
            )

        query = query.filter(
            MemberRequest.project_id == project_id,
            MemberRequest.requested_role == "member"
        )
    elif project_id:
        query = query.filter(MemberRequest.project_id == project_id)

    # 按状态过滤
    if status_filter:
        query = query.filter(MemberRequest.status == status_filter)

    # 按申请角色过滤
    if requested_role and is_super_admin_or_higher(current_user):
        query = query.filter(MemberRequest.requested_role == requested_role)

    total = query.count()

    requests = query.order_by(MemberRequest.created_at.desc()).offset(
        (page - 1) * page_size
    ).limit(page_size).all()

    users_map = await _fetch_users_map([r.user_id for r in requests])
    items = [_enrich_member_request_response(r, db, users_map.get(r.user_id)) for r in requests]

    return paginated(items, total, page, page_size)


@router.get("/member-requests/my")
async def list_my_requests(
    status_filter: Optional[str] = Query(None, alias="status"),
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    current_user: dict = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """
    获取我的申请列表
    """
    query = db.query(MemberRequest).filter(
        MemberRequest.user_id == current_user["user_id"]
    )

    if status_filter:
        query = query.filter(MemberRequest.status == status_filter)

    total = query.count()

    requests = query.order_by(MemberRequest.created_at.desc()).offset(
        (page - 1) * page_size
    ).limit(page_size).all()

    users_map = await _fetch_users_map([r.user_id for r in requests])
    items = [_enrich_member_request_response(r, db, users_map.get(r.user_id)) for r in requests]

    return paginated(items, total, page, page_size)


@router.post("/member-requests/{request_id}/approve")
async def approve_member_request(
    request_id: int,
    current_user: dict = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """
    批准成员申请

    权限规则：
    - 申请 project_admin 角色：仅超级管理员及以上可审批
    - 申请 member 角色：项目管理员或超级管理员可审批
    """
    user_id = current_user.get("user_id")

    member_request = db.query(MemberRequest).filter(
        MemberRequest.id == request_id,
        MemberRequest.status == "pending"
    ).first()

    if not member_request:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="申请不存在或已处理"
        )

    # 基于申请角色的权限检查
    requested_role = getattr(member_request, 'requested_role', 'member')

    if requested_role == "project_admin":
        # 申请项目管理员角色：仅超级管理员及以上可审批
        if not is_super_admin_or_higher(current_user):
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="申请项目管理员角色需要超级管理员审批"
            )
    else:
        # 申请普通成员角色：项目管理员或超级管理员可审批
        # 检查用户是否是该项目管理员或超级管理员
        if is_super_admin_or_higher(current_user):
            pass  # 超级管理员可以审批
        else:
            # 检查是否是该项目的管理员
            project_member = _get_project_admin_membership(user_id, member_request.project_id, db)
            if not project_member:
                raise HTTPException(
                    status_code=status.HTTP_403_FORBIDDEN,
                    detail="需要项目管理员或超级管理员权限"
                )

    # 更新申请状态
    member_request.status = "approved"
    member_request.reviewed_at = datetime.now(timezone.utc)
    member_request.reviewed_by = user_id

    # 根据申请角色创建项目成员
    member_role = "admin" if requested_role == "project_admin" else "member"
    project_member = ProjectMember(
        project_id=member_request.project_id,
        user_id=member_request.user_id,
        role=member_role
    )
    db.add(project_member)

    db.commit()
    invalidate_statistics_cache()

    write_operation_log(
        db,
        operation="member_request_approve",
        current_user=current_user,
        project_id=member_request.project_id,
        resource_type="member_request",
        resource_id=member_request.id,
        resource_name=f"project_{member_request.project_id}",
        details={
            "requested_role": requested_role,
            "granted_role": member_role,
            "target_user_id": member_request.user_id,
        },
        status_code=status.HTTP_200_OK,
    )

    return success({
        "message": "申请已批准",
        "user_id": member_request.user_id,
        "project_id": member_request.project_id,
        "role": member_role
    })


@router.post("/member-requests/{request_id}/reject")
async def reject_member_request(
    request_id: int,
    payload: Optional[RejectMemberRequestPayload] = Body(default=None),
    reason: Optional[str] = Query(None),
    current_user: dict = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """
    拒绝成员申请

    权限规则：
    - 申请 project_admin 角色：仅超级管理员及以上可拒绝
    - 申请 member 角色：项目管理员或超级管理员可拒绝
    """
    user_id = current_user.get("user_id")

    member_request = db.query(MemberRequest).filter(
        MemberRequest.id == request_id,
        MemberRequest.status == "pending"
    ).first()

    if not member_request:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=ErrorCode.NOT_FOUND.value
        )

    # 基于申请角色的权限检查
    requested_role = getattr(member_request, 'requested_role', 'member')

    if requested_role == "project_admin":
        # 申请项目管理员角色：仅超级管理员及以上可拒绝
        if not is_super_admin_or_higher(current_user):
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="拒绝项目管理员申请需要超级管理员权限"
            )
    else:
        # 申请普通成员角色：项目管理员或超级管理员可拒绝
        if not is_super_admin_or_higher(current_user):
            # 检查是否是该项目的管理员
            project_member = _get_project_admin_membership(user_id, member_request.project_id, db)
            if not project_member:
                raise HTTPException(
                    status_code=status.HTTP_403_FORBIDDEN,
                    detail="需要项目管理员或超级管理员权限"
                )

    member_request.status = "rejected"
    member_request.reviewed_at = datetime.now(timezone.utc)
    member_request.reviewed_by = user_id
    reject_reason = payload.reason if payload and payload.reason is not None else reason
    if reject_reason:
        member_request.reason = reject_reason

    db.commit()
    invalidate_statistics_cache()

    write_operation_log(
        db,
        operation="member_request_reject",
        current_user=current_user,
        project_id=member_request.project_id,
        resource_type="member_request",
        resource_id=member_request.id,
        resource_name=f"project_{member_request.project_id}",
        details={
            "requested_role": requested_role,
            "target_user_id": member_request.user_id,
            "reason": reject_reason,
        },
        status_code=status.HTTP_200_OK,
    )

    return success({"message": "申请已拒绝", "request_id": request_id})


@router.post("/member-requests/batch-approve")
async def batch_approve_requests(
    batch_data: BatchApproveRequest,
    current_user: dict = Depends(require_super_admin),
    db: Session = Depends(get_db)
):
    """
    批量审批成员申请（仅超级管理员）
    """
    requests = db.query(MemberRequest).filter(
        MemberRequest.id.in_(batch_data.request_ids),
        MemberRequest.status == "pending"
    ).all()

    if not requests:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=ErrorCode.NOT_FOUND.value
        )

    approved_count = 0
    rejected_count = 0

    for req in requests:
        if batch_data.approve:
            req.status = "approved"
            granted_role = "admin" if getattr(req, "requested_role", "member") == "project_admin" else "member"
            # 创建项目成员
            project_member = ProjectMember(
                project_id=req.project_id,
                user_id=req.user_id,
                role=granted_role
            )
            db.add(project_member)
            approved_count += 1
        else:
            req.status = "rejected"
            rejected_count += 1

        req.reviewed_at = datetime.now(timezone.utc)
        req.reviewed_by = current_user["user_id"]

    db.commit()
    invalidate_statistics_cache()

    write_operation_log(
        db,
        operation="member_request_batch_review",
        current_user=current_user,
        resource_type="member_request_batch",
        resource_name="global_batch_review",
        details={
            "request_ids": batch_data.request_ids,
            "approve": batch_data.approve,
            "approved_count": approved_count,
            "rejected_count": rejected_count,
        },
        status_code=status.HTTP_200_OK,
    )

    return success({
        "message": "批量审批完成",
        "approved": approved_count,
        "rejected": rejected_count,
        "total": len(requests)
    })


@router.post("/member-requests/{project_id}/batch-approve")
async def batch_approve_project_requests(
    project_id: int,
    batch_data: BatchApproveRequest,
    current_user: dict = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """
    批量审批项目成员申请（项目管理员或超级管理员）

    只能审批 requested_role=member 的申请
    """
    user_id = current_user.get("user_id")

    # 检查权限
    if not is_super_admin_or_higher(current_user):
        # 检查是否是该项目的管理员
        project_member = _get_project_admin_membership(user_id, project_id, db)
        if not project_member:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="需要项目管理员或超级管理员权限"
            )

    # 获取申请
    requests = db.query(MemberRequest).filter(
        MemberRequest.id.in_(batch_data.request_ids),
        MemberRequest.project_id == project_id,
        MemberRequest.status == "pending",
        MemberRequest.requested_role == "member"  # 只能审批普通成员申请
    ).all()

    if not requests:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="没有符合条件的待审批申请"
        )

    approved_count = 0
    rejected_count = 0

    for req in requests:
        if batch_data.approve:
            req.status = "approved"
            # 创建项目成员
            project_member = ProjectMember(
                project_id=req.project_id,
                user_id=req.user_id,
                role="member"
            )
            db.add(project_member)
            approved_count += 1
        else:
            req.status = "rejected"
            rejected_count += 1
            if batch_data.reason:
                req.reason = batch_data.reason

        req.reviewed_at = datetime.now(timezone.utc)
        req.reviewed_by = user_id

    db.commit()
    invalidate_statistics_cache()

    write_operation_log(
        db,
        operation="member_request_batch_review",
        current_user=current_user,
        project_id=project_id,
        resource_type="member_request_batch",
        resource_name=f"project_{project_id}",
        details={
            "request_ids": batch_data.request_ids,
            "approve": batch_data.approve,
            "approved_count": approved_count,
            "rejected_count": rejected_count,
            "reason": batch_data.reason,
        },
        status_code=status.HTTP_200_OK,
    )

    return success({
        "message": "批量审批完成",
        "approved": approved_count,
        "rejected": rejected_count,
        "total": len(requests)
    })


# =====================================================
# 项目成员 API
# =====================================================

@router.get("/projects/{project_id}/members")
async def list_project_members(
    project_id: int,
    current_user: dict = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """
    获取项目成员列表
    """
    # 检查项目是否存在
    project = db.query(Project).filter(Project.id == project_id).first()
    if not project:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=ErrorCode.NOT_FOUND.value
        )

    # 权限检查
    if not is_super_admin(current_user) and not is_project_member(current_user["user_id"], project_id, db):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=ErrorCode.FORBIDDEN.value
        )

    members = db.query(ProjectMember).filter(
        ProjectMember.project_id == project_id
    ).order_by(ProjectMember.joined_at.desc()).all()

    users_map = await _fetch_users_map([m.user_id for m in members])
    items = [_enrich_member_response(m, db, users_map.get(m.user_id)) for m in members]

    return paginated(items, len(items), 1, len(items))


@router.post("/projects/{project_id}/members")
async def add_project_member(
    project_id: int,
    member_data: ProjectMemberCreate,
    current_user: dict = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """
    直接添加项目成员

    权限规则：
    - 超级管理员及以上：可向任意项目添加成员
    - 项目管理员：仅可向自己管理的项目添加成员
    """
    # 检查项目是否存在
    project = db.query(Project).filter(Project.id == project_id).first()
    if not project:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=ErrorCode.NOT_FOUND.value
        )

    # 权限检查：超级管理员或本项目管理员
    operator_id = current_user["user_id"]
    if not is_super_admin_or_higher(current_user) and not is_project_admin(operator_id, project_id, db):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="需要项目管理员或超级管理员权限"
        )

    # 检查是否已经是成员
    existing = db.query(ProjectMember).filter(
        ProjectMember.user_id == member_data.user_id,
        ProjectMember.project_id == project_id
    ).first()
    if existing:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=ErrorCode.DUPLICATE_ERROR.value
        )

    # 添加成员
    member = ProjectMember(
        project_id=project_id,
        user_id=member_data.user_id,
        role=member_data.role
    )
    db.add(member)
    db.commit()
    invalidate_statistics_cache()

    write_operation_log(
        db,
        operation="project_member_add",
        current_user=current_user,
        project_id=project_id,
        resource_type="project_member",
        resource_id=member.user_id,
        resource_name=f"project_{project_id}",
        details={"role": member_data.role},
        status_code=status.HTTP_200_OK,
    )

    return success({"message": "成员添加成功", "user_id": member_data.user_id})


@router.delete("/projects/{project_id}/members/{user_id}")
async def remove_project_member(
    project_id: int,
    user_id: int,
    current_user: dict = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """
    移除项目成员

    权限规则：
    - 超级管理员可以移除任何成员
    - 项目管理员只能移除自己管理的项目中的普通成员（不能移除其他管理员）
    """
    operator_id = current_user.get("user_id")

    # 查找要移除的成员
    member = db.query(ProjectMember).filter(
        ProjectMember.project_id == project_id,
        ProjectMember.user_id == user_id
    ).first()

    if not member:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=ErrorCode.NOT_FOUND.value
        )

    # 权限检查
    if not is_super_admin_or_higher(current_user):
        # 检查是否是该项目的管理员
        operator_member = db.query(ProjectMember).filter(
            ProjectMember.user_id == operator_id,
            ProjectMember.project_id == project_id,
            ProjectMember.role == "admin"
        ).first()

        if not operator_member:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="需要项目管理员或超级管理员权限"
            )

        # 项目管理员不能移除其他管理员
        if member.role == "admin":
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="不能移除项目管理员，如需移除请联系超级管理员"
            )

    removed_role = member.role
    db.delete(member)
    db.commit()
    invalidate_statistics_cache()

    write_operation_log(
        db,
        operation="project_member_remove",
        current_user=current_user,
        project_id=project_id,
        resource_type="project_member",
        resource_id=user_id,
        resource_name=f"project_{project_id}",
        details={"role": removed_role},
        status_code=status.HTTP_200_OK,
    )

    return success({"message": "成员已移除", "user_id": user_id})


@router.post("/projects/{project_id}/members/move")
async def move_project_member(
    project_id: int,
    move_data: MoveMemberRequest,
    current_user: dict = Depends(require_super_admin),
    db: Session = Depends(get_db)
):
    """
    移动成员到其他项目（仅超级管理员）
    """
    if move_data.target_project_id == project_id:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=ErrorCode.VALIDATION_ERROR.value
        )

    # 检查源项目成员
    source_member = db.query(ProjectMember).filter(
        ProjectMember.project_id == project_id,
        ProjectMember.user_id == move_data.user_id
    ).first()

    if not source_member:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=ErrorCode.NOT_FOUND.value
        )

    # 检查目标项目
    target_project = db.query(Project).filter(
        Project.id == move_data.target_project_id
    ).first()
    if not target_project:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=ErrorCode.NOT_FOUND.value
        )

    # 目标项目中不能重复添加
    existing_target_member = db.query(ProjectMember).filter(
        ProjectMember.project_id == move_data.target_project_id,
        ProjectMember.user_id == move_data.user_id
    ).first()
    if existing_target_member:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=ErrorCode.DUPLICATE_ERROR.value
        )

    target_role = move_data.role.value if hasattr(move_data.role, "value") else str(move_data.role)
    final_role = target_role or source_member.role

    db.delete(source_member)
    db.add(ProjectMember(
        project_id=move_data.target_project_id,
        user_id=move_data.user_id,
        role=final_role
    ))
    db.commit()
    invalidate_statistics_cache()

    write_operation_log(
        db,
        operation="project_member_move",
        current_user=current_user,
        project_id=project_id,
        resource_type="project_member",
        resource_id=move_data.user_id,
        resource_name=f"project_{move_data.target_project_id}",
        details={
            "from_project_id": project_id,
            "to_project_id": move_data.target_project_id,
            "role": final_role,
        },
        status_code=status.HTTP_200_OK,
    )

    return success({
        "message": "成员移动成功",
        "user_id": move_data.user_id,
        "from_project_id": project_id,
        "to_project_id": move_data.target_project_id
    })


@router.patch("/projects/{project_id}/members/{user_id}/role")
async def update_member_role(
    project_id: int,
    user_id: int,
    role: str = Query(..., description="新角色：member 或 admin"),
    current_user: dict = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """
    更新成员角色

    权限规则：
    - 超级管理员及以上：可更新任意成员角色
    - 项目管理员：仅可更新自己管理项目下普通成员的角色；不能影响其他项目管理员
    """
    if role not in ["member", "admin"]:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=ErrorCode.VALIDATION_ERROR.value
        )

    member = db.query(ProjectMember).filter(
        ProjectMember.project_id == project_id,
        ProjectMember.user_id == user_id
    ).first()

    if not member:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=ErrorCode.NOT_FOUND.value
        )

    # 权限检查：超级管理员或本项目管理员；项目管理员不能改其他管理员的角色
    operator_id = current_user["user_id"]
    if not is_super_admin_or_higher(current_user):
        if not is_project_admin(operator_id, project_id, db):
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="需要项目管理员或超级管理员权限"
            )
        if member.role == "admin":
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="不能修改其他项目管理员的角色，如需调整请联系超级管理员"
            )

    member.role = role
    db.commit()
    invalidate_statistics_cache()

    write_operation_log(
        db,
        operation="project_member_role_update",
        current_user=current_user,
        project_id=project_id,
        resource_type="project_member",
        resource_id=user_id,
        resource_name=f"project_{project_id}",
        details={"role": role},
        status_code=status.HTTP_200_OK,
    )

    return success({"message": "角色已更新", "user_id": user_id, "role": role})


# =====================================================
# 辅助函数
# =====================================================

async def _fetch_users_map(user_ids):
    """并发获取用户信息，返回 {user_id: user_info}，避免 N+1 串行请求"""
    unique_ids = list({uid for uid in user_ids if uid})
    if not unique_ids:
        return {}
    results = await asyncio.gather(
        *(auth_client.get_user(uid) for uid in unique_ids),
        return_exceptions=True,
    )
    return {
        uid: info for uid, info in zip(unique_ids, results)
        if isinstance(info, dict)
    }


def _enrich_member_request_response(req: MemberRequest, db: Session, user_info=None) -> MemberRequestResponse:
    """丰富成员申请响应数据"""
    project = db.query(Project).filter(Project.id == req.project_id).first()

    # 获取申请角色
    requested_role = getattr(req, 'requested_role', 'member')

    info = user_info or {}
    return MemberRequestResponse(
        id=req.id,
        user_id=req.user_id,
        project_id=req.project_id,
        project_name=project.name if project else None,
        requested_role=requested_role,
        status=req.status,
        reason=req.reason,
        created_at=req.created_at,
        reviewed_at=req.reviewed_at,
        reviewed_by=req.reviewed_by,
        username=info.get("username"),
        nickname=info.get("nickname"),
    )


def _enrich_member_response(member: ProjectMember, db: Session, user_info=None) -> ProjectMemberResponse:
    """丰富成员响应数据"""
    info = user_info or {}
    return ProjectMemberResponse(
        id=member.id,
        project_id=member.project_id,
        user_id=member.user_id,
        role=member.role,
        joined_at=member.joined_at,
        username=info.get("username"),
        nickname=info.get("nickname"),
    )

"""
文件夹管理 API
"""
from typing import List, Optional
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.database import get_db
from app.core.deps import (
    get_current_user,
    get_current_user_id,
    require_project_admin,
    require_project_admin_or_super,
    require_super_admin,
    require_root_admin,
    is_project_admin_or_higher,
    is_super_admin_or_higher,
    is_root_admin,
    is_project_member,
    require_project_access,
)
from app.models import Document, Folder, Project, ProjectMember
from app.services import get_folder_live_metrics, invalidate_statistics_cache
from app.services.audit import write_operation_log
from app.schemas.folder import (
    FolderCreate,
    FolderUpdate,
    FolderReorderRequest,
    FolderResponse,
    FolderListResponse,
    FolderTreeResponse,
    FolderStatsResponse,
    FolderBreadcrumbResponse,
)

router = APIRouter()


def _slugify_folder_name(name: str) -> str:
    return "_".join(name.strip().lower().split())


def _build_folder_path_key(name: str, parent: Optional[Folder] = None) -> str:
    segment = _slugify_folder_name(name)
    if parent and parent.path_key:
        return f"{parent.path_key}/{segment}"
    return segment


def _get_folder_parent(db: Session, project_id: int, parent_id: Optional[int]) -> Optional[Folder]:
    if parent_id is None:
        return None

    parent = db.query(Folder).filter(Folder.id == parent_id).first()
    if not parent:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="父文件夹不存在"
        )
    if parent.project_id != project_id:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="父文件夹不属于当前项目"
        )
    if parent.status != "active":
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="不能移动到已归档文件夹下"
        )
    return parent


def _ensure_folder_not_moved_to_descendant(db: Session, folder: Folder, parent: Optional[Folder]) -> None:
    current = parent
    while current:
        if current.id == folder.id:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="不能将文件夹移动到自己的子文件夹下"
            )
        current = db.query(Folder).filter(Folder.id == current.parent_id).first() if current.parent_id else None


def _ensure_unique_folder_name(
    db: Session,
    project_id: int,
    parent_id: Optional[int],
    name: str,
    exclude_id: Optional[int] = None
) -> None:
    query = db.query(Folder).filter(
        Folder.project_id == project_id,
        Folder.name == name
    )
    if exclude_id is not None:
        query = query.filter(Folder.id != exclude_id)
    if parent_id is None:
        query = query.filter(Folder.parent_id.is_(None))
    else:
        query = query.filter(Folder.parent_id == parent_id)

    existing = query.first()
    if existing:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="同一目录下已存在同名文件夹"
        )


def _refresh_descendant_path_keys(db: Session, folder: Folder) -> None:
    children = db.query(Folder).filter(Folder.parent_id == folder.id).all()
    for child in children:
        child.path_key = _build_folder_path_key(child.name, folder)
        _refresh_descendant_path_keys(db, child)


def _rebuild_project_folder_path_keys(folders: List[Folder]) -> None:
    folder_map = {folder.id: folder for folder in folders}
    children_map: dict[Optional[int], List[Folder]] = {}

    for folder in folders:
        children_map.setdefault(folder.parent_id, []).append(folder)

    def assign_path(folder: Folder, parent_path: Optional[str]) -> None:
        segment = _slugify_folder_name(folder.name)
        folder.path_key = f"{parent_path}/{segment}" if parent_path else segment

        for child in children_map.get(folder.id, []):
            assign_path(child, folder.path_key)

    for root_folder in children_map.get(None, []):
        assign_path(root_folder, None)

    # 兜底处理：理论上不会出现，如果有孤立节点则按根目录重建路径
    for folder in folders:
        if not folder.path_key:
            assign_path(folder, None)


def _build_folder_response(folder: Folder, metrics_map: dict[int, dict[str, int]]) -> FolderResponse:
    metrics = metrics_map.get(folder.id, {})
    original_total = folder.current_total_count
    original_approved = folder.current_approved_count

    folder.current_total_count = int(metrics.get("current_total_count", original_total or 0))
    folder.current_approved_count = int(metrics.get("current_approved_count", original_approved or 0))
    try:
        return FolderResponse.from_orm(folder)
    finally:
        folder.current_total_count = original_total
        folder.current_approved_count = original_approved


# =====================================================
# 文件夹 CRUD API
# =====================================================

@router.get("/projects/{project_id}/folders", response_model=FolderListResponse)
async def list_project_folders(
    project_id: int,
    parent_id: Optional[int] = None,
    include_archived: bool = False,
    db: Session = Depends(get_db),
    current_user: dict = Depends(get_current_user)
):
    """
    获取项目文件夹列表

    Args:
        project_id: 项目ID
        parent_id: 父文件夹ID，None表示获取根文件夹
        include_archived: 是否包含已归档的文件夹
        db: 数据库会话
        current_user: 当前用户

    Returns:
        FolderListResponse: 文件夹列表
    """
    user_id = current_user.get("user_id")

    # 检查项目访问权限
    require_project_access(user_id, project_id, db, current_user)

    # 构建查询
    query = db.query(Folder).filter(Folder.project_id == project_id)

    # 父文件夹过滤
    if parent_id is None:
        query = query.filter(Folder.parent_id.is_(None))
    else:
        query = query.filter(Folder.parent_id == parent_id)

    # 状态过滤
    if not include_archived:
        query = query.filter(Folder.status == "active")

    # 排序
    query = query.order_by(Folder.sort_order, Folder.created_at)

    folders = query.all()
    metrics_map = get_folder_live_metrics(db, [folder.id for folder in folders])

    # 构建响应
    items = [_build_folder_response(folder, metrics_map) for folder in folders]

    return FolderListResponse(
        items=items,
        total=len(items)
    )


@router.post("/projects/{project_id}/folders", response_model=FolderResponse, status_code=status.HTTP_201_CREATED)
async def create_folder(
    project_id: int,
    folder_data: FolderCreate,
    db: Session = Depends(get_db),
    current_user: dict = Depends(get_current_user)
):
    """
    创建文件夹

    Args:
        project_id: 项目ID
        folder_data: 文件夹创建数据
        db: 数据库会话
        current_user: 当前用户

    Returns:
        FolderResponse: 创建的文件夹
    """
    user_id = current_user.get("user_id")

    # 项目管理员及以上才能创建文件夹
    require_project_admin_or_super(user_id, project_id, db, current_user)

    # 检查项目是否存在
    project = db.query(Project).filter(Project.id == project_id).first()
    if not project:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="项目不存在"
        )

    # 验证 cap_count > target_count
    if folder_data.cap_count <= folder_data.target_count:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="容量上限必须大于目标数量"
        )

    parent = _get_folder_parent(db, project_id, folder_data.parent_id)
    _ensure_unique_folder_name(db, project_id, folder_data.parent_id, folder_data.name)

    path_key = _build_folder_path_key(folder_data.name, parent)

    # 创建文件夹
    folder = Folder(
        project_id=project_id,
        parent_id=folder_data.parent_id,
        name=folder_data.name,
        path_key=path_key,
        target_count=folder_data.target_count,
        cap_count=folder_data.cap_count,
        sort_order=folder_data.sort_order,
        created_by=user_id
    )

    db.add(folder)
    db.commit()
    db.refresh(folder)
    invalidate_statistics_cache()

    write_operation_log(
        db,
        operation="folder_create",
        current_user=current_user,
        project_id=project_id,
        resource_type="folder",
        resource_id=folder.id,
        resource_name=folder.name,
        details={
            "parent_id": folder.parent_id,
            "target_count": folder.target_count,
            "cap_count": folder.cap_count,
        },
        status_code=status.HTTP_201_CREATED,
    )

    metrics_map = get_folder_live_metrics(db, [folder.id])
    return _build_folder_response(folder, metrics_map)


@router.get("/folders/{folder_id}", response_model=FolderResponse)
async def get_folder(
    folder_id: int,
    db: Session = Depends(get_db),
    current_user: dict = Depends(get_current_user)
):
    """
    获取文件夹详情

    Args:
        folder_id: 文件夹ID
        db: 数据库会话
        current_user: 当前用户

    Returns:
        FolderResponse: 文件夹详情
    """
    user_id = current_user.get("user_id")

    folder = db.query(Folder).filter(Folder.id == folder_id).first()
    if not folder:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="文件夹不存在"
        )

    # 检查项目访问权限
    require_project_access(user_id, folder.project_id, db, current_user)

    metrics_map = get_folder_live_metrics(db, [folder.id])
    return _build_folder_response(folder, metrics_map)


@router.put("/folders/{folder_id}", response_model=FolderResponse)
async def update_folder(
    folder_id: int,
    folder_data: FolderUpdate,
    db: Session = Depends(get_db),
    current_user: dict = Depends(get_current_user)
):
    """
    更新文件夹

    Args:
        folder_id: 文件夹ID
        folder_data: 文件夹更新数据
        db: 数据库会话
        current_user: 当前用户

    Returns:
        FolderResponse: 更新后的文件夹
    """
    user_id = current_user.get("user_id")

    folder = db.query(Folder).filter(Folder.id == folder_id).first()
    if not folder:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="文件夹不存在"
        )

    # 项目管理员及以上才能修改文件夹
    require_project_admin_or_super(user_id, folder.project_id, db, current_user)

    update_data = folder_data.model_dump(exclude_unset=True)

    new_name = update_data.get("name", folder.name)
    new_parent_id = update_data["parent_id"] if "parent_id" in update_data else folder.parent_id
    new_target_count = update_data.get("target_count", folder.target_count)
    new_cap_count = update_data.get("cap_count", folder.cap_count)
    new_status = update_data.get("status", folder.status)
    new_sort_order = update_data.get("sort_order", folder.sort_order)

    parent = _get_folder_parent(db, folder.project_id, new_parent_id)
    if parent is not None:
        _ensure_folder_not_moved_to_descendant(db, folder, parent)

    # 验证 cap_count > target_count
    if new_cap_count <= new_target_count:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="容量上限需要大于目标数量"
        )

    live_metrics = get_folder_live_metrics(db, [folder.id]).get(folder.id, {})
    current_total_count = int(live_metrics.get("current_total_count", folder.current_total_count or 0))
    if new_cap_count < current_total_count:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"容量上限不能小于当前文件数 ({current_total_count})"
        )

    _ensure_unique_folder_name(
        db,
        folder.project_id,
        new_parent_id,
        new_name,
        exclude_id=folder.id
    )

    path_changed = new_name != folder.name or new_parent_id != folder.parent_id

    folder.name = new_name
    folder.parent_id = new_parent_id
    folder.target_count = new_target_count
    folder.cap_count = new_cap_count
    folder.status = new_status
    folder.sort_order = new_sort_order

    if path_changed:
        folder.path_key = _build_folder_path_key(new_name, parent)
        db.flush()
        _refresh_descendant_path_keys(db, folder)

    db.commit()
    db.refresh(folder)
    invalidate_statistics_cache()

    write_operation_log(
        db,
        operation="folder_update",
        current_user=current_user,
        project_id=folder.project_id,
        resource_type="folder",
        resource_id=folder.id,
        resource_name=folder.name,
        details=folder_data.model_dump(exclude_none=True),
        status_code=status.HTTP_200_OK,
    )

    metrics_map = get_folder_live_metrics(db, [folder.id])
    return _build_folder_response(folder, metrics_map)


@router.post("/projects/{project_id}/folders/reorder")
async def reorder_project_folders(
    project_id: int,
    reorder_data: FolderReorderRequest,
    db: Session = Depends(get_db),
    current_user: dict = Depends(get_current_user)
):
    """
    批量调整文件夹层级和排序
    """
    user_id = current_user.get("user_id")
    require_project_admin_or_super(user_id, project_id, db, current_user)

    folders = db.query(Folder).filter(Folder.project_id == project_id).all()
    folder_map = {folder.id: folder for folder in folders}
    requested_ids = [item.id for item in reorder_data.items]

    if len(set(requested_ids)) != len(requested_ids):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="批量更新中包含重复的文件夹ID"
        )

    for item in reorder_data.items:
        folder = folder_map.get(item.id)
        if folder is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"文件夹不存在: {item.id}"
            )
        if item.parent_id is not None and item.parent_id not in folder_map:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"父文件夹不存在: {item.parent_id}"
            )

    final_parent_map = {folder.id: folder.parent_id for folder in folders}
    final_sort_map = {folder.id: folder.sort_order for folder in folders}
    for item in reorder_data.items:
        final_parent_map[item.id] = item.parent_id
        final_sort_map[item.id] = item.sort_order

    for folder_id, parent_id in final_parent_map.items():
        visited = set()
        current_parent_id = parent_id
        while current_parent_id is not None:
            if current_parent_id == folder_id:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail="不能将文件夹移动到自己的子文件夹下"
                )
            if current_parent_id in visited:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail="文件夹层级存在循环引用"
                )
            visited.add(current_parent_id)
            current_parent_id = final_parent_map.get(current_parent_id)

    sibling_name_map = {}
    for folder in folders:
        final_parent_id = final_parent_map[folder.id]
        key = (final_parent_id, folder.name)
        if key in sibling_name_map and sibling_name_map[key] != folder.id:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f'同一目录下存在重名文件夹: "{folder.name}"'
            )
        sibling_name_map[key] = folder.id

    for item in reorder_data.items:
        folder = folder_map[item.id]
        folder.parent_id = item.parent_id
        folder.sort_order = item.sort_order

    _rebuild_project_folder_path_keys(folders)

    db.commit()
    invalidate_statistics_cache()

    write_operation_log(
        db,
        operation="folder_reorder",
        current_user=current_user,
        project_id=project_id,
        resource_type="folder_batch",
        resource_name=f"project_{project_id}",
        details={
            "folder_ids": requested_ids,
            "updated_count": len(reorder_data.items),
        },
        status_code=status.HTTP_200_OK,
    )

    return success({
        "message": "文件夹顺序更新成功",
        "updated_count": len(reorder_data.items)
    })


@router.delete("/folders/{folder_id}")
async def delete_folder(
    folder_id: int,
    db: Session = Depends(get_db),
    current_user: dict = Depends(require_root_admin)
):
    """
    删除文件夹（仅 root 管理员）

    Args:
        folder_id: 文件夹ID
        db: 数据库会话
        current_user: 当前用户（需要 root 权限）

    Returns:
        None
    """
    folder = db.query(Folder).filter(Folder.id == folder_id).first()
    if not folder:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="文件夹不存在"
        )

    # 检查是否有子文件夹
    children_count = db.query(Folder).filter(Folder.parent_id == folder_id).count()
    if children_count > 0:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"文件夹下有 {children_count} 个子文件夹，请先删除或移动子文件夹"
        )

    # 检查是否有文档
    doc_count = db.query(Document).filter(Document.folder_id == folder_id).count()
    if doc_count > 0:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"文件夹中有 {doc_count} 个文档， 请先删除或移动文档"
        )

    project_id = folder.project_id
    folder_name = folder.name
    db.delete(folder)
    db.commit()
    invalidate_statistics_cache()

    write_operation_log(
        db,
        operation="folder_delete",
        current_user=current_user,
        project_id=project_id,
        resource_type="folder",
        resource_id=folder_id,
        resource_name=folder_name,
        details={"children_count": children_count, "document_count": doc_count},
        status_code=status.HTTP_200_OK,
    )


# =====================================================
# 文件夹树 API
# =====================================================

@router.get("/projects/{project_id}/folders/tree", response_model=FolderTreeResponse)
async def get_folder_tree(
    project_id: int,
    include_archived: bool = False,
    db: Session = Depends(get_db),
    current_user: dict = Depends(get_current_user)
):
    """
    获取项目文件夹树

    Args:
        project_id: 项目ID
        include_archived: 是否包含已归档的文件夹
        db: 数据库会话
        current_user: 当前用户

    Returns:
        FolderTreeResponse: 文件夹树
    """
    user_id = current_user.get("user_id")

    # 检查项目访问权限
    require_project_access(user_id, project_id, db, current_user)

    # 获取所有文件夹
    query = db.query(Folder).filter(Folder.project_id == project_id)
    if not include_archived:
        query = query.filter(Folder.status == "active")

    folders = query.order_by(Folder.sort_order, Folder.created_at).all()
    metrics_map = get_folder_live_metrics(db, [folder.id for folder in folders])

    # 构建树形结构
    folder_map = {f.id: _build_folder_response(f, metrics_map) for f in folders}

    # 建立父子关系
    root_folders = []
    for folder in folders:
        folder_response = folder_map[folder.id]
        if folder.parent_id and folder.parent_id in folder_map:
            parent = folder_map[folder.parent_id]
            if parent.children is None:
                parent.children = []
            parent.children.append(folder_response)
        else:
            root_folders.append(folder_response)

    # 计算最大深度
    def calculate_depth(folders: List[FolderResponse], current_depth: int = 0) -> int:
        if not folders:
            return current_depth
        return max(calculate_depth(f.children or [], current_depth + 1) for f in folders) if current_depth else 1

    max_depth = calculate_depth(root_folders)

    return FolderTreeResponse(
        folders=root_folders,
        total_folders=len(folders),
        max_depth=max_depth
    )


# =====================================================
# 文件夹面包屑 API
# =====================================================

@router.get("/folders/{folder_id}/breadcrumb", response_model=FolderBreadcrumbResponse)
async def get_folder_breadcrumb(
    folder_id: int,
    db: Session = Depends(get_db),
    current_user: dict = Depends(get_current_user)
):
    """
    获取文件夹面包屑导航

    Args:
        folder_id: 文件夹ID
        db: 数据库会话
        current_user: 当前用户

    Returns:
        FolderBreadcrumbResponse: 面包屑导航
    """
    user_id = current_user.get("user_id")

    folder = db.query(Folder).filter(Folder.id == folder_id).first()
    if not folder:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="文件夹不存在"
        )

    # 检查项目访问权限
    require_project_access(user_id, folder.project_id, db, current_user)

    # 构建面包屑路径
    items = []
    current = folder
    while current:
        items.insert(0, {
            "id": current.id,
            "name": current.name,
            "parent_id": current.parent_id
        })
        if current.parent_id:
            current = db.query(Folder).filter(Folder.id == current.parent_id).first()
        else:
            current = None

    return FolderBreadcrumbResponse(
        items=items,
        full_path="/".join(item["name"] for item in items)
    )


# =====================================================
# 文件夹容量检查 API
# =====================================================

@router.get("/folders/{folder_id}/capacity")
async def check_folder_capacity(
    folder_id: int,
    db: Session = Depends(get_db),
    current_user: dict = Depends(get_current_user)
):
    """
    检查文件夹容量状态

    Args:
        folder_id: 文件夹ID
        db: 数据库会话
        current_user: 当前用户

    Returns:
        dict: 容量状态信息
    """
    user_id = current_user.get("user_id")

    folder = db.query(Folder).filter(Folder.id == folder_id).first()
    if not folder:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="文件夹不存在"
        )

    # 检查项目访问权限
    require_project_access(user_id, folder.project_id, db, current_user)

    metrics = get_folder_live_metrics(db, [folder.id]).get(folder.id, {})
    current_total_count = int(metrics.get("current_total_count", folder.current_total_count or 0))
    current_approved_count = int(metrics.get("current_approved_count", folder.current_approved_count or 0))

    return {
        "folder_id": folder.id,
        "folder_name": folder.name,
        "target_count": folder.target_count,
        "cap_count": folder.cap_count,
        "current_total_count": current_total_count,
        "current_approved_count": current_approved_count,
        "available_slots": folder.cap_count - current_total_count,
        "is_at_capacity": current_total_count >= folder.cap_count,
        "progress_percentage": round(current_approved_count / folder.target_count * 100, 2) if folder.target_count > 0 else 0,
        "capacity_percentage": round(current_total_count / folder.cap_count * 100, 2) if folder.cap_count > 0 else 0
    }

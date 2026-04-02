"""
文档模板管理 API
"""
from fastapi import APIRouter, Depends, HTTPException, status, Query
from sqlalchemy.orm import Session
from typing import Optional

from app.database import get_db
from app.core.deps import (
    get_current_user,
    require_super_admin,
    require_project_access,
    require_project_admin_or_super,
    is_super_admin,
    is_project_member
)
from app.models import (
    Project,
    DocumentTemplate,
    TemplateField,
    Document,
    DocumentFieldValue,
    ProjectMember,
)
from app.schemas.project import (
    DocumentTemplateCreate,
    DocumentTemplateUpdate,
    DocumentTemplateResponse,
    DocumentTemplateListResponse,
    DocumentTemplateDetailResponse,
    TemplateFieldCreate,
    TemplateFieldUpdate,
    TemplateFieldResponse,
    CopyTemplateRequest
)
from app.core.response import success, paginated, ErrorCode

router = APIRouter()


# =====================================================
# 模板管理 API
# =====================================================

@router.post("", status_code=status.HTTP_201_CREATED)
async def create_template(
    template_data: DocumentTemplateCreate,
    current_user: dict = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """
    创建文档模板

    - 超级管理员：可以为任何项目创建模板
    - 项目管理员：可以为自己管理的项目创建模板
    """
    user_id = current_user["user_id"]

    # 检查项目是否存在
    project = db.query(Project).filter(Project.id == template_data.project_id).first()
    if not project:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=ErrorCode.NOT_FOUND.value
        )

    # 权限检查：超级管理员或项目管理员
    require_project_admin_or_super(user_id, template_data.project_id, db, current_user)

    # 创建模板
    template = DocumentTemplate(
        project_id=template_data.project_id,
        name=template_data.name,
        description=template_data.description,
        is_required=template_data.is_required,
        sort_order=template_data.sort_order
    )
    db.add(template)
    db.flush()  # 获取 template.id

    # 如果有字段，批量创建
    if template_data.fields:
        for field_data in template_data.fields:
            field = TemplateField(
                template_id=template.id,
                field_name=field_data.field_name,
                field_type=field_data.field_type.value,
                is_required=field_data.is_required,
                sort_order=field_data.sort_order,
                options=field_data.options
            )
            db.add(field)

    db.commit()
    db.refresh(template)

    return success(DocumentTemplateResponse.model_validate(template))


@router.get("")
async def list_templates(
    project_id: Optional[int] = Query(None, description="项目ID过滤"),
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    current_user: dict = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """
    获取模板列表

    - 超级管理员：可以看到所有模板
    - 项目成员：只能看到自己参与项目的模板
    """
    user_id = current_user["user_id"]
    query = db.query(DocumentTemplate)

    # 项目过滤
    if project_id:
        # 检查项目访问权限
        require_project_access(user_id, project_id, db, current_user)
        query = query.filter(DocumentTemplate.project_id == project_id)
    else:
        # 非超级管理员只能看到自己参与项目的模板
        if not is_super_admin(current_user):
            member_project_ids = db.query(ProjectMember.project_id).filter(
                ProjectMember.user_id == user_id
            ).subquery()
            query = query.filter(DocumentTemplate.project_id.in_(member_project_ids))

    # 统计总数
    total = query.count()

    # 分页
    templates = query.order_by(
        DocumentTemplate.project_id,
        DocumentTemplate.sort_order,
        DocumentTemplate.created_at.desc()
    ).offset((page - 1) * page_size).limit(page_size).all()

    return paginated([DocumentTemplateResponse.model_validate(t) for t in templates], total, page, page_size)


@router.get("/{template_id}")
async def get_template(
    template_id: int,
    current_user: dict = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """
    获取模板详情（含字段列表）
    """
    user_id = current_user["user_id"]

    template = db.query(DocumentTemplate).filter(
        DocumentTemplate.id == template_id
    ).first()
    if not template:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=ErrorCode.NOT_FOUND.value
        )

    # 检查项目访问权限
    require_project_access(user_id, template.project_id, db, current_user)

    # 获取项目名称
    project = db.query(Project).filter(Project.id == template.project_id).first()

    # 获取字段列表
    fields = db.query(TemplateField).filter(
        TemplateField.template_id == template_id
    ).order_by(TemplateField.sort_order).all()

    return success(DocumentTemplateDetailResponse(
        id=template.id,
        project_id=template.project_id,
        project_name=project.name if project else None,
        name=template.name,
        description=template.description,
        is_required=template.is_required,
        sort_order=template.sort_order,
        fields=[TemplateFieldResponse.model_validate(f) for f in fields],
        created_at=template.created_at,
        updated_at=template.updated_at
    ))


@router.put("/{template_id}")
async def update_template(
    template_id: int,
    template_data: DocumentTemplateUpdate,
    current_user: dict = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """
    更新模板信息

    - 超级管理员：可以更新任何模板
    - 项目管理员：可以更新自己项目的模板
    """
    user_id = current_user["user_id"]

    template = db.query(DocumentTemplate).filter(
        DocumentTemplate.id == template_id
    ).first()
    if not template:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=ErrorCode.NOT_FOUND.value
        )

    # 权限检查
    require_project_admin_or_super(user_id, template.project_id, db, current_user)

    # 更新字段
    if template_data.name is not None:
        template.name = template_data.name
    if template_data.description is not None:
        template.description = template_data.description
    if template_data.is_required is not None:
        template.is_required = template_data.is_required
    if template_data.sort_order is not None:
        template.sort_order = template_data.sort_order

    db.commit()
    db.refresh(template)

    return success(DocumentTemplateResponse.model_validate(template))


@router.delete("/{template_id}")
async def delete_template(
    template_id: int,
    current_user: dict = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """
    删除模板

    - 超级管理员：可以删除任何模板
    - 项目管理员：可以删除自己项目的模板

    注意：只能删除没有被文档使用的模板
    """
    user_id = current_user["user_id"]

    template = db.query(DocumentTemplate).filter(
        DocumentTemplate.id == template_id
    ).first()
    if not template:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=ErrorCode.NOT_FOUND.value
        )

    # 权限检查
    require_project_admin_or_super(user_id, template.project_id, db, current_user)

    # 检查是否有文档使用此模板（通过 document_field_values 关联）
    used_count = db.query(DocumentFieldValue).join(TemplateField).filter(
        TemplateField.template_id == template_id
    ).count()

    if used_count > 0:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=ErrorCode.VALIDATION_ERROR.value
        )

    db.delete(template)
    db.commit()

    return success({
        "message": "模板已删除",
        "template_id": template_id
    })


# =====================================================
# 模板字段管理 API
# =====================================================

@router.post("/{template_id}/fields", status_code=status.HTTP_201_CREATED)
async def add_template_field(
    template_id: int,
    field_data: TemplateFieldCreate,
    current_user: dict = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """
    添加模板字段

    - 超级管理员：可以为任何模板添加字段
    - 项目管理员：可以为自己项目的模板添加字段
    """
    user_id = current_user["user_id"]

    template = db.query(DocumentTemplate).filter(
        DocumentTemplate.id == template_id
    ).first()
    if not template:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=ErrorCode.NOT_FOUND.value
        )

    # 权限检查
    require_project_admin_or_super(user_id, template.project_id, db, current_user)

    # 创建字段
    field = TemplateField(
        template_id=template_id,
        field_name=field_data.field_name,
        field_type=field_data.field_type.value,
        is_required=field_data.is_required,
        sort_order=field_data.sort_order,
        options=field_data.options
    )
    db.add(field)
    db.commit()
    db.refresh(field)

    return success(TemplateFieldResponse.model_validate(field))


@router.put("/{template_id}/fields/{field_id}")
async def update_template_field(
    template_id: int,
    field_id: int,
    field_data: TemplateFieldUpdate,
    current_user: dict = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """
    更新模板字段

    - 超级管理员：可以更新任何模板字段
    - 项目管理员：可以更新自己项目模板的字段
    """
    user_id = current_user["user_id"]

    # 检查模板是否存在
    template = db.query(DocumentTemplate).filter(
        DocumentTemplate.id == template_id
    ).first()
    if not template:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=ErrorCode.NOT_FOUND.value
        )

    # 权限检查
    require_project_admin_or_super(user_id, template.project_id, db, current_user)

    # 检查字段是否存在且属于该模板
    field = db.query(TemplateField).filter(
        TemplateField.id == field_id,
        TemplateField.template_id == template_id
    ).first()
    if not field:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=ErrorCode.NOT_FOUND.value
        )

    # 更新字段
    if field_data.field_name is not None:
        field.field_name = field_data.field_name
    if field_data.field_type is not None:
        field.field_type = field_data.field_type.value
    if field_data.is_required is not None:
        field.is_required = field_data.is_required
    if field_data.sort_order is not None:
        field.sort_order = field_data.sort_order
    if field_data.options is not None:
        field.options = field_data.options

    db.commit()
    db.refresh(field)

    return success(TemplateFieldResponse.model_validate(field))


@router.delete("/{template_id}/fields/{field_id}")
async def delete_template_field(
    template_id: int,
    field_id: int,
    current_user: dict = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """
    删除模板字段

    - 超级管理员：可以删除任何模板字段
    - 项目管理员：可以删除自己项目模板的字段

    注意：会级联删除相关的文档字段值
    """
    user_id = current_user["user_id"]

    # 检查模板是否存在
    template = db.query(DocumentTemplate).filter(
        DocumentTemplate.id == template_id
    ).first()
    if not template:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=ErrorCode.NOT_FOUND.value
        )

    # 权限检查
    require_project_admin_or_super(user_id, template.project_id, db, current_user)

    # 检查字段是否存在且属于该模板
    field = db.query(TemplateField).filter(
        TemplateField.id == field_id,
        TemplateField.template_id == template_id
    ).first()
    if not field:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=ErrorCode.NOT_FOUND.value
        )

    db.delete(field)
    db.commit()

    return success({
        "message": "字段已删除",
        "field_id": field_id
    })


@router.post("/{template_id}/copy", status_code=status.HTTP_201_CREATED)
async def copy_template(
    template_id: int,
    copy_data: CopyTemplateRequest,
    current_user: dict = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """
    复制模板到其他项目

    - 超级管理员：可以复制任何模板到任何项目
    - 项目管理员：只能复制自己项目的模板到自己管理的项目
    """
    user_id = current_user["user_id"]

    # 检查源模板是否存在
    source_template = db.query(DocumentTemplate).filter(
        DocumentTemplate.id == template_id
    ).first()
    if not source_template:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=ErrorCode.NOT_FOUND.value
        )

    # 检查目标项目是否存在
    target_project = db.query(Project).filter(
        Project.id == copy_data.target_project_id
    ).first()
    if not target_project:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=ErrorCode.NOT_FOUND.value
        )

    # 权限检查：对源项目的读取权限
    require_project_access(user_id, source_template.project_id, db, current_user)

    # 权限检查：对目标项目的管理权限
    require_project_admin_or_super(user_id, copy_data.target_project_id, db, current_user)

    # 创建新模板
    new_template = DocumentTemplate(
        project_id=copy_data.target_project_id,
        name=f"{source_template.name}（副本）",
        description=source_template.description,
        is_required=source_template.is_required,
        sort_order=source_template.sort_order
    )
    db.add(new_template)
    db.flush()  # 获取 new_template.id

    # 复制字段
    source_fields = db.query(TemplateField).filter(
        TemplateField.template_id == template_id
    ).all()

    for source_field in source_fields:
        new_field = TemplateField(
            template_id=new_template.id,
            field_name=source_field.field_name,
            field_type=source_field.field_type,
            is_required=source_field.is_required,
            sort_order=source_field.sort_order,
            options=source_field.options
        )
        db.add(new_field)

    db.commit()
    db.refresh(new_template)

    return success(DocumentTemplateResponse.model_validate(new_template))

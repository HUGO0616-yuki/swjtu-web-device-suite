"""
增强版文件上传 API
支持流式上传、批量上传、文件类型验证、备份选项
"""
import logging
import os
import json
import hashlib
import shutil
import re
from pathlib import Path
from typing import FrozenSet, Optional, List
from datetime import datetime
from uuid import uuid4

import magic
from fastapi import APIRouter, Depends, UploadFile, File, HTTPException, status, Form
from sqlalchemy.orm import Session

from app.database import get_db
from app.core.deps import (
    get_current_user,
    require_project_access,
)
from app.models import Document, Project, StorageDisk, DocumentFieldValue, Folder
from app.config import settings
from app.core.response import success
from app.services import backup_document, invalidate_statistics_cache
from app.services.audit import write_operation_log

logger = logging.getLogger(__name__)

router = APIRouter()
DISABLED_UPLOAD_DIR = "/__fallback_disabled__"


# =====================================================
# 辅助函数
# =====================================================

def get_file_extension(filename: str) -> str:
    """获取文件扩展名（小写）"""
    return os.path.splitext(filename)[1].lower()


def validate_upload_id(upload_id: str) -> None:
    """
    验证 upload_id 是否为有效的 MD5 哈希值，防止路径遍历攻击

    Args:
        upload_id: 要验证的上传ID

    Raises:
        HTTPException: 如果 upload_id 无效
    """
    # MD5 哈希值应该是 32 个十六进制字符
    if not re.match(r'^[a-f0-9]{32}$', upload_id.lower()):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="无效的上传ID格式"
        )


def validate_file_type(
    filename: str,
    content_type: str,
    file_content: Optional[bytes] = None,
) -> tuple[bool, str]:
    """
    验证文件类型（扩展名 + MIME类型 + magic bytes 内容检测）

    Args:
        filename: 文件名（用于提取扩展名）
        content_type: HTTP 声明的 Content-Type
        file_content: 文件内容的初始字节（用于 magic bytes 验证）。
                      传入 None 时跳过内容检测（保持向后兼容）。

    Returns:
        (is_valid, error_message)
    """
    ext = get_file_extension(filename)
    allowed_types = settings.get_allowed_file_types()
    normalized_allowed_types = {
        file_type if file_type.startswith(".") else f".{file_type}"
        for file_type in allowed_types
    }
    allowed_types = sorted(file_type.lstrip(".") for file_type in normalized_allowed_types)

    # 检查扩展名
    if ext not in normalized_allowed_types:
        return False, f"不支持的文件类型: {ext}。允许的类型: {', '.join(allowed_types[:10])}..."

    # 检查MIME类型（如果提供了的话）
    if content_type and content_type != "application/octet-stream":
        # 对于某些常见类型，放宽MIME检查
        mime_allowed = content_type in settings.get_allowed_mime_types()
        if not mime_allowed:
            # 某些浏览器可能发送不同的MIME类型，允许通过
            pass  # 放宽MIME检查

    # Magic bytes 内容验证：读取文件实际内容判断真实类型
    if file_content is not None and len(file_content) > 0:
        is_content_valid, content_error = _validate_file_content(ext, file_content)
        if not is_content_valid:
            return False, content_error

    return True, ""


def _validate_file_content(
    declared_ext: str,
    file_content: bytes,
) -> tuple[bool, str]:
    """
    使用 python-magic 读取文件 magic bytes，验证文件实际内容是否与声明的扩展名一致。

    Args:
        declared_ext: 声明的文件扩展名（含点号，如 ".pdf"）
        file_content: 文件的初始字节（至少前 2048 字节以保证 magic 检测准确）

    Returns:
        (is_valid, error_message)
    """
    try:
        detected_mime = magic.from_buffer(file_content, mime=True)
    except Exception as exc:
        logger.warning("magic bytes 检测失败，跳过内容验证: %s", exc)
        return True, ""

    if not detected_mime:
        return True, ""

    allowed_mimes = _get_allowed_mimes_for_extension(declared_ext)

    # 如果该扩展名没有注册任何已知 MIME 映射（如某些 CAD/工程格式），
    # 则跳过内容检查以避免误拒
    if not allowed_mimes:
        return True, ""

    # 检查检测到的 MIME 是否与扩展名兼容
    if detected_mime in allowed_mimes:
        return True, ""

    # 检测到的 MIME 不在该扩展名的允许列表中 -> 拒绝
    logger.warning(
        "文件内容与扩展名不匹配: 声明扩展名=%s, 检测到MIME=%s, 期望MIME=%s",
        declared_ext,
        detected_mime,
        allowed_mimes,
    )
    return (
        False,
        f"文件内容与扩展名不匹配: 声明类型 {declared_ext}, 实际内容为 {detected_mime}",
    )


def _get_allowed_mimes_for_extension(ext: str) -> FrozenSet[str]:
    """
    返回给定扩展名所允许的 MIME 类型集合。

    对于文本类格式（.txt, .csv, .md, .json, .xml, .rtf），
    magic 库可能返回多种 text/* 变体，因此将常见文本 MIME 也纳入白名单。
    """
    _EXTENSION_MIME_MAP: dict[str, frozenset[str]] = {
        # Documents
        ".pdf": frozenset({"application/pdf"}),
        ".doc": frozenset({"application/msword"}),
        ".docx": frozenset({
            "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
            "application/zip",
        }),
        ".xls": frozenset({"application/vnd.ms-excel", "application/octet-stream"}),
        ".xlsx": frozenset({
            "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            "application/zip",
        }),
        ".ppt": frozenset({"application/vnd.ms-powerpoint", "application/octet-stream"}),
        ".pptx": frozenset({
            "application/vnd.openxmlformats-officedocument.presentationml.presentation",
            "application/zip",
        }),
        ".txt": frozenset({"text/plain"}),
        ".rtf": frozenset({"text/rtf", "application/rtf"}),
        ".odt": frozenset({"application/vnd.oasis.opendocument.text", "application/zip"}),
        # Images
        ".png": frozenset({"image/png"}),
        ".jpg": frozenset({"image/jpeg"}),
        ".jpeg": frozenset({"image/jpeg"}),
        ".gif": frozenset({"image/gif"}),
        ".bmp": frozenset({"image/bmp", "image/x-ms-bmp"}),
        ".svg": frozenset({"image/svg+xml", "text/xml", "application/xml"}),
        ".webp": frozenset({"image/webp"}),
        ".tiff": frozenset({"image/tiff"}),
        # Archives
        ".zip": frozenset({"application/zip", "application/x-zip-compressed"}),
        ".rar": frozenset({"application/x-rar-compressed", "application/vnd.rar"}),
        ".7z": frozenset({"application/x-7z-compressed"}),
        ".tar": frozenset({"application/x-tar"}),
        ".gz": frozenset({"application/gzip", "application/x-gzip"}),
        # Video
        ".mp4": frozenset({"video/mp4", "application/mp4"}),
        ".mov": frozenset({"video/quicktime"}),
        ".avi": frozenset({"video/x-msvideo", "video/avi", "application/octet-stream"}),
        ".mkv": frozenset({"video/x-matroska", "application/octet-stream"}),
        ".webm": frozenset({"video/webm", "audio/webm"}),
        ".flv": frozenset({"video/x-flv", "application/octet-stream"}),
        ".wmv": frozenset({"video/x-ms-wmv", "application/octet-stream"}),
        # Audio
        ".mp3": frozenset({"audio/mpeg", "audio/mp3"}),
        ".wav": frozenset({"audio/wav", "audio/x-wav", "audio/wave"}),
        ".flac": frozenset({"audio/flac", "audio/x-flac"}),
        ".aac": frozenset({"audio/aac", "audio/x-aac", "audio/mp4"}),
        # Text / data (text formats have many MIME variants from libmagic)
        ".json": frozenset({"application/json", "text/plain"}),
        ".xml": frozenset({"application/xml", "text/xml", "text/plain"}),
        ".csv": frozenset({"text/csv", "text/plain", "application/csv"}),
        ".md": frozenset({"text/markdown", "text/plain", "text/x-markdown"}),
    }
    return _EXTENSION_MIME_MAP.get(ext, frozenset())


def get_folder_path(folder_id: Optional[int], db: Session) -> str:
    """
    获取文件夹的相对路径（用于存储）
    """
    if not folder_id:
        return ""

    folder = db.query(Folder).filter(Folder.id == folder_id).first()
    if not folder:
        return ""

    return folder.path_key


def get_chunk_temp_root() -> str:
    """Get a writable temp root for chunk uploads."""
    if settings.UPLOAD_DIR and settings.UPLOAD_DIR != DISABLED_UPLOAD_DIR:
        return settings.UPLOAD_DIR
    return "/app/uploads"


def get_project_storage_root(disk: Optional[StorageDisk]) -> str:
    """Prefer the mounted disk path, fallback to a writable local upload dir."""
    if disk and disk.mount_path:
        return disk.mount_path
    return get_chunk_temp_root()


def ensure_writable_dir(path: str) -> None:
    """Create a directory or raise a controlled API error when storage is unavailable."""
    try:
        os.makedirs(path, exist_ok=True)
    except OSError as exc:
        logger.error(f"存储目录不可用: {path} - {exc}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="存储目录不可用，请联系管理员"
        ) from exc


def build_unique_filename(filename: str) -> str:
    """Build a collision-resistant filename while preserving the original basename."""
    original_name = Path(filename).name
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S_%f")
    return f"{timestamp}_{uuid4().hex[:8]}_{original_name}"


def build_temp_path(full_path: str) -> str:
    return f"{full_path}.part.{uuid4().hex}"


def calculate_sha256(file_path: str) -> str:
    """计算文件的SHA-256校验和"""
    hash_sha256 = hashlib.sha256()
    with open(file_path, "rb") as f:
        for chunk in iter(lambda: f.read(8192), b""):
            hash_sha256.update(chunk)
    return hash_sha256.hexdigest()


def remove_file_quietly(file_path: Optional[str]) -> None:
    if not file_path:
        return
    try:
        if os.path.exists(file_path):
            os.remove(file_path)
    except OSError:
        pass


def reserve_disk_space(disk: StorageDisk, required_bytes: int) -> None:
    if not disk or not disk.is_active:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="存储硬盘未配置或不可用"
        )

    required_bytes = int(required_bytes or 0)
    current_used = int(disk.used_space or 0)
    total_space = int(disk.total_space or 0)
    if total_space and current_used + required_bytes > total_space:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="存储空间不足"
        )

    disk.used_space = current_used + required_bytes


async def save_file_streaming(file: UploadFile, full_path: str) -> int:
    """
    流式保存文件（分块写入）

    Returns:
        文件大小（字节）
    """
    file_size = 0
    os.makedirs(os.path.dirname(full_path), exist_ok=True)
    temp_path = build_temp_path(full_path)

    try:
        with open(temp_path, "wb") as f:
            while True:
                chunk = await file.read(settings.CHUNK_SIZE)
                if not chunk:
                    break
                f.write(chunk)
                file_size += len(chunk)

                max_size = get_upload_size_limit_bytes()
                if max_size is not None and file_size > max_size:
                    raise HTTPException(
                        status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
                        detail=f"文件大小超过限制 ({settings.MAX_UPLOAD_SIZE_MB}MB)"
                    )

        os.replace(temp_path, full_path)
        return file_size
    except Exception:
        remove_file_quietly(temp_path)
        raise


def save_bytes_atomic(content: bytes, full_path: str) -> int:
    ensure_writable_dir(os.path.dirname(full_path))
    temp_path = build_temp_path(full_path)
    try:
        with open(temp_path, "wb") as f:
            f.write(content)
        os.replace(temp_path, full_path)
        return len(content)
    except Exception:
        remove_file_quietly(temp_path)
        raise


def get_expected_chunk_size(file_size: int, total_chunks: int, chunk_index: int) -> int:
    if total_chunks <= 0:
        return 0
    standard_chunk_size = settings.CHUNK_SIZE
    start = chunk_index * standard_chunk_size
    remaining = max(file_size - start, 0)
    return min(standard_chunk_size, remaining)


def get_upload_size_limit_bytes() -> Optional[int]:
    max_upload_size_mb = int(settings.MAX_UPLOAD_SIZE_MB or 0)
    if max_upload_size_mb <= 0:
        return None
    return max_upload_size_mb * 1024 * 1024


# =====================================================
# 单文件上传 API
# =====================================================

@router.post("/local")
async def upload_document(
    title: str = Form(...),
    project_id: int = Form(...),
    file: UploadFile = File(...),
    folder_id: Optional[int] = Form(None),
    category_id: Optional[int] = Form(None),
    template_id: Optional[int] = Form(None),
    description: Optional[str] = Form(None),
    field_values: Optional[str] = Form(None, description="模板字段值（JSON格式）"),
    enable_backup: bool = Form(False, description="是否启用备份"),
    current_user: dict = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """
    上传单个文档（增强版）

    支持流式上传、文件类型验证、文件夹归属、备份选项

    Args:
        title: 文档标题
        project_id: 项目ID
        file: 上传的文件
        folder_id: 文件夹ID（可选，用于组织文档）
        category_id: 分类ID（保留兼容）
        template_id: 模板ID（可选）
        description: 文档描述
        field_values: 模板字段值（JSON格式字符串）
        enable_backup: 是否启用备份到备份盘
    """
    user_id = current_user["user_id"]

    # 检查项目访问权限
    require_project_access(user_id, project_id, db, current_user)

    # 验证文件类型（扩展名 + magic bytes）
    # 先读取文件头部字节用于 magic bytes 检测
    file_head = await file.read(2048)
    await file.seek(0)  # 重置指针，后续 save_file_streaming 会重新读取
    is_valid, error_msg = validate_file_type(
        file.filename, file.content_type or "", file_head,
    )
    if not is_valid:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=error_msg
        )

    # 验证文件夹（如果指定）
    if folder_id:
        folder = db.query(Folder).filter(Folder.id == folder_id).first()
        if not folder:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="文件夹不存在"
            )
        if folder.project_id != project_id:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="文件夹不属于该项目"
            )
        # 检查文件夹容量
        if folder.current_total_count >= folder.cap_count:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="文件夹已达到容量上限"
            )

    # 获取项目并检查硬盘
    project = db.query(Project).filter(Project.id == project_id).first()
    if not project:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="项目不存在"
        )

    disk = db.query(StorageDisk).filter(StorageDisk.id == project.storage_disk_id).first()
    if not disk:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="存储硬盘未配置"
        )

    # 生成存储路径（包含文件夹层次）
    folder_path = get_folder_path(folder_id, db)
    project_path = os.path.join(get_project_storage_root(disk), f"project_{project_id}")
    if folder_path:
        project_path = os.path.join(project_path, folder_path)

    # 生成唯一文件名
    safe_filename = build_unique_filename(file.filename)
    full_path = os.path.join(project_path, safe_filename)

    # 确保目录存在
    ensure_writable_dir(project_path)

    try:
        file_size = await save_file_streaming(file, full_path)
        file_checksum = calculate_sha256(full_path)

        parsed_field_values = None
        if field_values:
            try:
                parsed_field_values = json.loads(field_values)
            except json.JSONDecodeError as exc:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail="字段值JSON格式无效"
                ) from exc

        reserve_disk_space(disk, file_size)

        document = Document(
            title=title,
            category_id=category_id,
            project_id=project_id,
            folder_id=folder_id,
            template_id=template_id,
            description=description,
            file_name=file.filename,
            file_path=full_path,
            file_size=file_size,
            file_type=file.content_type or "application/octet-stream",
            created_by=user_id,
            status="draft",
            is_backed_up=0
        )

        db.add(document)
        db.flush()

        if template_id and parsed_field_values:
            for field_id, value in parsed_field_values.items():
                db.add(DocumentFieldValue(
                    document_id=document.id,
                    field_id=int(field_id),
                    value=str(value) if value is not None else None
                ))

        if folder_id:
            folder = db.query(Folder).filter(Folder.id == folder_id).first()
            if folder:
                folder.current_total_count += 1

        db.commit()
        db.refresh(document)
        invalidate_statistics_cache()
    except HTTPException:
        db.rollback()
        remove_file_quietly(full_path)
        raise
    except Exception as e:
        db.rollback()
        remove_file_quietly(full_path)
        logger.error(f"文件保存失败: {str(e)}", exc_info=True)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="文件保存失败，请稍后重试"
        ) from e

    backup_status = "not_requested"
    backup_message = None
    if enable_backup:
        backup_result = backup_document(db, document)
        backup_status = "success" if backup_result.get("success") else "failed"
        backup_message = backup_result.get("error")
        db.refresh(document)

    write_operation_log(
        db,
        operation="document_upload",
        current_user=current_user,
        project_id=document.project_id,
        resource_type="document",
        resource_id=document.id,
        resource_name=document.title,
        details={
            "file_name": document.file_name,
            "file_size": document.file_size,
            "folder_id": document.folder_id,
            "backup_status": backup_status,
        },
        status_code=status.HTTP_200_OK,
    )

    response_payload = {
        "id": document.id,
        "title": document.title,
        "file_name": document.file_name,
        "file_size": document.file_size,
        "file_checksum": file_checksum,
        "project_id": document.project_id,
        "folder_id": document.folder_id,
        "status": document.status,
        "message": "文档上传成功，请提交审批"
    }
    if enable_backup:
        response_payload["backup_status"] = backup_status
        response_payload["backup_message"] = backup_message

    return success(response_payload)


# =====================================================
# 批量上传 API
# =====================================================

@router.post("/batch")
async def batch_upload_documents(
    project_id: int = Form(...),
    files: List[UploadFile] = File(...),
    folder_id: Optional[int] = Form(None),
    template_id: Optional[int] = Form(None),
    description: Optional[str] = Form(None),
    field_values: Optional[str] = Form(None),
    enable_backup: bool = Form(False),
    current_user: dict = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """
    批量上传文档

    支持部分成功：返回每个文件的上传结果

    Args:
        project_id: 项目ID
        files: 上传的文件列表
        folder_id: 文件夹ID（可选）
    """
    user_id = current_user["user_id"]

    # 检查项目访问权限
    require_project_access(user_id, project_id, db, current_user)

    # 验证文件夹
    if folder_id:
        folder = db.query(Folder).filter(Folder.id == folder_id).first()
        if not folder:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="文件夹不存在"
            )
        if folder.project_id != project_id:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="文件夹不属于该项目"
            )

    # 获取项目和硬盘
    project = db.query(Project).filter(Project.id == project_id).first()
    if not project:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="项目不存在"
        )

    disk = db.query(StorageDisk).filter(StorageDisk.id == project.storage_disk_id).first()
    if not disk:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="存储硬盘未配置"
        )

    parsed_field_values = None
    if field_values:
        try:
            parsed_field_values = json.loads(field_values)
        except json.JSONDecodeError as exc:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="字段值JSON格式无效"
            ) from exc

    # 批量上传处理
    results = []
    success_count = 0
    failure_count = 0

    for file in files:
        full_path = None
        try:
            db.refresh(disk)
            if folder_id:
                current_folder = db.query(Folder).filter(Folder.id == folder_id).first()
                if not current_folder:
                    raise HTTPException(
                        status_code=status.HTTP_404_NOT_FOUND,
                        detail="文件夹不存在"
                    )
                if current_folder.current_total_count >= current_folder.cap_count:
                    raise HTTPException(
                        status_code=status.HTTP_400_BAD_REQUEST,
                        detail="文件夹已达到容量上限"
                    )

            # 验证文件类型（扩展名 + magic bytes）
            file_head = await file.read(2048)
            await file.seek(0)
            is_valid, error_msg = validate_file_type(
                file.filename, file.content_type or "", file_head,
            )
            if not is_valid:
                results.append({
                    "file_name": file.filename,
                    "success": False,
                    "error": error_msg
                })
                failure_count += 1
                continue

            # 生成存储路径
            folder_path = get_folder_path(folder_id, db)
            project_path = os.path.join(get_project_storage_root(disk), f"project_{project_id}")
            if folder_path:
                project_path = os.path.join(project_path, folder_path)

            safe_filename = build_unique_filename(file.filename)
            full_path = os.path.join(project_path, safe_filename)

            ensure_writable_dir(project_path)

            # 流式保存
            file_size = await save_file_streaming(file, full_path)

            reserve_disk_space(disk, file_size)

            # 创建文档记录
            document = Document(
                title=os.path.splitext(file.filename)[0],
                project_id=project_id,
                folder_id=folder_id,
                template_id=template_id,
                description=description,
                file_name=file.filename,
                file_path=full_path,
                file_size=file_size,
                file_type=file.content_type or "application/octet-stream",
                created_by=user_id,
                status="draft",
                is_backed_up=0
            )

            db.add(document)
            db.flush()

            if template_id and parsed_field_values:
                for field_id, value in parsed_field_values.items():
                    db.add(DocumentFieldValue(
                        document_id=document.id,
                        field_id=int(field_id),
                        value=str(value) if value is not None else None
                    ))

            # 更新文件夹统计
            if folder_id:
                folder = db.query(Folder).filter(Folder.id == folder_id).first()
                if folder:
                    folder.current_total_count += 1

            db.commit()
            db.refresh(document)
            invalidate_statistics_cache()

            result_payload = {
                "file_name": file.filename,
                "success": True,
                "document_id": document.id,
                "file_size": file_size
            }

            if enable_backup:
                backup_result = backup_document(db, document)
                result_payload["backup_status"] = "success" if backup_result.get("success") else "failed"
                if not backup_result.get("success"):
                    result_payload["backup_error"] = backup_result.get("error")
                db.refresh(document)

            write_operation_log(
                db,
                operation="document_upload",
                current_user=current_user,
                project_id=document.project_id,
                resource_type="document",
                resource_id=document.id,
                resource_name=document.title,
                details={
                    "file_name": document.file_name,
                    "file_size": document.file_size,
                    "folder_id": document.folder_id,
                    "backup_status": result_payload.get("backup_status", "not_requested"),
                    "batch_upload": True,
                },
                status_code=status.HTTP_200_OK,
            )

            results.append(result_payload)
            success_count += 1

        except HTTPException as e:
            db.rollback()
            remove_file_quietly(full_path)
            results.append({
                "file_name": file.filename,
                "success": False,
                "error": e.detail
            })
            failure_count += 1
        except Exception as e:
            db.rollback()
            remove_file_quietly(full_path)
            logger.error(f"批量上传文件失败 [{file.filename}]: {str(e)}", exc_info=True)
            results.append({
                "file_name": file.filename,
                "success": False,
                "error": "文件上传失败，请稍后重试"
            })
            failure_count += 1

    return success({
        "total": len(files),
        "success_count": success_count,
        "failure_count": failure_count,
        "results": results,
        "message": f"批量上传完成：成功 {success_count}，失败 {failure_count}"
    })


# =====================================================
# 流式上传（大文件分片） API
# =====================================================

@router.post("/chunk/init")
async def init_chunked_upload(
    title: str = Form(...),
    project_id: int = Form(...),
    filename: str = Form(...),
    file_size: int = Form(...),
    total_chunks: int = Form(...),
    folder_id: Optional[int] = Form(None),
    content_type: Optional[str] = Form(None),
    template_id: Optional[int] = Form(None),
    description: Optional[str] = Form(None),
    field_values: Optional[str] = Form(None),
    enable_backup: bool = Form(False),
    current_user: dict = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """
    初始化分片上传

    返回上传ID，用于后续分片上传
    """
    user_id = current_user["user_id"]

    # 检查项目访问权限
    require_project_access(user_id, project_id, db, current_user)

    # 验证文件夹（如果指定）
    if folder_id:
        folder = db.query(Folder).filter(Folder.id == folder_id).first()
        if not folder:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="文件夹不存在"
            )
        if folder.project_id != project_id:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="文件夹不属于该项目"
            )
        if folder.current_total_count >= folder.cap_count:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="文件夹已达到容量上限"
            )

    # 验证文件类型
    is_valid, error_msg = validate_file_type(filename, content_type or "")
    if not is_valid:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=error_msg
        )

    # 检查文件大小限制（0 表示不限制）
    max_size = get_upload_size_limit_bytes()
    if total_chunks <= 0:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="分片数量必须大于 0"
        )
    if file_size < 0:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="文件大小无效"
        )
    if max_size is not None and file_size > max_size:
        raise HTTPException(
            status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
            detail=f"文件大小超过限制 ({settings.MAX_UPLOAD_SIZE_MB}MB)"
        )

    project = db.query(Project).filter(Project.id == project_id).first()
    if not project:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="项目不存在"
        )

    disk = db.query(StorageDisk).filter(StorageDisk.id == project.storage_disk_id).first()
    if not disk:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="存储硬盘未配置"
        )
    if disk.total_space and disk.free_space < file_size:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="存储空间不足"
        )

    # 生成上传ID
    upload_id = hashlib.md5(f"{user_id}_{project_id}_{filename}_{datetime.now().isoformat()}".encode()).hexdigest()

    # 创建临时目录
    temp_dir = os.path.join(get_chunk_temp_root(), "chunks", upload_id)
    ensure_writable_dir(temp_dir)

    # 保存上传元数据
    metadata = {
        "title": title,
        "project_id": project_id,
        "filename": filename,
        "content_type": content_type,
        "file_size": file_size,
        "total_chunks": total_chunks,
        "folder_id": folder_id,
        "template_id": template_id,
        "description": description,
        "field_values": field_values,
        "enable_backup": enable_backup,
        "user_id": user_id,
        "uploaded_chunks": []
    }

    save_bytes_atomic(
        json.dumps(metadata).encode("utf-8"),
        os.path.join(temp_dir, "metadata.json")
    )

    return success({
        "upload_id": upload_id,
        "chunk_size": settings.CHUNK_SIZE,
        "message": "分片上传已初始化"
    })


@router.post("/chunk/upload")
async def upload_chunk(
    upload_id: str = Form(...),
    chunk_index: int = Form(...),
    chunk: UploadFile = File(...),
    current_user: dict = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """
    上传单个分片
    """
    # 验证 upload_id 格式，防止路径遍历攻击
    validate_upload_id(upload_id)

    temp_dir = os.path.join(get_chunk_temp_root(), "chunks", upload_id)
    metadata_path = os.path.join(temp_dir, "metadata.json")

    if not os.path.exists(metadata_path):
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="上传会话不存在或已过期"
        )

    # 读取元数据
    with open(metadata_path, "r") as f:
        metadata = json.load(f)

    # 验证用户
    if metadata["user_id"] != current_user["user_id"]:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="无权访问此上传会话"
        )

    total_chunks = int(metadata.get("total_chunks") or 0)
    if chunk_index < 0 or chunk_index >= total_chunks:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="分片索引超出范围"
        )

    # 保存分片
    chunk_path = os.path.join(temp_dir, f"chunk_{chunk_index}")
    chunk_content = await chunk.read()
    expected_chunk_size = get_expected_chunk_size(
        int(metadata.get("file_size") or 0),
        total_chunks,
        chunk_index
    )
    actual_chunk_size = len(chunk_content)
    if expected_chunk_size == 0 and actual_chunk_size != 0:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="分片大小无效"
        )
    if expected_chunk_size > 0 and actual_chunk_size != expected_chunk_size:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"分片大小无效，期望 {expected_chunk_size} 字节，实际 {actual_chunk_size} 字节"
        )

    save_bytes_atomic(chunk_content, chunk_path)

    # 更新元数据
    if chunk_index not in metadata["uploaded_chunks"]:
        metadata["uploaded_chunks"].append(chunk_index)
        metadata["uploaded_chunks"].sort()

    save_bytes_atomic(
        json.dumps(metadata).encode("utf-8"),
        metadata_path
    )

    return success({
        "upload_id": upload_id,
        "chunk_index": chunk_index,
        "uploaded_chunks": len(metadata["uploaded_chunks"]),
        "total_chunks": metadata["total_chunks"],
        "message": f"分片 {chunk_index} 上传成功"
    })


@router.post("/chunk/complete")
async def complete_chunked_upload(
    upload_id: str = Form(...),
    current_user: dict = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """
    完成分片上传，合并文件
    """
    # 验证 upload_id 格式，防止路径遍历攻击
    validate_upload_id(upload_id)

    temp_dir = os.path.join(get_chunk_temp_root(), "chunks", upload_id)
    metadata_path = os.path.join(temp_dir, "metadata.json")

    if not os.path.exists(metadata_path):
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="上传会话不存在或已过期"
        )

    # 读取元数据
    with open(metadata_path, "r") as f:
        metadata = json.load(f)

    # 验证用户
    if metadata["user_id"] != current_user["user_id"]:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="无权访问此上传会话"
        )

    # 检查所有分片是否已上传
    if len(metadata["uploaded_chunks"]) != metadata["total_chunks"]:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"分片不完整：已上传 {len(metadata['uploaded_chunks'])}/{metadata['total_chunks']}"
        )

    # 获取项目信息
    project = db.query(Project).filter(Project.id == metadata["project_id"]).first()
    if not project:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="项目不存在"
        )

    disk = db.query(StorageDisk).filter(StorageDisk.id == project.storage_disk_id).first()
    if not disk:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="存储硬盘未配置"
        )

    folder_id = metadata.get("folder_id")
    if folder_id:
        folder = db.query(Folder).filter(Folder.id == folder_id).first()
        if not folder:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="文件夹不存在"
            )
        if folder.project_id != metadata["project_id"]:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="文件夹不属于该项目"
            )
        if folder.current_total_count >= folder.cap_count:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="文件夹已达到容量上限"
            )

    raw_field_values = metadata.get("field_values")
    parsed_field_values = None
    if metadata.get("template_id") and raw_field_values:
        try:
            parsed_field_values = json.loads(raw_field_values)
        except json.JSONDecodeError as exc:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="字段值JSON格式无效"
            ) from exc

    expected_size = int(metadata.get("file_size") or 0)
    if disk.total_space and expected_size and disk.free_space < expected_size:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="存储空间不足"
        )

    # 生成最终文件路径
    folder_path = get_folder_path(folder_id, db)
    project_path = os.path.join(get_project_storage_root(disk), f"project_{metadata['project_id']}")
    if folder_path:
        project_path = os.path.join(project_path, folder_path)

    safe_filename = build_unique_filename(metadata["filename"])
    final_path = os.path.join(project_path, safe_filename)

    ensure_writable_dir(project_path)
    temp_final_path = build_temp_path(final_path)

    try:
        total_size = 0
        with open(temp_final_path, "wb") as outfile:
            for i in range(metadata["total_chunks"]):
                chunk_path = os.path.join(temp_dir, f"chunk_{i}")
                if not os.path.exists(chunk_path):
                    raise HTTPException(
                        status_code=status.HTTP_400_BAD_REQUEST,
                        detail=f"缺少分片文件: {i}"
                    )
                expected_chunk_size = get_expected_chunk_size(expected_size, metadata["total_chunks"], i)
                actual_chunk_size = os.path.getsize(chunk_path)
                if expected_chunk_size != actual_chunk_size:
                    raise HTTPException(
                        status_code=status.HTTP_400_BAD_REQUEST,
                        detail=f"分片 {i} 大小异常，期望 {expected_chunk_size} 字节，实际 {actual_chunk_size} 字节"
                    )
                with open(chunk_path, "rb") as infile:
                    content = infile.read()
                    outfile.write(content)
                    total_size += len(content)

        if expected_size and total_size != expected_size:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="合并后的文件大小与初始化信息不一致"
            )

        # 合并完成后，用 magic bytes 验证实际文件内容
        with open(temp_final_path, "rb") as check_f:
            file_head = check_f.read(2048)
        is_valid, error_msg = validate_file_type(
            metadata["filename"],
            metadata.get("content_type") or "",
            file_head,
        )
        if not is_valid:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=error_msg,
            )

        os.replace(temp_final_path, final_path)

        reserve_disk_space(disk, total_size)

        document = Document(
            title=metadata["title"],
            project_id=metadata["project_id"],
            folder_id=folder_id,
            template_id=metadata.get("template_id"),
            description=metadata.get("description"),
            file_name=metadata["filename"],
            file_path=final_path,
            file_size=total_size,
            file_type=metadata.get("content_type") or "application/octet-stream",
            created_by=metadata["user_id"],
            status="draft",
            is_backed_up=0
        )

        db.add(document)
        db.flush()

        if parsed_field_values:
            for field_id, value in parsed_field_values.items():
                db.add(DocumentFieldValue(
                    document_id=document.id,
                    field_id=int(field_id),
                    value=str(value) if value is not None else None
                ))

        if folder_id:
            folder = db.query(Folder).filter(Folder.id == folder_id).first()
            if folder:
                folder.current_total_count += 1

        db.commit()
        db.refresh(document)
        invalidate_statistics_cache()
    except HTTPException:
        db.rollback()
        remove_file_quietly(temp_final_path)
        remove_file_quietly(final_path)
        raise
    except Exception as exc:
        db.rollback()
        remove_file_quietly(temp_final_path)
        remove_file_quietly(final_path)
        logger.error(f"分片合并失败: {str(exc)}", exc_info=True)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="文件合并失败，请稍后重试"
        ) from exc

    backup_status = "not_requested"
    backup_message = None
    if metadata.get("enable_backup"):
        backup_result = backup_document(db, document)
        backup_status = "success" if backup_result.get("success") else "failed"
        backup_message = backup_result.get("error")
        db.refresh(document)

    write_operation_log(
        db,
        operation="document_upload",
        current_user=current_user,
        project_id=document.project_id,
        resource_type="document",
        resource_id=document.id,
        resource_name=document.title,
        details={
            "file_name": document.file_name,
            "file_size": document.file_size,
            "folder_id": document.folder_id,
            "backup_status": backup_status,
            "chunked_upload": True,
        },
        status_code=status.HTTP_200_OK,
    )

    # 清理临时文件
    shutil.rmtree(temp_dir, ignore_errors=True)

    response_payload = {
        "id": document.id,
        "title": document.title,
        "file_name": document.file_name,
        "file_size": document.file_size,
        "project_id": document.project_id,
        "folder_id": document.folder_id,
        "status": document.status,
        "message": "分片上传完成，文档已创建"
    }
    if metadata.get("enable_backup"):
        response_payload["backup_status"] = backup_status
        response_payload["backup_message"] = backup_message

    return success(response_payload)

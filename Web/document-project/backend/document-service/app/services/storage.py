"""
存储服务：硬盘管理、路径生成
"""
import os
from datetime import datetime
from typing import Optional, Tuple
from sqlalchemy.orm import Session

from app.models import StorageDisk, Project, Document
from app.config import settings


def update_disk_usage(db: Session, disk_id: int, delta_bytes: int) -> StorageDisk:
    """
    更新硬盘空间使用量

    Args:
        db: 数据库会话
        disk_id: 硬盘ID
        delta_bytes: 变化字节数（正数表示增加，负数表示减少）

    Returns:
        StorageDisk: 更新后的硬盘对象

    Raises:
        ValueError: 硬盘不存在或空间不足
    """
    disk = db.query(StorageDisk).filter(StorageDisk.id == disk_id).first()
    if not disk:
        raise ValueError(f"硬盘 ID {disk_id} 不存在")

    new_used_space = disk.used_space + delta_bytes

    # 检查空间是否足够
    if new_used_space < 0:
        new_used_space = 0  # 防止负数
    elif new_used_space > disk.total_space:
        raise ValueError(f"硬盘空间不足：需要 {delta_bytes} 字节，剩余 {disk.free_space} 字节")

    disk.used_space = new_used_space
    db.commit()
    db.refresh(disk)

    return disk


def get_storage_path(
    db: Session,
    project_id: int,
    filename: str,
    create_dir: bool = True
) -> Tuple[str, str]:
    """
    生成文件存储路径

    路径格式：{mount_path}/projects/{project_id}/{year}/{month}/{day}/{timestamp}_{filename}

    Args:
        db: 数据库会话
        project_id: 项目ID
        filename: 原始文件名
        create_dir: 是否创建目录

    Returns:
        Tuple[str, str]: (完整路径, 相对路径)

    Raises:
        ValueError: 项目不存在或硬盘未配置
    """
    # 获取项目
    project = db.query(Project).filter(Project.id == project_id).first()
    if not project:
        raise ValueError(f"项目 ID {project_id} 不存在")

    # 获取硬盘
    disk = db.query(StorageDisk).filter(StorageDisk.id == project.storage_disk_id).first()
    if not disk:
        raise ValueError(f"项目 ID {project_id} 的硬盘配置不存在")

    # 生成路径
    now = datetime.now()
    date_path = now.strftime("%Y/%m/%d")
    timestamp = now.strftime("%Y%m%d%H%M%S")

    # 清理文件名，移除不安全字符
    safe_filename = "".join(c for c in filename if c.isalnum() or c in "._-")
    if not safe_filename:
        safe_filename = f"file_{timestamp}"

    new_filename = f"{timestamp}_{safe_filename}"

    # 完整路径
    full_path = os.path.join(
        disk.mount_path,
        "projects",
        str(project_id),
        date_path,
        new_filename
    )

    # 相对路径（用于数据库存储）
    relative_path = f"projects/{project_id}/{date_path}/{new_filename}"

    # 创建目录
    if create_dir:
        dir_path = os.path.dirname(full_path)
        try:
            os.makedirs(dir_path, exist_ok=True)
        except OSError:
            # 挂载目录不可写时，回退到配置的UPLOAD_DIR，避免上传直接失败
            fallback_full_path = os.path.join(
                settings.UPLOAD_DIR,
                "projects",
                str(project_id),
                date_path,
                new_filename
            )
            fallback_dir_path = os.path.dirname(fallback_full_path)
            try:
                os.makedirs(fallback_dir_path, exist_ok=True)
                full_path = fallback_full_path
            except OSError as e:
                raise ValueError(f"无法创建存储目录: {str(e)}")

    return full_path, relative_path


def get_disk_for_new_project(db: Session) -> Optional[StorageDisk]:
    """
    为新项目选择最佳硬盘

    选择策略：选择剩余空间最大的活跃硬盘

    Args:
        db: 数据库会话

    Returns:
        Optional[StorageDisk]: 最佳硬盘，如果没有可用硬盘返回 None
    """
    disk = db.query(StorageDisk).filter(
        StorageDisk.is_active == True,
        StorageDisk.total_space > StorageDisk.used_space
    ).order_by(
        (StorageDisk.total_space - StorageDisk.used_space).desc()
    ).first()

    return disk


def calculate_project_storage(db: Session, project_id: int) -> int:
    """
    计算项目的存储使用量

    Args:
        db: 数据库会话
        project_id: 项目ID

    Returns:
        int: 存储使用量（字节）
    """
    total_size = db.query(Document).filter(
        Document.project_id == project_id
    ).with_entities(
        Document.file_size
    ).all()

    return sum(doc.file_size or 0 for doc in total_size)


def recalculate_disk_usage(db: Session, disk_id: int) -> StorageDisk:
    """
    重新计算硬盘使用量（基于实际文档统计）

    Args:
        db: 数据库会话
        disk_id: 硬盘ID

    Returns:
        StorageDisk: 更新后的硬盘对象
    """
    disk = db.query(StorageDisk).filter(StorageDisk.id == disk_id).first()
    if not disk:
        raise ValueError(f"硬盘 ID {disk_id} 不存在")

    # 获取该硬盘上所有项目
    project_ids = db.query(Project.id).filter(
        Project.storage_disk_id == disk_id
    ).all()
    project_ids = [p[0] for p in project_ids]

    if not project_ids:
        disk.used_space = 0
    else:
        # 计算所有项目的存储使用量
        total_size = db.query(Document).filter(
            Document.project_id.in_(project_ids)
        ).with_entities(
            Document.file_size
        ).all()
        disk.used_space = sum(doc.file_size or 0 for doc in total_size)

    db.commit()
    db.refresh(disk)

    return disk


def check_disk_available(db: Session, disk_id: int, required_space: int) -> bool:
    """
    检查硬盘是否有足够空间

    Args:
        db: 数据库会话
        disk_id: 硬盘ID
        required_space: 需要的空间（字节）

    Returns:
        bool: 是否有足够空间
    """
    disk = db.query(StorageDisk).filter(
        StorageDisk.id == disk_id,
        StorageDisk.is_active == True
    ).first()

    if not disk:
        return False

    return disk.free_space >= required_space


def get_disk_usage_warning(db: Session, threshold: float = 80.0) -> list:
    """
    获取使用率超过阈值的硬盘列表

    Args:
        db: 数据库会话
        threshold: 使用率阈值（百分比）

    Returns:
        list: 警告硬盘列表
    """
    disks = db.query(StorageDisk).filter(
        StorageDisk.is_active == True
    ).all()

    warning_disks = []
    for disk in disks:
        if disk.usage_percentage >= threshold:
            warning_disks.append({
                "id": disk.id,
                "name": disk.name,
                "usage_percentage": disk.usage_percentage,
                "free_space": disk.free_space,
                "total_space": disk.total_space
            })

    return warning_disks

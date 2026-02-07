"""
数据流和日志流 API 路由
Monitor-webAPI v3.0 - stdout/stderr 捕获功能
"""
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from datetime import datetime
from typing import List, Optional
import json

from app.api.deps import get_db, get_current_user
from app.schemas.stream import (
    DataStreamCreate,
    DataStreamResponse,
    LogStreamCreate,
    StreamListResponse,
    StreamStats
)
from app.core.security import get_current_user as user_getter

router = APIRouter(prefix="/api/v1/streams", tags=["streams"])


@router.post("/data", response_model=DataStreamResponse)
async def receive_data_stream(
    device_id: str,
    process_name: str,
    content: str,
    captured_at: str,
    db: Session = Depends(get_db),
    current_user: dict = Depends(user_getter)
):
    """
    接收数据流（stdout）

    上报 Monitor-agent 捕获的 stdout 数据流（业务数据）
    """
    try:
        # 解析原始 JSON
        try:
            data_json = json.loads(content)
        except json.JSONDecodeError:
            # 非JSON格式，记录警告并存储
            pass

        # 创建记录
        from app.models.stream import DataStream

        record = DataStream(
            device_id=device_id,
            device_short_id=device_id[:8],  # 短ID（前8位）
            process_name=process_name,
            stream_type="stdout",
            raw_content=content,
            captured_at=datetime.fromisoformat(captured_at.replace('Z', '+00:00')),
            received_at=datetime.utcnow()
        )

        # 解析并创建索引字段
        if isinstance(data_json, dict):
            if "timestamp" in data_json:
                # 转换为 Unix 毫秒时间戳
                try:
                    dt = datetime.fromisoformat(data_json["timestamp"].replace('Z', '+00:00'))
                    record.data_timestamp = int(dt.timestamp() * 1000)
                except:
                    pass

            if "sequence" in data_json:
                record.sequence = data_json["sequence"]

            if "data" in data_json and isinstance(data_json["data"], dict):
                record.sensor_id = data_json["data"].get("sensor_id")

        # 存储到数据库
        db.add(record)
        db.commit()

        # 实时推送到前端（如果需要，可以在这里集成WebSocket）
        # await websocket_manager.broadcast(...)

        return DataStreamResponse(
            id=record.id,
            stored=True
        )

    except Exception as e:
        raise HTTPException(status_code=500, detail=f"接收数据流失败: {str(e)}")


@router.post("/logs", response_model=LogStreamCreate)
async def receive_log_stream(
    device_id: str,
    process_name: str,
    content: str,
    captured_at: str,
    db: Session = Depends(get_db),
    current_user: dict = Depends(user_getter)
):
    """
    掳收日志流（stderr）

    上报 Monitor-agent 捕获的 stderr 日志流（日志信息）
    """
    try:
        # 解析原始 JSON
        log_json = None
        is_json = False
        try:
            log_json = json.loads(content)
            is_json = True
        except json.JSONDecodeError:
            # 文本格式日志（兼容旧版本）
            pass

        # 创建记录
        from app.models.stream import LogStream

        record = LogStream(
            device_id=device_id,
            device_short_id=device_id[:8],
            process_name=process_name,
            stream_type="stderr",
            raw_content=content,
            captured_at=datetime.fromisoformat(captured_at.replace('Z', '+00:00')),
            received_at=datetime.utcnow()
        )

        # 解析并创建索引字段
        if is_json and log_json:
            if "level" in log_json:
                level = log_json["level"].upper()
                if level in ["DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"]:
                    record.log_level = level
                else:
                    record.log_level = "UNKNOWN"

            if "message" in log_json:
                record.log_message = log_json["message"][:1024]

            if "timestamp" in log_json:
                try:
                    dt = datetime.fromisoformat(log_json["timestamp"].replace('Z', '+00:00'))
                    record.log_timestamp = int(dt.timestamp() * 1000)
                except:
                    pass

        # 存储到数据库
        db.add(record)
        db.commit()

        # 实时推送到前端（如果需要）
        # await websocket_manager.broadcast(...)

        return LogStreamCreate(
            id=record.id,
            stored=True
        )

    except Exception as e:
        raise HTTPException(status_code=500, detail=f"接收日志流失败: {str(e)}")


@router.get("/data", response_model=StreamListResponse)
async def get_data_streams(
    device_id: Optional[str] = None,
    process_name: Optional[str] = None,
    sensor_id: Optional[str] = None,
    start_time: Optional[str] = None,
    end_time: Optional[str] = None,
    limit: int = 100,
    offset: int = 0,
    db: Session = Session = Depends(get_db),
    current_user: dict = Depends(user_getter)
):
    """
    查询历史数据流

    分页返回数据流记录，支持多种过滤条件
    """
    try:
        from app.models.stream import DataStream
        from sqlalchemy import func

        # 构建查询
        query = db.query(DataStream)

        # 应用过滤条件
        if device_id:
            query = query.filter(DataStream.device_id == device_id)

        if process_name:
            query = query.filter(DataStream.process_name == process_name)

        if sensor_id:
            query = query.filter(DataStream.sensor_id == sensor_id)

        if start_time:
            start_dt = datetime.fromisoformat(start_time.replace('Z', '+00:00'))
            query = query.filter(DataStream.captured_at >= start_dt)

        if end_time:
            end_dt = datetime.fromisoformat(end_time.replace('Z', '+00:00'))
            query = query.filter(DataStream.captured_at <= end_dt)

        # 计算总数
        total = query.count()

        # 分页
        query = query.order_by(DataStream.captured_at.desc())
        query = query.offset(offset).limit(limit)

        # 查询数据
        items = query.all()

        return StreamListResponse(
            total=total,
            items=[
                {
                    "id": item.id,
                    "device_id": item.device_id,
                    "device_short_id": item.device_short_id,
                    "process_name": item.process_name,
                    "raw_content": item.raw_content,
                    "captured_at": item.captured_at.isoformat() if item.captured_at else None
                }
                for item in items
            ]
        )

    except Exception as e:
        raise HTTPException(status_code=500, detail=f"查询数据流失败: {str(e)}")


@router.get("/logs", response_model=StreamListResponse)
async def get_log_streams(
    device_id: Optional[str] = None,
    process_name: Optional[str] = None,
    log_level: Optional[str] = None,
    start_time: Optional[str] = None,
    end_time: Optional[str] = None,
    keyword: Optional[str] = None,
    limit: int = 100,
    offset: int = 0,
    db: Session = Session = Depends(get_db),
    current_user: dict = Depends(user_getter)
):
    """
    查询历史日志流

    分页返回日志流记录，支持多种过滤条件
    """
    try:
        from app.models.stream import LogStream
        from sqlalchemy import or_

        # 构建查询
        query = db.query(LogStream)

        # 应用过滤条件
        if device_id:
            query = query.filter(LogStream.device_id == device_id)

        if process_name:
            query = query.filter(LogStream.process_name == process_name)

        if log_level:
            query = query.filter(LogStream.log_level == log_level.upper())

        if start_time:
            start_dt = datetime.fromisoformat(start_time.replace('Z', '+00:00'))
            query = query.filter(LogStream.captured_at >= start_dt)

        if end_time:
            end_dt = datetime.fromisoformat(end_time.replace('Z', '+00:00'))
            query = query.filter(LogStream.captured_at <= end_dt)

        # 关键词搜索（搜索 log_message 字段）
        if keyword:
            query = query.filter(LogStream.log_message.like(f"%{keyword}%"))

        # 计算总数
        total = query.count()

        # 分页
        query = query.order_by(LogStream.captured_at.desc())
        query = query.offset(offset).limit(limit)

        # 查询数据
        items = query.all()

        return StreamListResponse(
            total=total,
            items=[
                {
                    "id": item.id,
                    "device_id": item.device_id,
                    "device_short_id": item.device_short_id,
                    "process_name": item.process_name,
                    "log_level": item.log_level,
                    "log_message": item.log_message,
                    "raw_content": item.raw_content,
                    "captured_at": item.captured_at.isoformat() if item.captured_at else None
                }
                for item in items
            ]
        )

    except Exception as e:
        raise HTTPException(status_code=500, detail=f"查询日志流失败: {str(e)}")


@router.get("/stats")
async def get_stream_stats(
    db: Session = Depends(get_db),
    current_user: dict = Depends(user_getter)
):
    """
    获取数据流和日志流的统计信息

    返回：
    - data_streams 统计（总记录数、设备数、进程数、时间范围）
    - log_streams 统计
    - 存储大小
    """
    try:
        from app.models.stream import DataStream, LogStream
        from sqlalchemy import func

        # 数据流统计
        data_stats = db.query(
            func.count(DataStream.id).label('total_records'),
            func.count(func.distinct(DataStream.device_id)).label('device_count'),
            func.count(func.distinct(DataStream.process_name)).label('process_count'),
            func.min(DataStream.captured_at).label('earliest_capture'),
            func.max(DataStream.captured_at).label('latest_capture')
        ).first()

        # 日志流统计
        log_stats = db.query(
            func.count(LogStream.id).label('total_records'),
            func.count(func.distinct(LogStream.device_id)).label('device_count'),
            func.count(func.distinct(LogStream.process_name)).label('process_count'),
            func.min(LogStream.captured_at).label('earliest_capture'),
            func.max(LogStream.captured_at).label('latest_capture')
        ).first()

        # 获取表大小
        def get_table_size(table_name: str) -> int:
            try:
                db.execute(f"SELECT ROUND(SUM(data_length + index_length) / 1024 / 1024, 2) AS size_mb "
                         f"FROM information_schema.tables "
                         f"WHERE table_schema = 'monitor_webapi' AND table_name = '{table_name}'")
                result = db.execute(text(query).execution_options)
                size = result.fetchone()
                return size[0] if size else 0
            except:
                return 0

        data_size_mb = get_table_size("data_streams")
        log_size_mb = get_table_size("log_streams")

        return {
            "data_streams": {
                "total_records": data_stats.total_records if data_stats else 0,
                "device_count": data_stats.device_count if data_stats else 0,
                "process_count": data_stats.process_count if data_stats else 0,
                "earliest_capture": data_stats.earliest_capture.isoformat() if data_stats and data_stats.earliest_capture else None,
                "latest_capture": data_stats.latest_capture.isoformat() if data_stats and data_stats.latest_capture else None,
                "storage_size_mb": data_size_mb
            },
            "log_streams": {
                "total_records": log_stats.total_records if log_stats else 0,
                "device_count": log_stats.device_count if log_stats else 0,
                "process_count": log_stats.process_count if log_stats else 0,
                "earliest_capture": log_stats.earliest_capture.isoformat() if log_stats and log_stats.earliest_capture else None,
                "latest_capture": log_stats.latest_capture.isoformat() if log_stats and log_stats.latest_capture else None,
                "storage_size_mb": log_size_mb
            }
        }

    except Exception as e:
        raise HTTPException(status_code=500, detail=f"获取统计信息失败: {str(e)}")


@router.post("/data/batch")
async def batch_insert_data_stream(
    device_id: str,
    process_name: str,
    items: List[dict],
    db: Session = Depends(get_db),
    current_user: dict = Depends(user_getter)
):
    """
    批量插入数据流（性能优化）

    批量插入数据流记录，提高性能
    """
    try:
        from app.models.stream import DataStream
        from datetime import datetime

        records = []
        for item in items:
            try:
                # 解析数据
                data_json = json.loads(item.get("content", "{}"))

                record = DataStream(
                    device_id=device_id,
                    device_short_id=device_id[:8],
                    process_name=process_name,
                    stream_type="stdout",
                    raw_content=item.get("content", ""),
                    captured_at=datetime.fromisoformat(item.get("captured_at", "").replace('Z', '+00:00')),
                    received_at=datetime.utcnow()
                )

                # 解析索引字段
                if "timestamp" in data_json:
                    dt = datetime.fromisoformat(data_json["timestamp"].replace('Z', '+00:00'))
                    record.data_timestamp = int(dt.timestamp() * 1000)

                if "sequence" in data_json:
                    record.sequence = data_json["sequence"]

                if "data" in data_json and isinstance(data_json["data"], dict):
                    record.sensor_id = data_json["data"].get("sensor_id")

                records.append(record)

            except json.JSONDecodeError:
                # 跳过无效数据
                continue

        if records:
            # 批量插入
            db.bulk_save_objects(records)
            db.commit()

            return {
                "code": 0,
                "message": f"success, inserted {len(records)} records",
                "data": {
                    "inserted": len(records),
                    "total": len(records)
                }
            }
        else:
            return {
                "code": 0,
                "message": "success, no valid records to insert",
                "data": {
                    "inserted": 0,
                    "total": 0
                }
            }

    except Exception as e:
        raise HTTPException(status_code=500, detail=f"批量插入失败: {str(e)}")

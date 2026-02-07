"""
数据采集相关API
"""
import json
from datetime import datetime, timedelta
from typing import Optional, List
from fastapi import APIRouter, Depends, HTTPException, status, Query
from sqlalchemy.orm import Session
from sqlalchemy import desc, and_, func as sql_func

from app.database import get_db
from app.models.data import DeviceData, DeviceDataStats
from app.models.device import Device
from app.models.user import User
from app.schemas.data import (
    DeviceDataCreate, DeviceDataBatchCreate, DeviceDataResponse,
    DeviceDataQuery, DeviceDataStatsResponse,
    DataAggregationRequest, DataDeleteRequest
)
from app.api.deps import get_current_active_user, require_admin

router = APIRouter(prefix="/data", tags=["数据采集"])


# ==================== 数据上报 ====================

@router.post("/report", response_model=DeviceDataResponse, summary="上报单条设备数据")
async def report_device_data(
    data_in: DeviceDataCreate,
    db: Session = Depends(get_db)
):
    """
    上报单条设备数据

    用于Monitor进程上报设备采集的数据
    """
    # 验证设备存在
    device = db.query(Device).filter(Device.device_id == data_in.device_id).first()
    if not device:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="设备不存在"
        )

    # 创建数据记录
    new_data = DeviceData(
        device_id=data_in.device_id,
        data_type=data_in.data_type,
        metric_name=data_in.metric_name,
        metric_value=json.dumps(data_in.metric_value) if not isinstance(data_in.metric_value, str) else data_in.metric_value,
        unit=data_in.unit,
        timestamp=data_in.timestamp,
        is_compressed=1 if data_in.is_compressed else 0,
        tags=json.dumps(data_in.tags) if data_in.tags else None,
        meta_info=json.dumps(data_in.meta_info) if data_in.meta_info else None
    )

    db.add(new_data)
    db.commit()
    db.refresh(new_data)

    return new_data


@router.post("/report/batch", summary="批量上报设备数据")
async def report_device_data_batch(
    data_in: DeviceDataBatchCreate,
    db: Session = Depends(get_db)
):
    """
    批量上报设备数据

    用于Monitor进程批量上报数据
    """
    # 验证设备存在
    device = db.query(Device).filter(Device.device_id == data_in.device_id).first()
    if not device:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="设备不存在"
        )

    # 批量创建数据记录
    data_records = []
    for item in data_in.data:
        new_data = DeviceData(
            device_id=data_in.device_id,
            data_type=item.data_type,
            metric_name=item.metric_name,
            metric_value=json.dumps(item.metric_value) if not isinstance(item.metric_value, str) else item.metric_value,
            unit=item.unit,
            timestamp=item.timestamp,
            is_compressed=1 if item.is_compressed else 0,
            tags=json.dumps(item.tags) if item.tags else None,
            meta_info=json.dumps(item.meta_info) if item.meta_info else None
        )
        data_records.append(new_data)

    db.bulk_save_objects(data_records)
    db.commit()

    return {
        "message": f"成功上报 {len(data_records)} 条数据",
        "count": len(data_records)
    }


# ==================== 数据查询 ====================

@router.get("/{device_id}", summary="查询设备数据")
async def query_device_data(
    device_id: str,
    data_type: Optional[str] = Query(None, description="数据类型"),
    metric_name: Optional[str] = Query(None, description="指标名称"),
    start_time: Optional[datetime] = Query(None, description="开始时间"),
    end_time: Optional[datetime] = Query(None, description="结束时间"),
    limit: int = Query(100, ge=1, le=10000, description="限制数量"),
    offset: int = Query(0, ge=0, description="偏移量"),
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db)
):
    """
    查询设备数据

    支持按时间范围、数据类型、指标名称筛选
    """
    # 验证设备存在
    device = db.query(Device).filter(Device.device_id == device_id).first()
    if not device:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="设备不存在"
        )

    # 构建查询
    query = db.query(DeviceData).filter(DeviceData.device_id == device_id)

    if data_type:
        query = query.filter(DeviceData.data_type == data_type)

    if metric_name:
        query = query.filter(DeviceData.metric_name == metric_name)

    if start_time:
        query = query.filter(DeviceData.timestamp >= start_time)

    if end_time:
        query = query.filter(DeviceData.timestamp <= end_time)

    # 按时间倒序排列
    query = query.order_by(desc(DeviceData.timestamp))

    # 分页
    data_list = query.offset(offset).limit(limit).all()

    # 手动构建响应以避免metadata属性冲突
    result = []
    for data in data_list:
        result.append({
            "id": data.id,
            "device_id": data.device_id,
            "data_type": data.data_type,
            "metric_name": data.metric_name,
            "metric_value": data.metric_value,
            "unit": data.unit,
            "timestamp": data.timestamp.isoformat() if data.timestamp else None,
            "collected_at": data.collected_at.isoformat() if data.collected_at else None,
            "is_compressed": bool(data.is_compressed),
            "tags": data.tags,
            "meta_info": data.meta_info,
            "created_at": data.created_at.isoformat() if data.created_at else None
        })

    return result


@router.get("/{device_id}/latest", summary="获取最新数据")
async def get_latest_data(
    device_id: str,
    data_type: Optional[str] = Query(None, description="数据类型"),
    limit: int = Query(100, ge=1, le=1000, description="限制数量"),
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db)
):
    """
    获取设备最新数据
    """
    # 验证设备存在
    device = db.query(Device).filter(Device.device_id == device_id).first()
    if not device:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="设备不存在"
        )

    # 构建查询
    query = db.query(DeviceData).filter(DeviceData.device_id == device_id)

    if data_type:
        query = query.filter(DeviceData.data_type == data_type)

    # 按时间倒序排列，获取最新数据
    query = query.order_by(desc(DeviceData.timestamp))
    data_list = query.limit(limit).all()

    # 手动构建响应以避免metadata属性冲突
    result = []
    for data in data_list:
        result.append({
            "id": data.id,
            "device_id": data.device_id,
            "data_type": data.data_type,
            "metric_name": data.metric_name,
            "metric_value": data.metric_value,
            "unit": data.unit,
            "timestamp": data.timestamp.isoformat() if data.timestamp else None,
            "collected_at": data.collected_at.isoformat() if data.collected_at else None,
            "is_compressed": bool(data.is_compressed),
            "tags": data.tags,
            "meta_info": data.meta_info,
            "created_at": data.created_at.isoformat() if data.created_at else None
        })

    return result


# ==================== 数据统计 ====================

@router.get("/{device_id}/stats", response_model=List[DeviceDataStatsResponse], summary="获取数据统计")
async def get_data_stats(
    device_id: str,
    data_type: Optional[str] = Query(None, description="数据类型"),
    metric_name: Optional[str] = Query(None, description="指标名称"),
    time_period: Optional[str] = Query(None, pattern="^(minute|hour|day|week|month)$", description="时间周期"),
    limit: int = Query(100, ge=1, le=1000),
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db)
):
    """
    获取设备数据统计

    返回预聚合的统计数据
    """
    # 验证设备存在
    device = db.query(Device).filter(Device.device_id == device_id).first()
    if not device:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="设备不存在"
        )

    # 构建查询
    query = db.query(DeviceDataStats).filter(DeviceDataStats.device_id == device_id)

    if data_type:
        query = query.filter(DeviceDataStats.data_type == data_type)

    if metric_name:
        query = query.filter(DeviceDataStats.metric_name == metric_name)

    if time_period:
        query = query.filter(DeviceDataStats.time_period == time_period)

    # 按周期倒序排列
    query = query.order_by(desc(DeviceDataStats.period_start))
    stats_list = query.limit(limit).all()

    return stats_list


@router.post("/{device_id}/aggregate", summary="聚合数据")
async def aggregate_data(
    device_id: str,
    agg_in: DataAggregationRequest,
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db)
):
    """
    聚合设备数据

    对指定时间范围的数据进行聚合计算
    """
    # 验证设备存在
    device = db.query(Device).filter(Device.device_id == device_id).first()
    if not device:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="设备不存在"
        )

    # 查询原始数据
    query = db.query(DeviceData).filter(
        and_(
            DeviceData.device_id == device_id,
            DeviceData.data_type == agg_in.data_type,
            DeviceData.metric_name == agg_in.metric_name,
            DeviceData.timestamp >= agg_in.start_time,
            DeviceData.timestamp <= agg_in.end_time
        )
    )

    data_list = query.all()

    if not data_list:
        return {
            "message": "没有找到符合条件的数据",
            "count": 0,
            "results": {}
        }

    # 尝试将metric_value转换为数值进行计算
    numeric_values = []
    for data in data_list:
        try:
            val = float(data.metric_value)
            numeric_values.append(val)
        except (ValueError, TypeError):
            pass

    results = {
        "total_count": len(data_list),
        "numeric_count": len(numeric_values),
        "aggregations": {}
    }

    if numeric_values:
        if "avg" in agg_in.aggregations:
            results["aggregations"]["avg"] = sum(numeric_values) / len(numeric_values)
        if "min" in agg_in.aggregations:
            results["aggregations"]["min"] = min(numeric_values)
        if "max" in agg_in.aggregations:
            results["aggregations"]["max"] = max(numeric_values)
        if "sum" in agg_in.aggregations:
            results["aggregations"]["sum"] = sum(numeric_values)
        if "count" in agg_in.aggregations:
            results["aggregations"]["count"] = len(numeric_values)

    return results


# ==================== 数据管理 ====================

@router.delete("/{device_id}", summary="删除设备数据")
async def delete_device_data(
    device_id: str,
    before_date: datetime = Query(..., description="删除此日期之前的数据"),
    data_type: Optional[str] = Query(None, description="数据类型筛选"),
    current_user: User = Depends(require_admin),
    db: Session = Depends(get_db)
):
    """
    删除设备数据

    需要管理员权限
    """
    # 验证设备存在
    device = db.query(Device).filter(Device.device_id == device_id).first()
    if not device:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="设备不存在"
        )

    # 构建删除查询
    query = db.query(DeviceData).filter(
        and_(
            DeviceData.device_id == device_id,
            DeviceData.timestamp < before_date
        )
    )

    if data_type:
        query = query.filter(DeviceData.data_type == data_type)

    # 执行删除
    count = query.count()
    query.delete()
    db.commit()

    return {
        "message": f"成功删除 {count} 条数据",
        "deleted_count": count
    }


@router.get("/{device_id}/metrics", summary="获取可用的指标列表")
async def get_available_metrics(
    device_id: str,
    data_type: Optional[str] = Query(None, description="数据类型筛选"),
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db)
):
    """
    获取设备可用的指标列表

    返回该设备上报过的所有指标名称
    """
    # 验证设备存在
    device = db.query(Device).filter(Device.device_id == device_id).first()
    if not device:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="设备不存在"
        )

    # 查询不同的指标
    query = db.query(
        DeviceData.data_type,
        DeviceData.metric_name,
        DeviceData.unit
    ).filter(DeviceData.device_id == device_id)

    if data_type:
        query = query.filter(DeviceData.data_type == data_type)

    # 去重
    query = query.distinct()

    metrics = query.all()

    return {
        "device_id": device_id,
        "metrics": [
            {
                "data_type": m.data_type,
                "metric_name": m.metric_name,
                "unit": m.unit
            }
            for m in metrics
        ]
    }

"""
告警系统相关API
"""
import json
import hashlib
from datetime import datetime, timedelta
from typing import Optional, List
from fastapi import APIRouter, Depends, HTTPException, status, Query
from sqlalchemy.orm import Session
from sqlalchemy import desc, and_, or_, func as sql_func

from app.database import get_db
from app.models.alert import AlertRule, AlertRecord, AlertDedup, NotificationRecord
from app.models.user import User
from app.schemas.alert import (
    AlertRuleCreate, AlertRuleUpdate, AlertRuleResponse,
    AlertRecordCreate, AlertRecordResponse,
    AlertAckRequest, AlertResolveRequest,
    NotificationRecordResponse, AlertStatsResponse
)
from app.api.deps import get_current_active_user, require_admin

router = APIRouter(prefix="/alerts", tags=["告警系统"])


# ==================== 告警规则管理 ====================

@router.post("/rules", response_model=AlertRuleResponse, summary="创建告警规则")
async def create_alert_rule(
    rule_in: AlertRuleCreate,
    current_user: User = Depends(require_admin),
    db: Session = Depends(get_db)
):
    """
    创建告警规则

    需要管理员权限
    """
    # 检查规则名称是否已存在
    existing = db.query(AlertRule).filter(
        AlertRule.name == rule_in.name,
        AlertRule.deleted_at == None
    ).first()

    if existing:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="规则名称已存在"
        )

    # 创建规则
    new_rule = AlertRule(
        name=rule_in.name,
        description=rule_in.description,
        rule_type=rule_in.rule_type,
        source_type=rule_in.source_type,
        source_filter=json.dumps(rule_in.source_filter) if rule_in.source_filter else None,
        condition_type=rule_in.condition_type,
        threshold_value=rule_in.threshold_value,
        threshold_range=json.dumps(rule_in.threshold_range) if rule_in.threshold_range else None,
        time_window=rule_in.time_window,
        aggregation=rule_in.aggregation,
        severity=rule_in.severity,
        enabled=1 if rule_in.enabled else 0,
        silence_duration=rule_in.silence_duration,
        max_notifications_per_hour=rule_in.max_notifications_per_hour,
        notification_channels=json.dumps(rule_in.notification_channels) if rule_in.notification_channels else None,
        expression=rule_in.expression,
        created_by=current_user.id,
        updated_by=current_user.id
    )

    db.add(new_rule)
    db.commit()
    db.refresh(new_rule)

    return new_rule


@router.get("/rules", response_model=List[AlertRuleResponse], summary="获取告警规则列表")
async def list_alert_rules(
    enabled_only: bool = Query(False, description="仅显示启用的规则"),
    severity: Optional[str] = Query(None, description="按严重程度筛选"),
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db)
):
    """
    获取告警规则列表

    支持按启用状态和严重程度筛选
    """
    query = db.query(AlertRule).filter(AlertRule.deleted_at == None)

    if enabled_only:
        query = query.filter(AlertRule.enabled == 1)

    if severity:
        query = query.filter(AlertRule.severity == severity)

    rules = query.order_by(AlertRule.created_at.desc()).all()

    # 手动构建响应避免metadata冲突
    result = []
    for rule in rules:
        result.append({
            "id": rule.id,
            "name": rule.name,
            "description": rule.description,
            "rule_type": rule.rule_type,
            "source_type": rule.source_type,
            "source_filter": rule.source_filter,
            "condition_type": rule.condition_type,
            "threshold_value": rule.threshold_value,
            "threshold_range": rule.threshold_range,
            "time_window": rule.time_window,
            "aggregation": rule.aggregation,
            "severity": rule.severity,
            "enabled": bool(rule.enabled),
            "silence_duration": rule.silence_duration,
            "max_notifications_per_hour": rule.max_notifications_per_hour,
            "notification_channels": rule.notification_channels,
            "expression": rule.expression,
            "created_by": rule.created_by,
            "updated_by": rule.updated_by,
            "created_at": rule.created_at.isoformat() if rule.created_at else None,
            "updated_at": rule.updated_at.isoformat() if rule.updated_at else None
        })

    return result


@router.get("/rules/{rule_id}", response_model=AlertRuleResponse, summary="获取告警规则详情")
async def get_alert_rule(
    rule_id: int,
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db)
):
    """获取告警规则详情"""
    rule = db.query(AlertRule).filter(
        AlertRule.id == rule_id,
        AlertRule.deleted_at == None
    ).first()

    if not rule:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="告警规则不存在"
        )

    return rule


@router.put("/rules/{rule_id}", response_model=AlertRuleResponse, summary="更新告警规则")
async def update_alert_rule(
    rule_id: int,
    rule_in: AlertRuleUpdate,
    current_user: User = Depends(require_admin),
    db: Session = Depends(get_db)
):
    """
    更新告警规则

    需要管理员权限
    """
    rule = db.query(AlertRule).filter(
        AlertRule.id == rule_id,
        AlertRule.deleted_at == None
    ).first()

    if not rule:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="告警规则不存在"
        )

    # 更新字段
    update_data = rule_in.dict(exclude_unset=True)
    for field, value in update_data.items():
        if field in ["source_filter", "threshold_range", "notification_channels"] and value is not None:
            setattr(rule, field, json.dumps(value))
        elif field == "enabled" and value is not None:
            setattr(rule, field, 1 if value else 0)
        else:
            setattr(rule, field, value)

    rule.updated_by = current_user.id
    db.commit()
    db.refresh(rule)

    return rule


@router.delete("/rules/{rule_id}", summary="删除告警规则")
async def delete_alert_rule(
    rule_id: int,
    current_user: User = Depends(require_admin),
    db: Session = Depends(get_db)
):
    """
    删除告警规则（软删除）

    需要管理员权限
    """
    rule = db.query(AlertRule).filter(
        AlertRule.id == rule_id,
        AlertRule.deleted_at == None
    ).first()

    if not rule:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="告警规则不存在"
        )

    # 软删除
    rule.deleted_at = datetime.utcnow()
    rule.enabled = 0
    db.commit()

    return {"message": "告警规则已删除"}


# ==================== 告警记录管理 ====================

@router.post("/records", response_model=AlertRecordResponse, summary="创建告警记录")
async def create_alert_record(
    record_in: AlertRecordCreate,
    db: Session = Depends(get_db)
):
    """
    创建告警记录

    用于告警系统自动触发告警
    """
    # 检查是否需要去重（基于告警ID）
    existing = db.query(AlertRecord).filter(
        AlertRecord.alert_id == record_in.alert_id
    ).first()

    if existing:
        # 更新现有告警
        existing.last_fired_at = datetime.utcnow()
        existing.firing_count += 1
        existing.status = "firing"
        existing.trigger_value = record_in.trigger_value or existing.trigger_value
        db.commit()
        db.refresh(existing)
        return existing

    # 创建新告警记录
    now = datetime.utcnow()
    new_record = AlertRecord(
        rule_id=record_in.rule_id,
        rule_name=record_in.rule_name,
        alert_id=record_in.alert_id,
        severity=record_in.severity,
        status="firing",
        source_type=record_in.source_type,
        source_id=record_in.source_id,
        source_name=record_in.source_name,
        trigger_value=record_in.trigger_value,
        threshold_value=record_in.threshold_value,
        message=record_in.message,
        details=json.dumps(record_in.details) if record_in.details else None,
        labels=json.dumps(record_in.labels) if record_in.labels else None,
        annotations=json.dumps(record_in.annotations) if record_in.annotations else None,
        first_fired_at=now,
        last_fired_at=now
    )

    db.add(new_record)
    db.commit()
    db.refresh(new_record)

    return new_record


@router.get("/records", response_model=List[AlertRecordResponse], summary="获取告警记录列表")
async def list_alert_records(
    status: Optional[str] = Query(None, description="按状态筛选"),
    severity: Optional[str] = Query(None, description="按严重程度筛选"),
    source_type: Optional[str] = Query(None, description="按来源类型筛选"),
    limit: int = Query(100, ge=1, le=1000),
    offset: int = Query(0, ge=0),
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db)
):
    """
    获取告警记录列表

    支持按状态、严重程度、来源类型筛选
    """
    query = db.query(AlertRecord)

    if status:
        query = query.filter(AlertRecord.status == status)

    if severity:
        query = query.filter(AlertRecord.severity == severity)

    if source_type:
        query = query.filter(AlertRecord.source_type == source_type)

    # 按最后触发时间倒序排列
    query = query.order_by(desc(AlertRecord.last_fired_at))
    records = query.offset(offset).limit(limit).all()

    # 手动构建响应
    result = []
    for record in records:
        result.append({
            "id": record.id,
            "rule_id": record.rule_id,
            "rule_name": record.rule_name,
            "alert_id": record.alert_id,
            "severity": record.severity,
            "status": record.status,
            "source_type": record.source_type,
            "source_id": record.source_id,
            "source_name": record.source_name,
            "trigger_value": record.trigger_value,
            "threshold_value": record.threshold_value,
            "message": record.message,
            "details": record.details,
            "labels": record.labels,
            "annotations": record.annotations,
            "first_fired_at": record.first_fired_at.isoformat() if record.first_fired_at else None,
            "last_fired_at": record.last_fired_at.isoformat() if record.last_fired_at else None,
            "resolved_at": record.resolved_at.isoformat() if record.resolved_at else None,
            "acknowledged_by": record.acknowledged_by,
            "acknowledged_at": record.acknowledged_at.isoformat() if record.acknowledged_at else None,
            "acknowledgement_comment": record.acknowledgement_comment,
            "firing_count": record.firing_count,
            "notification_sent": bool(record.notification_sent),
            "notification_count": record.notification_count,
            "created_at": record.created_at.isoformat() if record.created_at else None,
            "updated_at": record.updated_at.isoformat() if record.updated_at else None
        })

    return result


@router.get("/records/{alert_id}", response_model=AlertRecordResponse, summary="获取告警记录详情")
async def get_alert_record(
    alert_id: str,
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db)
):
    """获取告警记录详情"""
    record = db.query(AlertRecord).filter(AlertRecord.alert_id == alert_id).first()

    if not record:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="告警记录不存在"
        )

    return record


@router.post("/records/{alert_id}/acknowledge", summary="确认告警")
async def acknowledge_alert(
    alert_id: str,
    ack_in: AlertAckRequest,
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db)
):
    """
    确认告警

    将告警状态设置为已确认
    """
    record = db.query(AlertRecord).filter(AlertRecord.alert_id == alert_id).first()

    if not record:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="告警记录不存在"
        )

    if record.status in ["resolved", "silenced"]:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="告警已解决或静默，无法确认"
        )

    record.status = "acknowledged"
    record.acknowledged_by = current_user.id
    record.acknowledged_at = datetime.utcnow()
    record.acknowledgement_comment = ack_in.comment

    db.commit()

    return {
        "message": "告警已确认",
        "alert_id": alert_id,
        "status": record.status
    }


@router.post("/records/{alert_id}/resolve", summary="解决告警")
async def resolve_alert(
    alert_id: str,
    resolve_in: AlertResolveRequest,
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db)
):
    """
    解决告警

    将告警状态设置为已解决
    """
    record = db.query(AlertRecord).filter(AlertRecord.alert_id == alert_id).first()

    if not record:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="告警记录不存在"
        )

    if record.status == "resolved":
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="告警已经解决"
        )

    record.status = "resolved"
    record.resolved_at = datetime.utcnow()

    db.commit()

    return {
        "message": "告警已解决",
        "alert_id": alert_id,
        "status": record.status
    }


# ==================== 告警统计 ====================

@router.get("/stats", response_model=AlertStatsResponse, summary="获取告警统计")
async def get_alert_stats(
    hours: int = Query(24, ge=1, le=720, description="统计时间范围（小时）"),
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db)
):
    """
    获取告警统计信息

    返回指定时间范围内的告警统计
    """
    since = datetime.utcnow() - timedelta(hours=hours)

    # 统计各类告警数量
    total = db.query(AlertRecord).filter(
        AlertRecord.first_fired_at >= since
    ).count()

    firing = db.query(AlertRecord).filter(
        AlertRecord.status == "firing",
        AlertRecord.last_fired_at >= since
    ).count()

    resolved = db.query(AlertRecord).filter(
        AlertRecord.status == "resolved",
        AlertRecord.resolved_at >= since
    ).count()

    acknowledged = db.query(AlertRecord).filter(
        AlertRecord.status == "acknowledged",
        AlertRecord.acknowledged_at >= since
    ).count()

    # 按严重程度统计
    severity_stats = db.query(
        AlertRecord.severity,
        sql_func.count(AlertRecord.id)
    ).filter(
        AlertRecord.first_fired_at >= since
    ).group_by(AlertRecord.severity).all()

    severity_breakdown = {row[0]: row[1] for row in severity_stats}

    # 获取最近告警
    recent_records = db.query(AlertRecord).filter(
        AlertRecord.first_fired_at >= since
    ).order_by(desc(AlertRecord.last_fired_at)).limit(10).all()

    return {
        "total_alerts": total,
        "firing_alerts": firing,
        "resolved_alerts": resolved,
        "acknowledged_alerts": acknowledged,
        "severity_breakdown": severity_breakdown,
        "recent_alerts": recent_records
    }


# ==================== 通知记录 ====================

@router.get("/notifications", response_model=List[NotificationRecordResponse], summary="获取通知记录列表")
async def list_notifications(
    alert_id: Optional[str] = Query(None, description="按告警ID筛选"),
    channel: Optional[str] = Query(None, description="按渠道筛选"),
    status: Optional[str] = Query(None, description="按状态筛选"),
    limit: int = Query(100, ge=1, le=1000),
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db)
):
    """
    获取通知记录列表
    """
    query = db.query(NotificationRecord)

    if alert_id:
        query = query.filter(NotificationRecord.alert_id == alert_id)

    if channel:
        query = query.filter(NotificationRecord.channel == channel)

    if status:
        query = query.filter(NotificationRecord.status == status)

    notifications = query.order_by(desc(NotificationRecord.created_at)).limit(limit).all()

    return notifications


# ==================== 告警引擎测试 ====================

@router.post("/evaluate", summary="评估数据点并触发告警")
async def evaluate_data_point(
    data: dict,
    db: Session = Depends(get_db)
):
    """
    评估单个数据点，检查是否触发告警

    用于测试告警规则引擎

    请求体示例:
    {
        "device_id": "device-001",
        "data_type": "cpu",
        "data_key": "cpu_usage",
        "data_value": 95.5,
        "data_unit": "%",
        "created_at": "2024-01-16 12:00:00"
    }
    """
    from app.services.alert_engine import AlertEngine

    try:
        engine = AlertEngine(db)
        triggered_alerts = engine.evaluate_data_point(data)

        # 发送通知
        for alert in triggered_alerts:
            engine.send_notification(alert)

        return {
            "success": True,
            "message": f"评估完成，触发 {len(triggered_alerts)} 条告警",
            "triggered_alerts": [
                {
                    "alert_id": a.alert_id,
                    "rule_name": a.rule_name,
                    "severity": a.severity,
                    "message": a.message
                }
                for a in triggered_alerts
            ]
        }
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"评估失败: {str(e)}"
        )


@router.post("/test/create-rule", summary="创建测试告警规则")
async def create_test_rule(
    db: Session = Depends(get_db)
):
    """
    创建一个测试用的告警规则

    用于快速测试告警功能
    """
    # 检查是否已存在测试规则
    existing = db.query(AlertRule).filter(
        AlertRule.name == "CPU使用率告警测试",
        AlertRule.deleted_at == None
    ).first()

    if existing:
        return {"message": "测试规则已存在", "rule_id": existing.id}

    # 创建测试规则
    test_rule = AlertRule(
        name="CPU使用率告警测试",
        description="当CPU使用率超过80%时触发告警",
        rule_type="threshold",
        source_type="cpu",
        source_filter=json.dumps({"data_keys": ["cpu_usage"]}),
        condition_type="greater_than",
        threshold_value="80",
        severity="warning",
        enabled=1,
        silence_duration=3600,
        max_notifications_per_hour=10,
        notification_channels=json.dumps(["web"])
    )

    db.add(test_rule)
    db.commit()
    db.refresh(test_rule)

    return {
        "message": "测试规则创建成功",
        "rule_id": test_rule.id,
        "rule": {
            "id": test_rule.id,
            "name": test_rule.name,
            "threshold_value": test_rule.threshold_value,
            "condition_type": test_rule.condition_type
        }
    }

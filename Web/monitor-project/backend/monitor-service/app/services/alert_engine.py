"""
告警规则引擎服务

负责评估告警规则、触发告警、去重处理和通知发送
"""
import json
import hashlib
from datetime import datetime, timedelta
from typing import Dict, List, Any, Optional
from sqlalchemy.orm import Session

from app.models.alert import AlertRule, AlertRecord, AlertDedup, NotificationRecord
from app.models.device import Device
from app.models.data import DeviceData
from app.schemas.alert import AlertRecordCreate
from app.services.email_service import email_service


class AlertEngine:
    """
    告警规则引擎

    功能：
    1. 评估告警规则
    2. 创建告警记录
    3. 去重处理
    4. 发送通知
    """

    def __init__(self, db: Session):
        """
        初始化告警引擎

        Args:
            db: 数据库会话
        """
        self.db = db

    def evaluate_data_point(self, data_point: Dict[str, Any]) -> List[AlertRecord]:
        """
        评估单个数据点，检查是否触发告警

        Args:
            data_point: 数据点，包含 device_id, data_type, data_key, data_value, created_at 等字段

        Returns:
            触发的告警记录列表
        """
        triggered_alerts = []

        # 获取所有启用的规则
        rules = self.db.query(AlertRule).filter(
            AlertRule.enabled == 1,
            AlertRule.deleted_at == None
        ).all()

        for rule in rules:
            try:
                # 检查规则是否匹配此数据点
                if self._rule_matches_data(rule, data_point):
                    # 评估规则条件
                    if self._evaluate_rule_condition(rule, data_point):
                        # 创建告警记录
                        alert_record = self._create_alert_record(rule, data_point)
                        if alert_record:
                            triggered_alerts.append(alert_record)
            except Exception as e:
                print(f"[AlertEngine] 评估规则 {rule.name} 失败: {e}")

        return triggered_alerts

    def _rule_matches_data(self, rule: AlertRule, data_point: Dict[str, Any]) -> bool:
        """
        检查规则是否匹配数据点

        Args:
            rule: 告警规则
            data_point: 数据点

        Returns:
            是否匹配
        """
        # 检查来源类型
        if rule.source_type != data_point.get('data_type'):
            return False

        # 检查来源筛选条件
        source_filter = rule.source_filter_dict
        if source_filter:
            # 检查设备ID筛选
            if 'device_ids' in source_filter:
                device_ids = source_filter['device_ids']
                if data_point.get('device_id') not in device_ids:
                    return False

            # 检查数据键筛选
            if 'data_keys' in source_filter:
                data_keys = source_filter['data_keys']
                if data_point.get('data_key') not in data_keys:
                    return False

        return True

    def _evaluate_rule_condition(self, rule: AlertRule, data_point: Dict[str, Any]) -> bool:
        """
        评估规则条件

        Args:
            rule: 告警规则
            data_point: 数据点

        Returns:
            是否触发告警
        """
        trigger_value = float(data_point.get('data_value', 0))

        # 根据条件类型判断
        if rule.condition_type == 'greater_than':
            # 大于阈值
            if rule.threshold_value:
                threshold = float(rule.threshold_value)
                return trigger_value > threshold

        elif rule.condition_type == 'less_than':
            # 小于阈值
            if rule.threshold_value:
                threshold = float(rule.threshold_value)
                return trigger_value < threshold

        elif rule.condition_type == 'equal':
            # 等于阈值
            if rule.threshold_value:
                threshold = float(rule.threshold_value)
                return abs(trigger_value - threshold) < 0.0001

        elif rule.condition_type == 'range':
            # 范围检测
            threshold_range = rule.threshold_range_dict
            if threshold_range and 'min' in threshold_range and 'max' in threshold_range:
                min_val = float(threshold_range['min'])
                max_val = float(threshold_range['max'])
                return min_val <= trigger_value <= max_val

        elif rule.condition_type == 'not_in_range':
            # 不在范围内
            threshold_range = rule.threshold_range_dict
            if threshold_range and 'min' in threshold_range and 'max' in threshold_range:
                min_val = float(threshold_range['min'])
                max_val = float(threshold_range['max'])
                return not (min_val <= trigger_value <= max_val)

        # 自定义表达式评估（简化版，实际应使用更安全的eval）
        if rule.expression:
            try:
                # 安全的变量映射
                safe_vars = {
                    'value': trigger_value,
                    'threshold': float(rule.threshold_value) if rule.threshold_value else 0,
                }
                result = eval(rule.expression, {"__builtins__": {}}, safe_vars)
                return bool(result)
            except Exception:
                return False

        return False

    def _create_alert_record(self, rule: AlertRule, data_point: Dict[str, Any]) -> Optional[AlertRecord]:
        """
        创建告警记录

        Args:
            rule: 告警规则
            data_point: 数据点

        Returns:
            创建的告警记录，如果因去重而跳过则返回None
        """
        # 生成告警唯一标识
        alert_id = self._generate_alert_id(rule, data_point)

        # 检查去重
        if self._should_dedup(rule, alert_id):
            return None

        # 构建告警消息
        message = self._build_alert_message(rule, data_point)

        # 获取设备名称
        device = self.db.query(Device).filter(
            Device.device_id == data_point.get('device_id')
        ).first()
        source_name = device.name if device else data_point.get('device_id')

        # 创建告警记录
        trigger_value = str(data_point.get('data_value', ''))
        threshold_value = rule.threshold_value or ''

        record = AlertRecord(
            rule_id=rule.id,
            rule_name=rule.name,
            alert_id=alert_id,
            severity=rule.severity,
            status='firing',
            source_type=rule.source_type,
            source_id=data_point.get('device_id', ''),
            source_name=source_name,
            trigger_value=trigger_value,
            threshold_value=threshold_value,
            message=message,
            details=json.dumps({
                'data_key': data_point.get('data_key'),
                'data_unit': data_point.get('data_unit'),
                'raw_data': data_point
            }),
            labels=json.dumps({
                'rule_name': rule.name,
                'device_id': data_point.get('device_id'),
                'data_type': data_point.get('data_type')
            }),
            first_fired_at=datetime.utcnow(),
            last_fired_at=datetime.utcnow()
        )

        self.db.add(record)
        self.db.commit()
        self.db.refresh(record)

        # 记录去重信息
        self._record_dedup(rule, alert_id)

        return record

    def _generate_alert_id(self, rule: AlertRule, data_point: Dict[str, Any]) -> str:
        """
        生成告警唯一标识

        格式: {rule_id}:{device_id}:{data_key}
        """
        device_id = data_point.get('device_id', 'unknown')
        data_key = data_point.get('data_key', 'unknown')
        return f"{rule.id}:{device_id}:{data_key}"

    def _should_dedup(self, rule: AlertRule, alert_id: str) -> bool:
        """
        检查是否应该去重

        Args:
            rule: 告警规则
            alert_id: 告警ID

        Returns:
            是否应该去重（跳过创建新告警）
        """
        # 计算去重窗口（默认1小时）
        dedup_window = rule.silence_duration or 3600
        since = datetime.utcnow() - timedelta(seconds=dedup_window)

        # 检查是否有相同alert_id的告警在去重窗口内
        existing = self.db.query(AlertRecord).filter(
            AlertRecord.alert_id == alert_id,
            AlertRecord.status.in_(['firing', 'acknowledged']),
            AlertRecord.last_fired_at >= since
        ).first()

        if existing:
            # 更新现有告警的触发次数和最后触发时间
            existing.last_fired_at = datetime.utcnow()
            existing.firing_count += 1
            existing.trigger_value = str(existing.trigger_value)
            self.db.commit()
            return True

        return False

    def _record_dedup(self, rule: AlertRule, alert_id: str):
        """
        记录去重信息

        Args:
            rule: 告警规则
            alert_id: 告警ID
        """
        # 生成指纹
        fingerprint = hashlib.sha256(f"{alert_id}:{rule.id}".encode()).hexdigest()

        # 计算过期时间
        expires_at = datetime.utcnow() + timedelta(seconds=rule.silence_duration or 3600)

        # 查找或创建去重记录
        dedup = self.db.query(AlertDedup).filter(
            AlertDedup.fingerprint == fingerprint
        ).first()

        if dedup:
            dedup.last_seen_at = datetime.utcnow()
            dedup.count += 1
            dedup.expires_at = expires_at
        else:
            dedup = AlertDedup(
                dedup_key=alert_id,
                rule_id=rule.id,
                alert_id=alert_id,
                fingerprint=fingerprint,
                first_seen_at=datetime.utcnow(),
                last_seen_at=datetime.utcnow(),
                count=1,
                expires_at=expires_at
            )
            self.db.add(dedup)

        self.db.commit()

    def _build_alert_message(self, rule: AlertRule, data_point: Dict[str, Any]) -> str:
        """
        构建告警消息

        Args:
            rule: 告警规则
            data_point: 数据点

        Returns:
            告警消息
        """
        device_id = data_point.get('device_id', '')
        data_type = data_point.get('data_type', '')
        data_key = data_point.get('data_key', '')
        value = data_point.get('data_value', '')

        # 基础消息
        if rule.description:
            message = f"[{rule.name}] {rule.description}"
        else:
            message = f"[{rule.name}] 告警触发"

        # 添加详细信息
        message += f" | 设备: {device_id} | 指标: {data_type}.{data_key} | 当前值: {value}"

        # 添加阈值信息
        if rule.threshold_value:
            message += f" | 阈值: {rule.threshold_value}"

        return message

    def check_notification_limit(self, rule: AlertRule, alert_id: str) -> bool:
        """
        检查通知频率限制

        Args:
            rule: 告警规则
            alert_id: 告警ID

        Returns:
            是否可以发送通知
        """
        if not rule.max_notifications_per_hour:
            return True

        # 检查过去1小时的通知次数
        since = datetime.utcnow() - timedelta(hours=1)
        count = self.db.query(NotificationRecord).filter(
            NotificationRecord.alert_id == alert_id,
            NotificationRecord.created_at >= since
        ).count()

        return count < rule.max_notifications_per_hour

    def send_notification(self, alert_record: AlertRecord):
        """
        发送告警通知

        Args:
            alert_record: 告警记录
        """
        # 获取对应的规则
        rule = self.db.query(AlertRule).filter(
            AlertRule.id == alert_record.rule_id
        ).first()

        if not rule:
            return

        # 检查通知限制
        if not self.check_notification_limit(rule, alert_record.alert_id):
            print(f"[AlertEngine] 通知频率超限，跳过发送: {alert_record.alert_id}")
            return

        # 获取通知渠道
        channels = rule.notification_channels_list or ['web']

        for channel in channels:
            self._send_to_channel(alert_record, channel)

        # 更新告警记录的通知状态
        alert_record.notification_sent = 1
        alert_record.notification_count = len(channels)
        self.db.commit()

    def _send_to_channel(self, alert_record: AlertRecord, channel: str):
        """
        发送通知到指定渠道

        Args:
            alert_record: 告警记录
            channel: 渠道类型
        """
        if channel == 'web':
            # Web通知（存储在数据库中，前端轮询获取）
            self._create_web_notification(alert_record)
        elif channel == 'email':
            # 邮件通知
            self._send_email_notification(alert_record)
        elif channel == 'sms':
            # 短信通知（待实现）
            pass
        elif channel == 'webhook':
            # Webhook通知（待实现）
            pass

    def _send_email_notification(self, alert_record: AlertRecord):
        """
        发送邮件通知

        Args:
            alert_record: 告警记录
        """
        try:
            # 检查邮件服务是否启用
            if not email_service.is_enabled():
                print("[AlertEngine] 邮件服务未启用，跳过邮件通知")
                return

            # 获取规则信息
            rule = self.db.query(AlertRule).filter(
                AlertRule.id == alert_record.rule_id
            ).first()

            if not rule:
                print("[AlertEngine] 未找到告警规则，跳过邮件通知")
                return

            # 获取通知邮箱列表
            # 这里可以从规则配置或系统配置中获取
            to_addrs = rule.notification_channels.get('email_recipients', [])

            if not to_addrs:
                print("[AlertEngine] 未配置收件人邮箱，跳过邮件通知")
                return

            # 构造告警数据
            alert_data = {
                'rule_name': rule.name,
                'severity': rule.severity,
                'source_name': alert_record.source_name,
                'source_id': alert_record.source_id,
                'trigger_value': alert_record.trigger_value,
                'threshold_value': alert_record.threshold_value,
                'message': alert_record.message,
                'last_fired_at': alert_record.last_fired_at.strftime('%Y-%m-%d %H:%M:%S') if alert_record.last_fired_at else ''
            }

            # 发送邮件
            success = email_service.send_alert_email(to_addrs, alert_data)

            if success:
                print(f"[AlertEngine] 告警邮件发送成功: {rule.name} -> {to_addrs}")
            else:
                print(f"[AlertEngine] 告警邮件发送失败: {rule.name}")

        except Exception as e:
            print(f"[AlertEngine] 发送邮件通知异常: {e}")

    def _create_web_notification(self, alert_record: AlertRecord):
        """
        创建Web通知记录

        Args:
            alert_record: 告警记录
        """
        notification = NotificationRecord(
            alert_id=alert_record.alert_id,
            channel='web',
            recipient='all',  # 发送给所有在线用户
            status='pending',
            subject=f"[{alert_record.severity.upper()}] {alert_record.rule_name}",
            content=alert_record.message,
            template_vars=json.dumps({
                'alert_id': alert_record.alert_id,
                'rule_name': alert_record.rule_name,
                'severity': alert_record.severity,
                'source_name': alert_record.source_name,
                'message': alert_record.message
            })
        )

        self.db.add(notification)
        self.db.commit()


class AlertProcessor:
    """
    告警处理器

    用于批量处理数据并触发告警
    """

    def __init__(self, db: Session):
        """
        初始化告警处理器

        Args:
            db: 数据库会话
        """
        self.db = db
        self.engine = AlertEngine(db)

    def process_data_batch(self, data_list: List[Dict[str, Any]]) -> Dict[str, Any]:
        """
        批量处理数据并触发告警

        Args:
            data_list: 数据列表

        Returns:
            处理结果统计
        """
        results = {
            'processed': 0,
            'triggered': 0,
            'alerts': []
        }

        for data_point in data_list:
            results['processed'] += 1

            try:
                triggered_alerts = self.engine.evaluate_data_point(data_point)
                results['triggered'] += len(triggered_alerts)

                for alert in triggered_alerts:
                    results['alerts'].append({
                        'alert_id': alert.alert_id,
                        'rule_name': alert.rule_name,
                        'severity': alert.severity,
                        'message': alert.message
                    })

                    # 发送通知
                    self.engine.send_notification(alert)

            except Exception as e:
                print(f"[AlertProcessor] 处理数据点失败: {e}")

        return results

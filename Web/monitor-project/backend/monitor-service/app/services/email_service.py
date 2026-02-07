"""
邮件服务模块

用于发送告警邮件通知
"""
import smtplib
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart
from typing import List, Optional
from datetime import datetime

from app.config import settings


class EmailService:
    """邮件服务类"""

    def __init__(self):
        """初始化邮件服务"""
        self.enabled = settings.MAIL_ENABLED
        self.server = settings.MAIL_SERVER
        self.port = settings.MAIL_PORT
        self.username = settings.MAIL_USERNAME
        self.password = settings.MAIL_PASSWORD
        self.from_addr = settings.MAIL_FROM
        self.from_name = settings.MAIL_FROM_NAME
        self.use_tls = settings.MAIL_USE_TLS

    def is_enabled(self) -> bool:
        """检查邮件服务是否启用"""
        return self.enabled and all([
            self.server,
            self.username,
            self.password,
            self.from_addr
        ])

    def send_email(
        self,
        to_addrs: List[str],
        subject: str,
        body: str,
        html_body: Optional[str] = None
    ) -> bool:
        """
        发送邮件

        Args:
            to_addrs: 收件人地址列表
            subject: 邮件主题
            body: 纯文本正文
            html_body: HTML正文（可选）

        Returns:
            是否发送成功
        """
        if not self.is_enabled():
            print("[Email] 邮件服务未启用或配置不完整")
            return False

        try:
            # 创建邮件
            msg = MIMEMultipart('alternative')
            msg['Subject'] = subject
            msg['From'] = f"{self.from_name} <{self.from_addr}>"
            msg['To'] = ', '.join(to_addrs)

            # 添加纯文本部分
            text_part = MIMEText(body, 'plain', 'utf-8')
            msg.attach(text_part)

            # 添加HTML部分
            if html_body:
                html_part = MIMEText(html_body, 'html', 'utf-8')
                msg.attach(html_part)

            # 连接SMTP服务器
            if self.use_tls:
                server = smtplib.SMTP(self.server, self.port)
                server.starttls()
            else:
                server = smtplib.SMTP(self.server, self.port)

            # 登录
            server.login(self.username, self.password)

            # 发送邮件
            server.send_message(msg)
            server.quit()

            print(f"[Email] 邮件发送成功: {subject} -> {to_addrs}")
            return True

        except Exception as e:
            print(f"[Email] 邮件发送失败: {e}")
            return False

    def send_alert_email(
        self,
        to_addrs: List[str],
        alert_data: dict
    ) -> bool:
        """
        发送告警邮件

        Args:
            to_addrs: 收件人地址列表
            alert_data: 告警数据

        Returns:
            是否发送成功
        """
        severity_map = {
            'emergency': '紧急',
            'critical': '严重',
            'warning': '警告',
            'info': '信息'
        }

        severity = severity_map.get(alert_data.get('severity', 'info'), '信息')
        subject = f"[{severity}] {alert_data.get('rule_name', '告警')} - {alert_data.get('source_name', '')}"

        # 纯文本正文
        body = f"""
告警详情:

规则名称: {alert_data.get('rule_name', '')}
告警级别: {severity}
来源设备: {alert_data.get('source_name', '')}
触发值: {alert_data.get('trigger_value', '')}
阈值: {alert_data.get('threshold_value', '')}
告警消息: {alert_data.get('message', '')}
触发时间: {alert_data.get('last_fired_at', '')}

--
此邮件由 Monitor 系统自动发送，请勿回复。
"""

        # HTML正文
        alert_color = "#f56c6c" if alert_data.get("severity") in ["emergency", "critical"] else "#e6a23c"
        html_body = f"""
<!DOCTYPE html>
<html>
<head>
    <meta charset="utf-8">
    <style>
        body {{ font-family: Arial, sans-serif; line-height: 1.6; color: #333; }}
        .container {{ max-width: 600px; margin: 0 auto; padding: 20px; }}
        .alert-box {{ border-left: 4px solid {alert_color}; padding: 15px; background: #fef0f0; margin: 20px 0; }}
        .severity {{ font-weight: bold; color: {alert_color}; }}
        .info-table {{ width: 100%; border-collapse: collapse; margin: 20px 0; }}
        .info-table td {{ padding: 8px; border-bottom: 1px solid #eee; }}
        .info-table td:first-child {{ font-weight: bold; width: 120px; }}
        .footer {{ margin-top: 30px; padding-top: 20px; border-top: 1px solid #eee;
                    font-size: 12px; color: #999; }}
    </style>
</head>
<body>
    <div class="container">
        <h2>⚠️ 告警通知</h2>

        <div class="alert-box">
            <span class="severity">[{severity}]</span> {alert_data.get('rule_name', '')}
        </div>

        <table class="info-table">
            <tr><td>来源设备</td><td>{alert_data.get('source_name', '')}</td></tr>
            <tr><td>触发值</td><td>{alert_data.get('trigger_value', '')}</td></tr>
            <tr><td>阈值</td><td>{alert_data.get('threshold_value', '')}</td></tr>
            <tr><td>告警消息</td><td>{alert_data.get('message', '')}</td></tr>
            <tr><td>触发时间</td><td>{alert_data.get('last_fired_at', '')}</td></tr>
        </table>

        <div class="footer">
            此邮件由 Monitor 系统自动发送，请勿回复。<br>
            发送时间: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}
        </div>
    </div>
</body>
</html>
"""

        return self.send_email(to_addrs, subject, body, html_body)


# 全局邮件服务实例
email_service = EmailService()

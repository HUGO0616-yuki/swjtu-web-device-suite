"""
邮件服务
支持通过 SMTP 发送验证码邮件
"""
import asyncio
import logging
import smtplib
import ssl
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart
from typing import Optional

from app.config import settings

logger = logging.getLogger(__name__)


class EmailService:
    """邮件服务类"""

    def __init__(self):
        self.host = settings.SMTP_HOST
        self.port = settings.SMTP_PORT
        self.user = settings.SMTP_USER
        self.password = settings.SMTP_PASSWORD
        self.from_addr = settings.SMTP_FROM or settings.SMTP_USER
        self.use_ssl = settings.SMTP_PORT == 465

    def is_configured(self) -> bool:
        """检查 SMTP 是否已配置"""
        return bool(self.host and self.user and self.password)

    def _build_verification_html(self, code: str, ttl_minutes: int) -> str:
        """构建验证码邮件 HTML 内容"""
        return f"""
        <div style="max-width:600px;margin:0 auto;font-family:'Microsoft YaHei',Arial,sans-serif;
                    background:#f5f7fa;border-radius:8px;overflow:hidden;">
            <div style="background:linear-gradient(135deg,#1a73e8,#4285f4);padding:30px;text-align:center;">
                <h1 style="color:#fff;margin:0;font-size:24px;">密码重置验证码</h1>
            </div>
            <div style="padding:30px;background:#fff;">
                <p style="font-size:16px;color:#333;line-height:1.8;">
                    您好，您正在重置密码，验证码为：
                </p>
                <div style="text-align:center;margin:30px 0;">
                    <span style="font-size:36px;font-weight:bold;color:#1a73e8;
                                 letter-spacing:8px;padding:12px 24px;
                                 background:#e8f0fe;border-radius:6px;
                                 display:inline-block;">{code}</span>
                </div>
                <p style="font-size:14px;color:#666;line-height:1.8;">
                    验证码有效期为 <strong>{ttl_minutes} 分钟</strong>，请尽快使用。
                </p>
                <p style="font-size:14px;color:#999;line-height:1.8;">
                    如非本人操作，请忽略此邮件。
                </p>
            </div>
            <div style="padding:20px;text-align:center;background:#f5f7fa;">
                <p style="font-size:12px;color:#999;margin:0;">
                    此邮件由系统自动发送，请勿回复。
                </p>
            </div>
        </div>
        """

    def _send_smtp(self, to_addr: str, subject: str, html_body: str) -> bool:
        """同步发送邮件（在线程池中调用）"""
        msg = MIMEMultipart("alternative")
        msg["Subject"] = subject
        msg["From"] = self.from_addr
        msg["To"] = to_addr
        msg.attach(MIMEText(html_body, "html", "utf-8"))

        try:
            if self.use_ssl:
                context = ssl.create_default_context()
                server = smtplib.SMTP_SSL(self.host, self.port, context=context)
            else:
                server = smtplib.SMTP(self.host, self.port)
                server.starttls(context=ssl.create_default_context())

            server.login(self.user, self.password)
            server.sendmail(self.from_addr, [to_addr], msg.as_string())
            server.quit()
            return True
        except Exception as e:
            logger.error("SMTP send failed to %s: %s", to_addr, e)
            return False

    async def send_verification_code(
        self, to_addr: str, code: str, ttl_minutes: int = 15
    ) -> dict:
        """
        发送验证码邮件

        Args:
            to_addr: 收件人邮箱
            code: 验证码
            ttl_minutes: 验证码有效期（分钟）

        Returns:
            dict: 发送结果
        """
        if not self.is_configured():
            logger.warning("Email service not configured, skipping send to %s", to_addr)
            return {"success": False, "message": "邮件服务未配置"}

        # 安全注意：邮件主题不要包含验证码（主题会被 SMTP 中继索引 / 锁屏推送 / 日志留存）。
        subject = "【文档管理系统】密码重置验证码"
        html_body = self._build_verification_html(code, ttl_minutes)

        sent = await asyncio.to_thread(self._send_smtp, to_addr, subject, html_body)

        if sent:
            logger.info("Verification email sent to %s", to_addr)
            return {"success": True, "message": "验证码邮件已发送"}
        else:
            logger.error("Failed to send verification email to %s", to_addr)
            return {"success": False, "message": "邮件发送失败"}


# 全局实例
email_service = EmailService()

"""
短信服务
支持阿里云短信服务发送验证码
"""
import logging
from typing import Optional
import json

from app.config import settings
from app.redis_client import cache_get, cache_set, cache_delete

logger = logging.getLogger(__name__)


class SMSService:
    """短信服务类"""

    def __init__(self):
        self.enabled = settings.SMS_ENABLED
        self.access_key_id = settings.SMS_ACCESS_KEY_ID
        self.access_key_secret = settings.SMS_ACCESS_KEY_SECRET
        self.sign_name = settings.SMS_SIGN_NAME
        self.template_code = settings.SMS_TEMPLATE_CODE
        self.region_id = settings.SMS_REGION_ID
        self.code_ttl = settings.SMS_CODE_TTL

    def is_configured(self) -> bool:
        """检查SMS是否已配置"""
        return bool(
            self.enabled and
            self.access_key_id and
            self.access_key_secret and
            self.sign_name and
            self.template_code
        )

    def get_sms_code_cache_key(self, phone: str) -> str:
        """获取短信验证码缓存键"""
        return f"sms:code:{phone}"

    def get_sms_attempts_cache_key(self, phone: str) -> str:
        """获取短信发送次数缓存键"""
        return f"sms:attempts:{phone}"

    def generate_code(self, length: int = 6) -> str:
        """生成数字验证码"""
        import secrets
        return ''.join(secrets.choice('0123456789') for _ in range(length))

    async def send_verification_code(self, phone: str, code: Optional[str] = None) -> dict:
        """
        发送短信验证码

        Args:
            phone: 手机号
            code: 验证码 (可选，不传则自动生成)

        Returns:
            dict: 包含 success, message, code (开发模式) 等信息
        """
        if not self.is_configured():
            logger.warning("SMS service is not configured, code will be logged only")
            verification_code = code or self.generate_code()
            logger.info(f"SMS code for {phone}: {verification_code} (service not configured)")
            return {
                "success": True,
                "message": "短信服务未配置，请联系管理员",
                "phone": phone,
                "_dev_code": verification_code if settings.should_expose_dev_verification_codes() else None
            }

        # 检查发送频率限制 (每分钟最多1次)
        attempts_key = self.get_sms_attempts_cache_key(phone)
        attempts = cache_get(attempts_key) or 00
        if int(attempts) >= 1:
            return {
                "success": False,
                "message": "发送过于频繁，请稍后再试",
                "phone": phone
            }

        # 生成验证码
        verification_code = code or self.generate_code()

        try:
            # 发送短信 (阿里云SDK)
            client = self._get_sms_client()
            if client is None:
                # Mock mode - 仅记录日志
                logger.info(f"SMS code for {phone}: {verification_code} (mock mode)")
            else:
                # 发送短信
                response = client.send_sms(
                    PhoneNumbers=[phone],
                    SignName=self.sign_name,
                    TemplateCode=self.template_code,
                    TemplateParam=json.dumps({"code": verification_code})
                )
                if response.body.Code != "OK":
                    logger.error(f"SMS send failed: {response.body.Message}")
                    return {
                        "success": False,
                        "message": "短信发送失败",
                        "phone": phone
                    }

            # 缓存验证码
            cache_key = self.get_sms_code_cache_key(phone)
            cache_set(cache_key, verification_code, ttl=self.code_ttl)

            # 记录发送次数 (1分钟过期)
            cache_set(attempts_key, int(attempts) + 1, ttl=60)

            logger.info(f"SMS sent successfully to {phone}")

            return {
                "success": True,
                "message": "短信发送成功",
                "phone": phone,
                "_dev_code": verification_code if settings.should_expose_dev_verification_codes() else None
            }

        except Exception as e:
            logger.error(f"SMS send error: {str(e)}")
            return {
                "success": False,
                "message": "短信发送失败",
                "phone": phone
            }

    def _get_sms_client(self):
        """获取阿里云短信客户端"""
        try:
                from alibabacloud_dysmsapi20170525.client import Client
                from alibabacloud_tea_openapi import models

                config = models.Config(
                    access_key_id=self.access_key_id,
                    access_key_secret=self.access_key_secret,
                )
                config.endpoint = f"dysmsapi.aliyuncs.com"
                config.region_id = self.region_id
                return Client(config)
        except ImportError:
            logger.warning("Alibaba Cloud SMS SDK not installed")
            return None
        except Exception as e:
            logger.error(f"Failed to create SMS client: {str(e)}")
            return None

    def verify_code(self, phone: str, code: str) -> bool:
        """
        食用短信验证码

        Args:
            phone: 手机号
            code: 用户输入的验证码

        Returns:
            bool: 验证是否成功
        """
        cache_key = self.get_sms_code_cache_key(phone)
        cached_code = cache_get(cache_key)

        if not cached_code:
            return False

        if cached_code != code:
            return False

        # 验证成功后删除缓存
        cache_delete(cache_key)
        return True


# 全局实例
sms_service = SMSService()

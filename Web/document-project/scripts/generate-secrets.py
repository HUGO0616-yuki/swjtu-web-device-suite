#!/usr/bin/env python3
"""
安全密钥生成脚本

用于生成部署所需的所有安全密钥和密码。
"""
import secrets
import string
import subprocess
import sys
from pathlib import Path


def generate_secret_key(length: int = 64) -> str:
    """生成安全的随机密钥"""
    return secrets.token_urlsafe(length)


def generate_password(length: int = 24, include_special: bool = True) -> str:
    """生成强密码"""
    chars = string.ascii_letters + string.digits
    if include_special:
        chars += "!@#$%^&*()_+-=[]{}|;:,.<>?"

    # 确保包含各种字符类型
    password = [
        secrets.choice(string.ascii_uppercase),
        secrets.choice(string.ascii_lowercase),
        secrets.choice(string.digits),
    ]

    if include_special:
        password.append(secrets.choice("!@#$%^&*"))

    # 填充剩余长度
    password.extend(secrets.choice(chars) for _ in range(length - len(password)))
    secrets.SystemRandom().shuffle(password)

    return ''.join(password)


def generate_mysql_password() -> str:
    """生成 MySQL 兼容的强密码"""
    # MySQL 密码可以包含特殊字符，但避免某些字符
    chars = string.ascii_letters + string.digits + "!@#$%^&*()_+-="
    return ''.join(secrets.choice(chars) for _ in range(32))


def main():
    print("=" * 70)
    print("🔐 文档管理系统 - 安全密钥生成工具")
    print("=" * 70)
    print()

    # 生成所有密钥
    configs = {
        "SECRET_KEY": generate_secret_key(64),
        "INTERNAL_API_KEY": generate_secret_key(48),
        "MYSQL_ROOT_PASSWORD": generate_mysql_password(),
        "MYSQL_PASSWORD": generate_mysql_password(),
        "DOCUMENT_DB_PASSWORD": generate_mysql_password(),
        "REDIS_PASSWORD": generate_password(32, include_special=False),
    }

    # 输出到控制台
    print("生成的安全配置：")
    print("-" * 70)
    for key, value in configs.items():
        if "PASSWORD" in key or "KEY" in key:
            # 只显示前后几位，中间用省略号
            preview = f"{value[:8]}...{value[-8:]}"
            print(f"{key:30s} = {preview}")
        else:
            print(f"{key:30s} = {value}")
    print()

    # 询问用户是否要保存到 .env 文件
    save_to_file = input("是否要保存到 .env 文件？(yes/no): ").lower().strip()

    if save_to_file in ['yes', 'y']:
        env_path = Path(".env")

        # 检查文件是否已存在
        if env_path.exists():
            overwrite = input(f"⚠️  {env_path} 已存在，是否覆盖？(yes/no): ").lower().strip()
            if overwrite not in ['yes', 'y']:
                print("❌ 操作已取消")
                return

        # 写入 .env 文件
        env_content = f"""# 文档管理系统 - 生产环境配置
# ⚠️ 警告: 此文件包含敏感信息，请勿提交到版本控制系统
# 生成时间: {subprocess.run(['date'], capture_output=True, text=True).stdout.strip()}

# ================================
# 环境配置
# ================================
APP_ENV=production
DEBUG=false
ENABLE_STARTUP_COMPAT_REPAIR=false
ALLOW_DEV_VERIFICATION_CODE_EXPOSURE=false
ALLOW_IN_MEMORY_CACHE_FALLBACK=false
LOGIN_MAX_FAILURES=5
LOGIN_LOCK_MINUTES=15

# ================================
# JWT认证配置
# ================================
SECRET_KEY={configs['SECRET_KEY']}
ALGORITHM=HS256
ACCESS_TOKEN_EXPIRE_MINUTES=30
REFRESH_TOKEN_EXPIRE_DAYS=7

# ================================
# 内部API密钥（服务间通信）
# ================================
INTERNAL_API_KEY={configs['INTERNAL_API_KEY']}

# ================================
# 数据库配置
# ================================
MYSQL_ROOT_PASSWORD={configs['MYSQL_ROOT_PASSWORD']}
MYSQL_USER=document_shared_user
MYSQL_PASSWORD={configs['MYSQL_PASSWORD']}
DOCUMENT_DB_PASSWORD={configs['DOCUMENT_DB_PASSWORD']}
DB_HOST=mysql
DB_PORT=3306

# ================================
# Redis配置
# ================================
REDIS_PASSWORD={configs['REDIS_PASSWORD']}

# ================================
# CORS配置（生产环境请修改为实际域名）
# ================================
CORS_ORIGINS=https://your-domain.com

# ================================
# 初始化管理员账号（可选）
# ================================
# BOOTSTRAP_ADMIN_USERNAME=
# BOOTSTRAP_ADMIN_PASSWORD=
# BOOTSTRAP_ADMIN_EMAIL=
# BOOTSTRAP_ADMIN_NICKNAME=
# BOOTSTRAP_ROOT_USERNAME=
# BOOTSTRAP_ROOT_PASSWORD=
# BOOTSTRAP_ROOT_EMAIL=
# BOOTSTRAP_ROOT_NICKNAME=

# ================================
# 文件上传配置
# ================================
MAX_UPLOAD_SIZE_MB=0
ALLOWED_FILE_TYPES=pdf,doc,docx,xls,xlsx,ppt,pptx,txt,rtf,odt,png,jpg,jpeg,gif,bmp,svg,webp,tiff,zip,rar,7z,tar,gz,mp4,mov,avi,mkv,webm,flv,wmv,mp3,wav,flac,aac,dwg,dxf,step,stp,igs,iges,json,xml,csv,md
"""

        try:
            env_path.write_text(env_content, encoding='utf-8')
            print(f"✅ 配置已保存到: {env_path.absolute()}")
            print(f"   请执行: chmod 600 {env_path.absolute()}")
        except Exception as e:
            print(f"❌ 保存失败: {e}")
            return 1

        # 设置文件权限
        try:
            subprocess.run(['chmod', '600', str(env_path)], check=True)
            print("✅ 文件权限已设置为 600")
        except Exception as e:
            print(f"⚠️  无法设置文件权限: {e}")

        # 保存到 .gitignore
        gitignore_path = Path(".gitignore")
        if gitignore_path.exists():
            gitignore_content = gitignore_path.read_text(encoding='utf-8')
            if ".env" not in gitignore_content:
                gitignore_content += "\n# Environment variables\n.env\n"
                gitignore_path.write_text(gitignore_content, encoding='utf-8')
                print("✅ .env 已添加到 .gitignore")
    else:
        print()
        print("💡 提示: 您可以手动复制以下配置到 .env 文件：")
        print("-" * 70)
        for key, value in configs.items():
            print(f"{key}={value}")

    print()
    print("=" * 70)
    print("✅ 密钥生成完成！")
    print("=" * 70)
    print()
    print("📋 后续步骤：")
    print("   1. 检查 .env 文件内容")
    print("   2. 修改 CORS_ORIGINS 为您的实际域名")
    print("   3. 如需初始化管理员账号，取消注释相关配置")
    print("   4. 运行部署脚本: bash scripts/deploy/deploy-production.sh")

    return 0


if __name__ == "__main__":
    sys.exit(main())

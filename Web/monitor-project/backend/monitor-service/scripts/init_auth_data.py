"""
初始化认证数据
"""
import pymysql
import sys
from pathlib import Path

# 添加项目路径
sys.path.insert(0, str(Path(__file__).parent.parent))

from app.config import settings

def init_auth_data():
    """初始化认证相关数据"""

    conn = pymysql.connect(
        host=settings.DB_HOST,
        port=settings.DB_PORT,
        user=settings.DB_USER,
        password=settings.DB_PASSWORD,
        database=settings.DB_NAME,
        charset='utf8mb4'
    )

    try:
        with conn.cursor() as cursor:
            # 检查是否已经有数据
            cursor.execute("SELECT COUNT(*) FROM roles")
            role_count = cursor.fetchone()[0]

            if role_count > 0:
                print("[WARNING] 角色数据已存在，跳过初始化")
                return

            print("[INFO] 开始初始化认证数据...")

            # 1. 插入角色
            print("  [STEP] 插入角色数据...")
            roles_data = [
                ('超级管理员', 'super_admin', '拥有所有权限，包括用户管理和角色分配', 1, 1),
                ('管理员', 'admin', '拥有设备管理和配置权限', 2, 1),
                ('查看者', 'viewer', '仅查看权限，无操作权限', 3, 1),
            ]

            cursor.executemany(
                "INSERT INTO roles (name, code, description, level, is_system) VALUES (%s, %s, %s, %s, %s)",
                roles_data
            )

            # 2. 插入管理员用户
            print("  [STEP] 插入管理员用户...")
            # 密码: admin123 (bcrypt hash)
            cursor.execute(
                "INSERT INTO users (username, password_hash, nickname, status) VALUES (%s, %s, %s, %s)",
                ('admin', '$2b$12$LQv3c1yqBWVHxkd0LHAkCOYz6TtxMQJqhN8/LewY5GyYzW5qHlqC', '系统管理员', 1)
            )

            # 3. 分配角色
            print("  [STEP] 为管理员分配角色...")
            cursor.execute(
                """INSERT INTO user_roles (user_id, role_id)
                   SELECT u.id, r.id
                   FROM users u, roles r
                   WHERE u.username = %s AND r.code = %s""",
                ('admin', 'super_admin')
            )

            conn.commit()

            print("[SUCCESS] 认证数据初始化完成！")
            print("\n[INFO] 默认账户信息:")
            print("  用户名: admin")
            print("  密码: admin123")

    except Exception as e:
        conn.rollback()
        print(f"[ERROR] 初始化失败: {e}")
        raise
    finally:
        conn.close()


if __name__ == "__main__":
    init_auth_data()

"""
更新管理员密码
"""
import pymysql
import bcrypt
import sys
from pathlib import Path

# 添加项目路径
sys.path.insert(0, str(Path(__file__).parent.parent))

from app.config import settings

def update_admin_password():
    """更新管理员密码"""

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
            # 生成新的密码哈希
            password = "admin123"
            password_hash = bcrypt.hashpw(password.encode('utf-8'), bcrypt.gensalt()).decode('utf-8')

            print(f"Generated hash: {password_hash}")
            print(f"Hash length: {len(password_hash)}")

            # 更新数据库
            cursor.execute(
                "UPDATE users SET password_hash = %s WHERE username = %s",
                (password_hash, "admin")
            )
            conn.commit()

            # 验证更新
            cursor.execute(
                "SELECT username, password_hash, LENGTH(password_hash) as length FROM users WHERE username = %s",
                ("admin",)
            )
            result = cursor.fetchone()
            print(f"\nUpdated hash in DB: {result[1]}")
            print(f"Hash length in DB: {result[2]}")

            # 测试验证
            test_hash = result[1]
            is_valid = bcrypt.checkpw(password.encode('utf-8'), test_hash.encode('utf-8'))
            print(f"\nVerification test: {is_valid}")

            if is_valid:
                print("\n[SUCCESS] Password updated and verified!")
            else:
                print("\n[ERROR] Password verification failed!")

    except Exception as e:
        print(f"[ERROR] {e}")
        import traceback
        traceback.print_exc()
    finally:
        conn.close()


if __name__ == "__main__":
    update_admin_password()

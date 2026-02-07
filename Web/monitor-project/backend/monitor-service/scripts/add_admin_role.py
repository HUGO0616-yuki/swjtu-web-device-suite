"""
给用户添加管理员权限
"""
import sys
import os

# 添加项目根目录到Python路径
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from sqlalchemy import create_engine, text
from app.config import settings

def add_admin_role(username: str):
    """给指定用户添加管理员角色"""
    # 创建数据库连接
    engine = create_engine(settings.DATABASE_URL, echo=True)

    with engine.connect() as conn:
        # 查询用户ID
        user_result = conn.execute(text(
            "SELECT id, username FROM users WHERE username = :username"
        ), {"username": username}).fetchone()

        if not user_result:
            print(f"❌ 用户 '{username}' 不存在")
            return False

        user_id = user_result[0]

        # 查询管理员角色ID
        role_result = conn.execute(text(
            "SELECT id, code FROM roles WHERE code = 'admin'"
        )).fetchone()

        if not role_result:
            print("❌ 管理员角色不存在，请先运行初始化脚本")
            return False

        role_id = role_result[0]

        # 检查用户是否已有管理员角色
        existing = conn.execute(text(
            "SELECT * FROM user_roles WHERE user_id = :user_id AND role_id = :role_id"
        ), {"user_id": user_id, "role_id": role_id}).fetchone()

        if existing:
            print(f"✅ 用户 '{username}' 已经有管理员角色")
            return True

        # 添加管理员角色
        conn.execute(text(
            "INSERT INTO user_roles (user_id, role_id) VALUES (:user_id, :role_id)"
        ), {"user_id": user_id, "role_id": role_id})

        conn.commit()

        # 验证
        check_result = conn.execute(text("""
            SELECT u.username, r.name as role_name, r.code as role_code
            FROM user_roles ur
            JOIN users u ON ur.user_id = u.id
            JOIN roles r ON ur.role_id = r.id
            WHERE u.username = :username
        """), {"username": username}).fetchall()

        print(f"\n✅ 成功给用户 '{username}' 添加管理员角色")
        print(f"\n用户 '{username}' 当前的所有角色：")
        for row in check_result:
            print(f"  - {row.role_name} ({row.role_code})")

        return True

if __name__ == '__main__':
    if len(sys.argv) < 2:
        print("用法: python add_admin_role.py <username>")
        print("示例: python add_admin_role.py testuser")
        sys.exit(1)

    username = sys.argv[1]
    try:
        add_admin_role(username)
    except Exception as e:
        print(f"❌ 添加角色失败: {str(e)}")
        import traceback
        traceback.print_exc()

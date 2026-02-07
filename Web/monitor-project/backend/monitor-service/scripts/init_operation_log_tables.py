"""
初始化操作日志表
"""
import sys
import os

# 添加项目根目录到路径
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from app.database import SessionLocal, engine
from app.models.operation_log import OperationLog


def init_operation_log_tables():
    """初始化操作日志表"""
    print("[INFO] 开始初始化操作日志表...")

    db = SessionLocal()

    try:
        # 创建表
        OperationLog.metadata.create_all(bind=engine)
        print("[SUCCESS] 操作日志表创建成功")

        # 测试插入一条日志
        test_log = OperationLog(
            user_id=1,
            username="admin",
            operation="create",
            module="operation_log",
            description="初始化操作日志表",
            method="POST",
            url="/api/v1/operation-logs",
            ip_address="127.0.0.1",
            user_agent="Python Script",
            response_status=200,
            execution_time=100
        )
        db.add(test_log)
        db.commit()
        print("[SUCCESS] 测试日志插入成功")

        # 查询验证
        count = db.query(OperationLog).count()
        print(f"[INFO] 当前操作日志数量: {count}")

        print("\n[SUCCESS] 操作日志表初始化完成!")

    except Exception as e:
        print(f"[ERROR] 初始化失败: {e}")
        import traceback
        traceback.print_exc()
        db.rollback()
    finally:
        db.close()


if __name__ == "__main__":
    init_operation_log_tables()

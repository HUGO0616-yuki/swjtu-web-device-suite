"""
数据库优化脚本

添加索引、优化连接池配置
"""
import sys
import os

# 添加项目根目录到路径
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from app.database import engine, SessionLocal, Base
from sqlalchemy import text, inspect
from app.models.user import User, Role, UserRole, LoginLog
from app.models.operation_log import OperationLog
from app.models.device import Device, DeviceConfig, DeviceLocation, DeviceState
from app.models.process import ProcessConfig, ProcessState, ProcessEvent
from app.models.data import DeviceData, DeviceDataStats
from app.models.alert import AlertRule, AlertRecord, AlertDedup, NotificationRecord
from app.models.command import DeviceCommand


def show_existing_indexes():
    """显示现有索引"""
    print("\n" + "=" * 60)
    print("  现有索引检查")
    print("=" * 60)

    inspector = inspect(engine)

    # 获取所有表
    tables = inspector.get_table_names()

    for table in sorted(tables):
        indexes = inspector.get_indexes(table)
        if indexes:
            print(f"\n表: {table}")
            for idx in indexes:
                columns = ", ".join(idx['column_names'])
                unique = "UNIQUE " if idx['unique'] else ""
                print(f"  - {unique}{idx['name']}: ({columns})")
        else:
            print(f"\n表: {table} - 无索引")


def create_optimized_indexes():
    """创建优化的索引"""
    print("\n" + "=" * 60)
    print("  检查缺失的性能优化索引")
    print("=" * 60)

    db = SessionLocal()
    inspector = inspect(engine)

    # 定义需要的索引
    required_indexes = {
        'users': ['idx_users_username', 'idx_users_email', 'idx_users_phone', 'idx_users_status_created', 'idx_users_last_login'],
        'devices': ['idx_devices_name', 'idx_devices_type', 'idx_devices_status', 'idx_devices_last_heartbeat'],
        'device_data': ['idx_device_data_device_time', 'idx_device_data_metric_time', 'idx_device_data_time_range', 'idx_device_data_latest_query'],
        'device_data_stats': ['idx_data_stats_device_metric_time', 'idx_data_stats_date'],
        'operation_logs': ['idx_operation_logs_user_time', 'idx_operation_logs_operation_time', 'idx_operation_logs_module_time', 'idx_operation_logs_status_time'],
        'process_states': ['idx_process_states_device', 'idx_process_states_name', 'idx_process_states_status', 'idx_process_states_updated'],
        'process_events': ['idx_process_events_device_time', 'idx_process_events_device_latest', 'idx_process_events_type_time'],
        'device_commands': ['idx_device_commands_device_status', 'idx_device_commands_status_created', 'idx_device_commands_device_latest'],
        'alert_records': ['idx_alert_records_source_time', 'idx_alert_records_rule_time', 'idx_alert_records_status_time', 'idx_alert_records_severity_time', 'idx_alert_records_latest'],
    }

    # 定义缺失索引的创建语句（不含IF NOT EXISTS）
    index_sqls = {
        # users表索引
        'idx_users_username': "CREATE INDEX idx_users_username ON users(username)",
        'idx_users_email': "CREATE INDEX idx_users_email ON users(email)",
        'idx_users_phone': "CREATE INDEX idx_users_phone ON users(phone)",
        'idx_users_status_created': "CREATE INDEX idx_users_status_created ON users(status, created_at)",
        'idx_users_last_login': "CREATE INDEX idx_users_last_login ON users(last_login_at)",

        # devices表索引
        'idx_devices_name': "CREATE INDEX idx_devices_name ON devices(name)",
        'idx_devices_type': "CREATE INDEX idx_devices_type ON devices(type)",

        # device_data表索引
        'idx_device_data_device_time': "CREATE INDEX idx_device_data_device_time ON device_data(device_id, timestamp)",
        'idx_device_data_metric_time': "CREATE INDEX idx_device_data_metric_time ON device_data(metric_name, timestamp)",
        'idx_device_data_time_range': "CREATE INDEX idx_device_data_time_range ON device_data(timestamp)",
        'idx_device_data_latest_query': "CREATE INDEX idx_device_data_latest_query ON device_data(device_id, data_type, timestamp)",

        # device_data_stats表索引
        'idx_data_stats_device_metric_time': "CREATE INDEX idx_data_stats_device_metric_time ON device_data_stats(device_id, metric_name, period_start)",
        'idx_data_stats_date': "CREATE INDEX idx_data_stats_date ON device_data_stats(period_start)",

        # process_states表索引
        'idx_process_states_device': "CREATE INDEX idx_process_states_device ON process_states(device_id)",
        'idx_process_states_name': "CREATE INDEX idx_process_states_name ON process_states(process_name)",
        'idx_process_states_status': "CREATE INDEX idx_process_states_status ON process_states(is_running)",
        'idx_process_states_updated': "CREATE INDEX idx_process_states_updated ON process_states(collected_at)",

        # process_events表索引
        'idx_process_events_device_time': "CREATE INDEX idx_process_events_device_time ON process_events(device_id, event_at)",
        'idx_process_events_device_latest': "CREATE INDEX idx_process_events_device_latest ON process_events(device_id, id)",
        'idx_process_events_type_time': "CREATE INDEX idx_process_events_type_time ON process_events(event_type, event_at)",

        # device_commands表索引
        'idx_device_commands_device_status': "CREATE INDEX idx_device_commands_device_status ON device_commands(device_id, status)",
        'idx_device_commands_status_created': "CREATE INDEX idx_device_commands_status_created ON device_commands(status, created_at)",
        'idx_device_commands_device_latest': "CREATE INDEX idx_device_commands_device_latest ON device_commands(device_id, id)",

        # alert_records表索引（使用实际的字段名）
        'idx_alert_records_source_time': "CREATE INDEX idx_alert_records_source_time ON alert_records(source_type, source_id, first_fired_at)",
        'idx_alert_records_rule_time': "CREATE INDEX idx_alert_records_rule_time ON alert_records(rule_id, last_fired_at)",
        'idx_alert_records_status_time': "CREATE INDEX idx_alert_records_status_time ON alert_records(status, last_fired_at)",
        'idx_alert_records_severity_time': "CREATE INDEX idx_alert_records_severity_time ON alert_records(severity, last_fired_at)",
        'idx_alert_records_latest': "CREATE INDEX idx_alert_records_latest ON alert_records(last_fired_at, id)",

        # operation_logs表索引
        'idx_operation_logs_user_time': "CREATE INDEX idx_operation_logs_user_time ON operation_logs(user_id, created_at)",
        'idx_operation_logs_operation_time': "CREATE INDEX idx_operation_logs_operation_time ON operation_logs(operation, created_at)",
        'idx_operation_logs_module_time': "CREATE INDEX idx_operation_logs_module_time ON operation_logs(module, created_at)",
        'idx_operation_logs_status_time': "CREATE INDEX idx_operation_logs_status_time ON operation_logs(response_status, created_at)",
    }

    missing_indexes = []

    # 检查每个表的索引
    for table, index_names in required_indexes.items():
        try:
            existing_indexes = inspector.get_indexes(table)
            existing_index_names = [idx['name'] for idx in existing_indexes]

            for index_name in index_names:
                if index_name not in existing_index_names:
                    missing_indexes.append((table, index_name))
                    print(f"  [MISSING] {table}.{index_name}")
                else:
                    print(f"  [EXISTS] {table}.{index_name}")
        except Exception as e:
            print(f"  [ERROR] 无法检查表 {table}: {e}")

    # 创建缺失的索引
    if missing_indexes:
        print(f"\n需要创建 {len(missing_indexes)} 个缺失索引...")
        created_count = 0

        for table, index_name in missing_indexes:
            if index_name in index_sqls:
                sql = index_sqls[index_name]
                try:
                    db.execute(text(sql))
                    db.commit()
                    created_count += 1
                    print(f"  [OK] 创建索引: {index_name}")
                except Exception as e:
                    db.rollback()
                    if "Duplicate" in str(e):
                        print(f"  [SKIP] 索引已存在: {index_name}")
                    else:
                        print(f"  [ERROR] 创建索引失败 {index_name}: {e}")

        print(f"\n[SUCCESS] 创建了 {created_count} 个索引")
    else:
        print("\n[INFO] 所有必要索引已存在")

    db.close()


def analyze_table_sizes():
    """分析表大小"""
    print("\n" + "=" * 60)
    print("  表大小分析")
    print("=" * 60)

    db = SessionLocal()

    try:
        # 查询表大小
        result = db.execute(text("""
            SELECT
                table_name AS 'Table',
                ROUND(((data_length + index_length) / 1024 / 1024), 2) AS 'Size (MB)',
                table_rows AS 'Rows'
            FROM information_schema.TABLES
            WHERE table_schema = DATABASE()
            ORDER BY (data_length + index_length) DESC
            LIMIT 20
        """))

        print(f"\n{'Table':<30} {'Size (MB)':<12} {'Rows':<10}")
        print("-" * 55)
        for row in result:
            print(f"{row[0]:<30} {row[1]:<12} {row[2] or 0:<10}")

    except Exception as e:
        print(f"\n[ERROR] 查询表大小失败: {e}")
    finally:
        db.close()


def optimize_connection_pool():
    """优化连接池配置"""
    print("\n" + "=" * 60)
    print("  数据库连接池配置建议")
    print("=" * 60)

    current_config = """
当前配置:
- pool_pre_ping: True (已启用)
- pool_recycle: 3600 (1小时)
- echo: DEBUG模式打印SQL
"""

    recommended_config = """
推荐配置:
- pool_size: 10-20 (连接池大小)
- max_overflow: 20-40 (最大溢出连接数)
- pool_recycle: 3600 (1小时回收，避免MySQL超时)
- pool_pre_ping: True (连接前检查有效性)
- pool_timeout: 30 (获取连接超时30秒)
- connect_args: {"charset": "utf8mb4"} (字符集)

预估工时: 4小时
支持设备数: 40台设备，约40-60并发连接
"""

    print(current_config)
    print(recommended_config)


def create_query_optimization_guide():
    """创建查询优化指南"""
    print("\n" + "=" * 60)
    print("  查询优化指南")
    print("=" * 60)

    optimizations = [
        "1. 使用select_from / join避免N+1查询",
        "2. 使用only()获取需要的字段",
        "3. 使用paginate()而不是offset()大数据分页",
        "4. 使用bulk_insert_mappings()批量插入",
        "5. 添加复合索引用于常见查询组合",
        "6. 使用explain()分析慢查询",
        "7. 避免在循环中执行查询",
        "8. 使用session.execute()原生SQL处理复杂查询",
    ]

    print("\n建议优化项:")
    for opt in optimizations:
        print(f"  - {opt}")


def main():
    """主函数"""
    print("=" * 60)
    print("  数据库性能优化")
    print("=" * 60)

    # 1. 显示现有索引
    show_existing_indexes()

    # 2. 创建优化索引
    create_optimized_indexes()

    # 3. 分析表大小
    analyze_table_sizes()

    # 4. 连接池优化建议
    optimize_connection_pool()

    # 5. 查询优化指南
    create_query_optimization_guide()

    print("\n" + "=" * 60)
    print("  优化完成!")
    print("=" * 60)
    print("\n下一步: 更新database.py配置连接池参数")


if __name__ == "__main__":
    try:
        main()
    except Exception as e:
        print(f"\n[ERROR] 优化失败: {e}")
        import traceback
        traceback.print_exc()

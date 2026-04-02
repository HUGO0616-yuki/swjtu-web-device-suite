#!/usr/bin/env python3
"""
数据库迁移管理脚本
用法:
    python scripts/migrate.py status       # 查看迁移状态
    python scripts/migrate.py up           # 执行所有待处理迁移
    python scripts/migrate.py up <version> # 执行到指定版本
    python scripts/migrate.py down <version> # 回滚到指定版本
    python scripts/migrate.py reset        # 重置所有迁移（危险操作）
"""
import os
import sys
import hashlib
import time
from pathlib import Path
from datetime import datetime
from typing import Optional, List, Tuple

# 添加项目路径
sys.path.insert(0, str(Path(__file__).parent.parent / "backend" / "shared-service"))

try:
    import pymysql
    from pymysql.cursors import DictCursor
except ImportError:
    print("错误: 请安装 pymysql: pip install pymysql")
    sys.exit(1)


class MigrationConfig:
    """迁移配置"""

    # 从环境变量或使用默认值
    DB_HOST = os.getenv("DB_HOST", "localhost")
    DB_PORT = int(os.getenv("DB_PORT", "3308"))
    DB_USER = os.getenv("DB_USER", "root")
    DB_PASSWORD = os.getenv("DB_PASSWORD", "root")

    _default_migrations_dir = Path(__file__).parent.parent / "sql" / "migrations"
    _container_migrations_dir = Path("/app/sql/migrations")
    _legacy_container_migrations_dir = Path("/app/migrations")
    MIGRATIONS_DIR = next(
        (
            candidate for candidate in (
                _default_migrations_dir,
                _container_migrations_dir,
                _legacy_container_migrations_dir,
            )
            if candidate.exists()
        ),
        _default_migrations_dir
    )

    # 迁移执行顺序
    DATABASES = ["document_db", "document_shared_db"]


class Migration:
    """迁移记录"""

    def __init__(self, version: str, name: str, file_path: Path):
        self.version = version
        self.name = name
        self.file_path = file_path
        self.checksum = self._calculate_checksum()

    def _calculate_checksum(self) -> str:
        """计算文件SHA256校验和"""
        if not self.file_path.exists():
            return ""
        with open(self.file_path, "rb") as f:
            return hashlib.sha256(f.read()).hexdigest()

    def read_sql(self) -> str:
        """读取SQL内容"""
        if not self.file_path.exists():
            raise FileNotFoundError(f"迁移文件不存在: {self.file_path}")
        with open(self.file_path, "r", encoding="utf-8") as f:
            return f.read()


class MigrationRunner:
    """迁移执行器"""

    IGNORABLE_ERROR_CODES = {
        1060,  # Duplicate column name
        1061,  # Duplicate key name
        1068,  # Multiple primary key defined
        1091,  # Can't drop/check that doesn't exist
        1826,  # Duplicate foreign key constraint name
    }

    def __init__(self, config: MigrationConfig = None):
        self.config = config or MigrationConfig()
        self.connection = None

    def connect(self, database: str = None):
        """连接数据库"""
        kwargs = {
            "host": self.config.DB_HOST,
            "port": self.config.DB_PORT,
            "user": self.config.DB_USER,
            "password": self.config.DB_PASSWORD,
            "charset": "utf8mb4",
            "cursorclass": DictCursor
        }
        if database:
            kwargs["database"] = database

        self.connection = pymysql.connect(**kwargs)
        return self.connection

    def _select_database(self, database: str) -> None:
        """切换当前连接使用的数据库"""
        if not self.connection:
            raise RuntimeError("数据库连接尚未建立")
        self.connection.select_db(database)

    def close(self):
        """关闭连接"""
        if self.connection:
            self.connection.close()
            self.connection = None

    def get_applied_migrations(self, database: str) -> dict:
        """获取已应用的迁移"""
        self.connect(database)

        # 确保迁移表存在
        self._ensure_migration_table(database)

        with self.connection.cursor() as cursor:
            cursor.execute("""
                SELECT version, name, executed_at, status, checksum
                FROM schema_migrations
                ORDER BY version
            """)
            rows = cursor.fetchall()

        self.close()

        return {row["version"]: row for row in rows}

    def get_all_applied_migrations(self) -> dict[str, dict]:
        """获取所有数据库的迁移状态"""
        return {
            database: self.get_applied_migrations(database)
            for database in self.config.DATABASES
        }

    def _ensure_migration_table(self, database: str):
        """确保迁移表存在"""
        self._select_database(database)
        with self.connection.cursor() as cursor:
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS schema_migrations (
                    id BIGINT AUTO_INCREMENT PRIMARY KEY,
                    version VARCHAR(50) NOT NULL UNIQUE,
                    name VARCHAR(255) NOT NULL,
                    executed_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
                    execution_time_ms INT NULL,
                    status ENUM('success', 'failed', 'rolled_back') NOT NULL DEFAULT 'success',
                    checksum VARCHAR(64) NULL,
                    notes TEXT NULL
                ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci
            """)
        self.connection.commit()

    def _record_migration_status(
        self,
        migration: Migration,
        status: str,
        execution_time_ms: Optional[int] = None,
        notes: Optional[str] = None,
    ) -> None:
        """在所有业务库中记录统一的迁移状态"""
        for database in self.config.DATABASES:
            self._ensure_migration_table(database)
            with self.connection.cursor() as cursor:
                cursor.execute("""
                    INSERT INTO schema_migrations
                    (version, name, execution_time_ms, status, checksum, notes)
                    VALUES (%s, %s, %s, %s, %s, %s)
                    ON DUPLICATE KEY UPDATE
                    executed_at = NOW(),
                    execution_time_ms = VALUES(execution_time_ms),
                    status = VALUES(status),
                    checksum = VALUES(checksum),
                    notes = VALUES(notes)
                """, (
                    migration.version,
                    migration.name,
                    execution_time_ms,
                    status,
                    migration.checksum,
                    notes,
                ))
        self.connection.commit()

    def discover_migrations(self) -> List[Migration]:
        """发现所有迁移文件"""
        migrations = []
        migrations_dir = self.config.MIGRATIONS_DIR

        if not migrations_dir.exists():
            print(f"警告: 迁移目录不存在: {migrations_dir}")
            return migrations

        for sql_file in sorted(migrations_dir.glob("*.sql")):
            if sql_file.stem.endswith("_rollback"):
                continue

            # 解析版本号和名称
            # 格式: 000_migration_table.sql
            filename = sql_file.stem
            parts = filename.split("_", 1)
            version = parts[0]
            name = parts[1] if len(parts) > 1 else filename

            migrations.append(Migration(version, name, sql_file))

        return sorted(migrations, key=lambda m: m.version)

    def get_pending_migrations(self) -> List[Tuple[Migration, bool]]:
        """获取待处理的迁移

        Returns:
            List of (migration, needs_run) tuples
        """
        all_migrations = self.discover_migrations()
        applied_by_database = self.get_all_applied_migrations()

        result = []
        for migration in all_migrations:
            needs_run = any(
                migration.version not in applied
                or applied[migration.version]["status"] == "failed"
                for applied in applied_by_database.values()
            )

            result.append((migration, needs_run))

        return result

    def apply_migration(self, migration: Migration) -> bool:
        """应用单个迁移"""
        print(f"  应用迁移: {migration.version} - {migration.name}")

        self.connect()
        for database in self.config.DATABASES:
            self._ensure_migration_table(database)

        sql_content = migration.read_sql()
        start_time = time.time()

        try:
            # 执行SQL（支持多条语句）
            with self.connection.cursor() as cursor:
                # 分割SQL语句
                statements = self._split_sql_statements(sql_content)

                for statement in statements:
                    statement = statement.strip()
                    if statement and not statement.startswith("--"):
                        try:
                            cursor.execute(statement)
                        except pymysql.MySQLError as exc:
                            error_code = exc.args[0] if exc.args else None
                            if error_code in self.IGNORABLE_ERROR_CODES:
                                print(f"    跳过已存在的结构变更: {exc}")
                                continue
                            raise

            # 记录迁移
            execution_time = int((time.time() - start_time) * 1000)
            self._record_migration_status(
                migration,
                status="success",
                execution_time_ms=execution_time,
                notes=None,
            )
            print(f"    ✓ 成功 ({execution_time}ms)")
            return True

        except Exception as e:
            self.connection.rollback()
            self._record_migration_status(
                migration,
                status="failed",
                execution_time_ms=None,
                notes=str(e),
            )
            print(f"    ✗ 失败: {e}")
            return False

        finally:
            self.close()

    def _split_sql_statements(self, sql: str) -> List[str]:
        """分割SQL语句（处理USE语句等）"""
        statements = []
        current = []

        for line in sql.split("\n"):
            line = line.strip()

            # 跳过空行和注释
            if not line or line.startswith("--"):
                continue

            current.append(line)

            # 检测语句结束
            if line.endswith(";"):
                statements.append("\n".join(current))
                current = []

        # 添加最后未结束的语句
        if current:
            statements.append("\n".join(current))

        return statements

    def run_up(self, target_version: str = None):
        """执行所有待处理的迁移"""
        print("\n=== 数据库迁移 ===\n")

        pending = self.get_pending_migrations()
        to_run = [m for m, needs_run in pending if needs_run]

        if not to_run:
            print("  没有待处理的迁移")
            return True

        # 如果指定了目标版本，只执行到该版本
        if target_version:
            to_run = [m for m in to_run if m.version <= target_version]

        for migration in to_run:
            success = self.apply_migration(migration)
            if not success:
                print(f"\n迁移中断于版本 {migration.version}")
                return False

        print("\n=== 迁移完成 ===\n")
        return True

    def show_status(self):
        """显示迁移状态"""
        print("\n=== 迁移状态 ===\n")

        all_migrations = self.discover_migrations()

        for database in self.config.DATABASES:
            print(f"\n数据库: {database}")
            print("-" * 70)
            print(f"{'版本':<10} {'名称':<30} {'状态':<12} {'执行时间'}")
            print("-" * 70)

            applied = self.get_applied_migrations(database)

            for migration in all_migrations:
                if migration.version in applied:
                    record = applied[migration.version]
                    status = record["status"]
                    exec_time = f"{record['execution_time_ms']}ms" if record['execution_time_ms'] else "N/A"
                    print(f"{migration.version:<10} {migration.name[:28]:<30} {status:<12} {exec_time}")
                else:
                    print(f"{migration.version:<10} {migration.name[:28]:<30} {'待执行':<12} {'-'}")

        print()


def main():
    """主入口"""
    if len(sys.argv) < 2:
        print(__doc__)
        sys.exit(0)

    command = sys.argv[1]
    runner = MigrationRunner()

    if command == "status":
        runner.show_status()

    elif command == "up":
        target = sys.argv[2] if len(sys.argv) > 2 else None
        success = runner.run_up(target)
        sys.exit(0 if success else 1)

    elif command == "down":
        print("警告: 回滚功能尚未实现")
        sys.exit(1)

    elif command == "reset":
        print("警告: 重置功能危险，尚未实现")
        sys.exit(1)

    else:
        print(f"未知命令: {command}")
        print(__doc__)
        sys.exit(1)


if __name__ == "__main__":
    main()

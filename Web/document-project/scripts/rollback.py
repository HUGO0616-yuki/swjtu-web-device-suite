#!/usr/bin/env python3
"""
数据库回滚脚本
用法:
    python scripts/rollback.py list              # 列出可回滚的迁移
    python scripts/rollback.py run <version>     # 执行指定版本的回滚
    python scripts/rollback.py run-all           # 执行所有回滚脚本
"""
import os
import sys
import time
from pathlib import Path
from typing import List, Optional

# 添加项目路径
sys.path.insert(0, str(Path(__file__).parent.parent / "backend" / "shared-service"))

try:
    import pymysql
    from pymysql.cursors import DictCursor
except ImportError:
    print("错误: 请安装 pymysql: pip install pymysql")
    sys.exit(1)


class RollbackConfig:
    """回滚配置"""

    DB_HOST = os.getenv("DB_HOST", "localhost")
    DB_PORT = int(os.getenv("DB_PORT", "3308"))
    DB_USER = os.getenv("DB_USER", "root")
    DB_PASSWORD = os.getenv("DB_PASSWORD", "root")

    MIGRATIONS_DIR = Path(__file__).parent.parent / "sql" / "migrations"
    DATABASES = ["document_db", "document_shared_db"]


class RollbackScript:
    """回滚脚本"""

    def __init__(self, version: str, file_path: Path):
        self.version = version
        self.file_path = file_path

    @property
    def name(self) -> str:
        return self.file_path.stem

    def read_sql(self) -> str:
        if not self.file_path.exists():
            raise FileNotFoundError(f"回滚文件不存在: {self.file_path}")
        with open(self.file_path, "r", encoding="utf-8") as f:
            return f.read()


class RollbackRunner:
    """回滚执行器"""

    def __init__(self, config: RollbackConfig = None):
        self.config = config or RollbackConfig()
        self.connection = None

    def connect(self, database: str = None):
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

    def close(self):
        if self.connection:
            self.connection.close()
            self.connection = None

    def discover_rollback_scripts(self) -> List[RollbackScript]:
        """发现所有回滚脚本"""
        scripts = []
        migrations_dir = self.config.MIGRATIONS_DIR

        if not migrations_dir.exists():
            print(f"警告: 迁移目录不存在: {migrations_dir}")
            return scripts

        for sql_file in sorted(migrations_dir.glob("*_rollback.sql")):
            # 解析版本号: 003_rollback.sql -> 003
            filename = sql_file.stem
            version = filename.replace("_rollback", "")
            scripts.append(RollbackScript(version, sql_file))

        return sorted(scripts, key=lambda s: s.version, reverse=True)

    def list_available_rollbacks(self):
        """列出可用的回滚脚本"""
        scripts = self.discover_rollback_scripts()

        print("\n=== 可用回滚脚本 ===\n")
        if not scripts:
            print("没有可用的回滚脚本")
            return

        print(f"{'版本':<10} {'文件名':<40}")
        print("-" * 50)
        for script in scripts:
            print(f"{script.version:<10} {script.file_path.name:<40}")
        print()

    def run_rollback(self, version: str, confirm: bool = True):
        """执行指定版本的回滚"""
        scripts = self.discover_rollback_scripts()
        target = next((s for s in scripts if s.version == version), None)

        if not target:
            print(f"错误: 找不到版本 {version} 的回滚脚本")
            return False

        if confirm:
            print(f"\n警告: 即将执行回滚脚本 {target.file_path.name}")
            print("此操作可能会删除数据，请确保已备份数据库!")
            response = input("确认继续? (yes/no): ")
            if response.lower() != "yes":
                print("已取消")
                return False

        print(f"\n执行回滚: {version}")
        sql_content = target.read_sql()

        # 按数据库执行
        for database in self.config.DATABASES:
            print(f"  数据库: {database}")
            self.connect(database)

            try:
                with self.connection.cursor() as cursor:
                    # 分割并执行SQL语句
                    statements = self._split_sql_statements(sql_content)

                    for statement in statements:
                        statement = statement.strip()
                        if statement and not statement.startswith("--"):
                            # 跳过 USE 语句（已连接到正确的数据库）
                            if statement.upper().startswith("USE "):
                                continue
                            cursor.execute(statement)

                self.connection.commit()
                print(f"    ✓ 成功")

            except Exception as e:
                self.connection.rollback()
                print(f"    ✗ 失败: {e}")
                return False

            finally:
                self.close()

        # 更新迁移记录
        self._mark_migration_as_rolled_back(version)

        print(f"\n回滚 {version} 完成!")
        return True

    def _mark_migration_as_rolled_back(self, version: str):
        """标记迁移为已回滚"""
        for database in self.config.DATABASES:
            self.connect(database)
            try:
                with self.connection.cursor() as cursor:
                    cursor.execute("""
                        UPDATE schema_migrations
                        SET status = 'rolled_back'
                        WHERE version = %s
                    """, (version,))
                self.connection.commit()
            except Exception:
                pass  # 表可能不存在
            finally:
                self.close()

    def _split_sql_statements(self, sql: str) -> List[str]:
        """分割SQL语句"""
        statements = []
        current = []

        for line in sql.split("\n"):
            line = line.strip()

            if not line or line.startswith("--"):
                continue

            current.append(line)

            if line.endswith(";"):
                statements.append("\n".join(current))
                current = []

        if current:
            statements.append("\n".join(current))

        return statements


def main():
    if len(sys.argv) < 2:
        print(__doc__)
        sys.exit(0)

    command = sys.argv[1]
    runner = RollbackRunner()

    if command == "list":
        runner.list_available_rollbacks()

    elif command == "run":
        if len(sys.argv) < 3:
            print("错误: 请指定要回滚的版本")
            print("用法: python scripts/rollback.py run <version>")
            sys.exit(1)
        version = sys.argv[2]
        success = runner.run_rollback(version)
        sys.exit(0 if success else 1)

    elif command == "run-all":
        scripts = runner.discover_rollback_scripts()
        print(f"\n警告: 将执行 {len(scripts)} 个回滚脚本")
        response = input("确认继续? (yes/no): ")
        if response.lower() != "yes":
            print("已取消")
            sys.exit(0)

        for script in scripts:
            success = runner.run_rollback(script.version, confirm=False)
            if not success:
                print(f"\n回滚中断于版本 {script.version}")
                sys.exit(1)

        print("\n所有回滚完成!")

    else:
        print(f"未知命令: {command}")
        print(__doc__)
        sys.exit(1)


if __name__ == "__main__":
    main()

import unittest
import shutil
from pathlib import Path

from scripts.preflight_check import EXIT_CODES, run


VALID_ENV = """\
APP_ENV=production
DEBUG=false
SECRET_KEY=abcdefghijklmnopqrstuvwxyz123456
CORS_ORIGINS=https://docs.example.com
MYSQL_ROOT_PASSWORD=strong-root-password
MYSQL_PASSWORD=shared-password
DOCUMENT_DB_PASSWORD=document-password
ALLOW_DEV_VERIFICATION_CODE_EXPOSURE=false
ALLOW_IN_MEMORY_CACHE_FALLBACK=false
MYSQL_DATA_DIR={base}/mysql
REDIS_DATA_DIR={base}/redis
SHARED_LOG_DIR={base}/logs/shared
DOCUMENT_LOG_DIR={base}/logs/document
UPLOAD_TMP_DIR={base}/tmp/uploads
DISK1_HOST_PATH={base}/disks/disk1
DISK2_HOST_PATH={base}/disks/disk2
DISK3_HOST_PATH={base}/disks/disk3
DISK4_HOST_PATH={base}/disks/disk4
DISK5_HOST_PATH={base}/disks/disk5
DISK6_HOST_PATH={base}/disks/disk6
BOOTSTRAP_ADMIN_USERNAME=
BOOTSTRAP_ADMIN_PASSWORD=
BOOTSTRAP_ROOT_USERNAME=
BOOTSTRAP_ROOT_PASSWORD=
SMOKE_USERNAME=
SMOKE_PASSWORD=
SMOKE_ADMIN_USERNAME=
SMOKE_ADMIN_PASSWORD=
SMOKE_BACKUP_DISK_ID=
SMOKE_RUN_BACKUP_RESTORE=false
SMOKE_RUN_NOTIFICATION_FLOW=false
SMOKE_AUTO_PROVISION=false
"""


class PreflightCheckTests(unittest.TestCase):
    def setUp(self) -> None:
        self.base = Path(__file__).resolve().parent / ".tmp_preflight"
        if self.base.exists():
            shutil.rmtree(self.base, ignore_errors=True)
        self.base.mkdir(parents=True, exist_ok=True)
        for relative in [
            "mysql",
            "redis",
            "logs",
            "logs/shared",
            "logs/document",
            "tmp",
            "tmp/uploads",
            "disks",
            "disks/disk1",
            "disks/disk2",
            "disks/disk3",
            "disks/disk4",
            "disks/disk5",
            "disks/disk6",
        ]:
            (self.base / relative).mkdir(parents=True, exist_ok=True)

    def tearDown(self) -> None:
        shutil.rmtree(self.base, ignore_errors=True)

    def write_env(self, content: str) -> Path:
        env_path = self.base / "production.env"
        env_path.write_text(content, encoding="utf-8")
        return env_path

    def test_run_returns_success_for_valid_env(self) -> None:
        env_path = self.write_env(VALID_ENV.format(base=self.base.as_posix()))
        exit_code, report = run(env_path)

        self.assertEqual(EXIT_CODES["ok"], exit_code)
        self.assertEqual("success", report["status"])
        self.assertEqual([], report["errors"])

    def test_run_detects_placeholder_secret(self) -> None:
        env_content = VALID_ENV.format(base=self.base.as_posix()).replace(
            "abcdefghijklmnopqrstuvwxyz123456",
            "CHANGE_ME_TO_A_RANDOM_SECRET_WITH_32_PLUS_CHARS",
        )
        env_path = self.write_env(env_content)

        exit_code, report = run(env_path)

        self.assertEqual(EXIT_CODES["validation_failed"], exit_code)
        self.assertEqual("failure", report["status"])
        self.assertTrue(any("SECRET_KEY" in message for message in report["errors"]))

    def test_run_detects_debug_enabled(self) -> None:
        env_content = VALID_ENV.format(base=self.base.as_posix()).replace("DEBUG=false", "DEBUG=true")
        env_path = self.write_env(env_content)

        exit_code, report = run(env_path)

        self.assertEqual(EXIT_CODES["validation_failed"], exit_code)
        self.assertTrue(any("DEBUG" in message for message in report["errors"]))

    def test_run_detects_localhost_cors_origin(self) -> None:
        env_content = VALID_ENV.format(base=self.base.as_posix()).replace(
            "https://docs.example.com",
            "http://localhost:3002",
        )
        env_path = self.write_env(env_content)

        exit_code, report = run(env_path)

        self.assertEqual(EXIT_CODES["validation_failed"], exit_code)
        self.assertTrue(any("CORS_ORIGINS" in message for message in report["errors"]))

    def test_run_detects_missing_env_file(self) -> None:
        missing_path = self.base / "missing.env"
        exit_code, report = run(missing_path)

        self.assertEqual(EXIT_CODES["missing_env_file"], exit_code)
        self.assertEqual("failure", report["status"])
        self.assertTrue(any("环境文件不存在" in message for message in report["errors"]))

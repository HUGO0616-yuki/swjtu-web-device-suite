import shutil
import unittest
from pathlib import Path
from unittest.mock import patch

from scripts.create_predeploy_snapshot import EXIT_CODES, create_snapshot


class CreatePredeploySnapshotTests(unittest.TestCase):
    def setUp(self) -> None:
        self.root_dir = Path(__file__).resolve().parent.parent
        self.temp_dir = Path(__file__).resolve().parent / ".tmp_predeploy_snapshot"
        if self.temp_dir.exists():
            shutil.rmtree(self.temp_dir, ignore_errors=True)
        self.temp_dir.mkdir(parents=True, exist_ok=True)
        self.env_file = self.temp_dir / "production.env"
        self.env_file.write_text(
            "\n".join([
                "COMPOSE_PROJECT_NAME=document-project",
                "MYSQL_ROOT_PASSWORD=strong-root-password",
            ]),
            encoding="utf-8",
        )

    def tearDown(self) -> None:
        shutil.rmtree(self.temp_dir, ignore_errors=True)

    def test_create_snapshot_skips_when_mysql_not_running(self) -> None:
        with patch("scripts.create_predeploy_snapshot.is_mysql_running", return_value=False):
            exit_code, report = create_snapshot(
                root_dir=self.root_dir,
                env_file=self.env_file,
                report_dir=self.temp_dir,
            )

        self.assertEqual(EXIT_CODES["ok"], exit_code)
        self.assertEqual("skipped", report["status"])
        self.assertFalse(report["mysql_running"])

    def test_create_snapshot_reports_failure_when_dump_fails(self) -> None:
        class Result:
            returncode = 1
            stderr = "mysqldump failed"

        with patch("scripts.create_predeploy_snapshot.is_mysql_running", return_value=True), \
             patch("scripts.create_predeploy_snapshot.subprocess.run", return_value=Result()):
            exit_code, report = create_snapshot(
                root_dir=self.root_dir,
                env_file=self.env_file,
                report_dir=self.temp_dir,
            )

        self.assertEqual(EXIT_CODES["snapshot_failed"], exit_code)
        self.assertEqual("failure", report["status"])
        self.assertIn("mysqldump failed", report["error"])

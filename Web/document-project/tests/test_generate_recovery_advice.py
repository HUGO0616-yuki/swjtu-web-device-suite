import shutil
import unittest
from pathlib import Path

from scripts.generate_recovery_advice import build_advice, build_markdown, read_reports


class GenerateRecoveryAdviceTests(unittest.TestCase):
    def setUp(self) -> None:
        self.report_dir = Path(__file__).resolve().parent / ".tmp_recovery_advice"
        if self.report_dir.exists():
            shutil.rmtree(self.report_dir, ignore_errors=True)
        self.report_dir.mkdir(parents=True, exist_ok=True)

    def tearDown(self) -> None:
        shutil.rmtree(self.report_dir, ignore_errors=True)

    def write_report(self, name: str, content: str) -> None:
        (self.report_dir / name).write_text(content, encoding="utf-8")

    def test_build_advice_recommends_retry_for_preflight(self) -> None:
        self.write_report(
            "deploy_summary.json",
            """
            {
              "gate_passed": false,
              "rollback_recommended": false,
              "failure": {"stage": "preflight", "message": "bad env"}
            }
            """,
        )

        advice = build_advice(
            self.report_dir,
            read_reports(self.report_dir),
            env_file="scripts/deploy/production.env",
        )

        self.assertEqual("retry_recommended", advice["status"])
        self.assertFalse(advice["rollback_recommended"])
        self.assertIn("preflight_check.py", " ".join(advice["verification_commands"]))

    def test_build_advice_recommends_rollback_for_smoke_failure(self) -> None:
        self.write_report(
            "deploy_summary.json",
            """
            {
              "gate_passed": false,
              "rollback_recommended": true,
              "failure": {"stage": "notification_flow", "message": "notification failed"}
            }
            """,
        )

        advice = build_advice(
            self.report_dir,
            read_reports(self.report_dir),
            env_file="scripts/deploy/production.env",
        )

        self.assertEqual("rollback_recommended", advice["status"])
        self.assertTrue(advice["rollback_recommended"])
        self.assertIn("smoke-check", build_markdown(advice))

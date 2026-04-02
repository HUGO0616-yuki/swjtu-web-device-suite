import unittest
import shutil
from pathlib import Path

from scripts.report_summary import build_summary


class ReportSummaryTests(unittest.TestCase):
    def setUp(self) -> None:
        self.report_dir = Path(__file__).resolve().parent / ".tmp_report_summary"
        if self.report_dir.exists():
            shutil.rmtree(self.report_dir, ignore_errors=True)
        self.report_dir.mkdir(parents=True, exist_ok=True)

    def tearDown(self) -> None:
        shutil.rmtree(self.report_dir, ignore_errors=True)

    def test_build_summary_success_when_all_reports_pass(self) -> None:
        summary = build_summary(
            report_dir=self.report_dir,
            shell_stage="complete",
            shell_exit_code=0,
            preflight={"status": "success", "exit_code": 0},
            smoke={"status": "success", "exit_code": 0},
        )

        self.assertEqual("success", summary["status"])
        self.assertTrue(summary["gate_passed"])
        self.assertFalse(summary["rollback_recommended"])
        self.assertIsNone(summary["failure"]["stage"])

    def test_build_summary_prefers_preflight_failure_stage(self) -> None:
        summary = build_summary(
            report_dir=self.report_dir,
            shell_stage="preflight",
            shell_exit_code=12,
            preflight={"status": "failure", "exit_code": 12, "errors": ["bad env"]},
            smoke=None,
        )

        self.assertEqual("failure", summary["status"])
        self.assertFalse(summary["gate_passed"])
        self.assertEqual("preflight", summary["failure"]["stage"])
        self.assertEqual("bad env", summary["failure"]["message"])
        self.assertFalse(summary["rollback_recommended"])

    def test_build_summary_uses_smoke_error_stage(self) -> None:
        summary = build_summary(
            report_dir=self.report_dir,
            shell_stage="smoke",
            shell_exit_code=27,
            preflight={"status": "success", "exit_code": 0},
            smoke={
                "status": "failure",
                "exit_code": 27,
                "error": {"stage": "notification_flow", "message": "notification failed"},
            },
        )

        self.assertEqual("failure", summary["status"])
        self.assertEqual("notification_flow", summary["failure"]["stage"])
        self.assertEqual("notification failed", summary["failure"]["message"])
        self.assertTrue(summary["rollback_recommended"])

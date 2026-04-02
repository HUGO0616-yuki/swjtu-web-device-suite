import shutil
import unittest
from pathlib import Path

from scripts.render_deploy_summary import build_markdown, gate_failed, read_reports


class RenderDeploySummaryTests(unittest.TestCase):
    def setUp(self) -> None:
        self.report_dir = Path(__file__).resolve().parent / ".tmp_render_summary"
        if self.report_dir.exists():
            shutil.rmtree(self.report_dir, ignore_errors=True)
        self.report_dir.mkdir(parents=True, exist_ok=True)

    def tearDown(self) -> None:
        shutil.rmtree(self.report_dir, ignore_errors=True)

    def write_report(self, name: str, content: str) -> None:
        (self.report_dir / name).write_text(content, encoding="utf-8")

    def test_build_markdown_includes_failure_section(self) -> None:
        self.write_report(
            "deploy_summary.json",
            """
            {
              "status": "failure",
              "gate_passed": false,
              "rollback_recommended": true,
              "shell": {"stage": "smoke", "exit_code": 27},
              "failure": {"stage": "notification_flow", "message": "notification failed"}
            }
            """,
        )
        self.write_report(
            "preflight.json",
            """
            {"status": "success", "errors": []}
            """,
        )
        self.write_report(
            "smoke.json",
            """
            {
              "status": "failure",
              "steps": [{"stage": "notification_flow", "status": "failure", "message": "notification failed"}],
              "warnings": [{"message": "cleanup failed"}]
            }
            """,
        )

        markdown = build_markdown(self.report_dir, read_reports(self.report_dir))

        self.assertIn("Deployment Gate Summary", markdown)
        self.assertIn("notification_flow", markdown)
        self.assertIn("cleanup failed", markdown)

    def test_gate_failed_returns_true_when_summary_missing(self) -> None:
        self.assertTrue(gate_failed(None))

    def test_gate_failed_returns_false_when_gate_passes(self) -> None:
        self.assertFalse(gate_failed({"gate_passed": True}))

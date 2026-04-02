#!/usr/bin/env python3
"""
Render deployment report artifacts into a GitHub Actions-friendly markdown summary.

Usage:
    python scripts/render_deploy_summary.py --report-dir PATH
    python scripts/render_deploy_summary.py --report-dir PATH --write-step-summary PATH
    python scripts/render_deploy_summary.py --report-dir PATH --fail-on-gate
"""
from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path
from typing import Any


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(add_help=True)
    parser.add_argument("--report-dir", required=True)
    parser.add_argument("--write-step-summary", default="")
    parser.add_argument("--fail-on-gate", action="store_true")
    return parser.parse_args(argv)


def load_json(path: Path) -> dict[str, Any] | None:
    if not path.exists():
        return None
    return json.loads(path.read_text(encoding="utf-8"))


def read_reports(report_dir: Path) -> dict[str, dict[str, Any] | None]:
    return {
        "deploy_summary": load_json(report_dir / "deploy_summary.json"),
        "preflight": load_json(report_dir / "preflight.json"),
        "smoke": load_json(report_dir / "smoke.json"),
    }


def status_icon(status: str | None) -> str:
    if status == "success":
        return "OK"
    if status == "failure":
        return "FAIL"
    return "WARN"


def report_status(report: dict[str, Any] | None) -> str:
    if report is None:
        return "missing"
    return str(report.get("status", "unknown"))


def build_markdown(report_dir: Path, reports: dict[str, dict[str, Any] | None]) -> str:
    summary = reports["deploy_summary"]
    preflight = reports["preflight"]
    smoke = reports["smoke"]

    overall_status = report_status(summary)
    gate_passed = bool((summary or {}).get("gate_passed"))
    rollback_recommended = bool((summary or {}).get("rollback_recommended"))
    failure = (summary or {}).get("failure") or {}
    shell = (summary or {}).get("shell") or {}

    lines = [
        "# Deployment Gate Summary",
        "",
        f"- Report dir: `{report_dir}`",
        f"- Overall: `{status_icon(overall_status)} {overall_status}`",
        f"- Gate passed: `{gate_passed}`",
        f"- Rollback recommended: `{rollback_recommended}`",
        f"- Shell stage: `{shell.get('stage', 'unknown')}`",
        f"- Shell exit code: `{shell.get('exit_code', 'unknown')}`",
    ]

    if failure.get("stage") or failure.get("message"):
        lines.extend([
            "",
            "## Failure",
            "",
            f"- Stage: `{failure.get('stage')}`",
            f"- Message: `{failure.get('message')}`",
        ])

    lines.extend([
        "",
        "## Reports",
        "",
        f"- `preflight.json`: `{status_icon(report_status(preflight))} {report_status(preflight)}`",
        f"- `smoke.json`: `{status_icon(report_status(smoke))} {report_status(smoke)}`",
        f"- `deploy_summary.json`: `{status_icon(overall_status)} {overall_status}`",
    ])

    if preflight and preflight.get("errors"):
        lines.extend([
            "",
            "## Preflight Errors",
            "",
        ])
        for item in preflight.get("errors", []):
            lines.append(f"- {item}")

    smoke_steps = (smoke or {}).get("steps") or []
    if smoke_steps:
        lines.extend([
            "",
            "## Smoke Steps",
            "",
            "| Stage | Status | Message |",
            "| --- | --- | --- |",
        ])
        for step in smoke_steps:
            lines.append(
                f"| `{step.get('stage', 'unknown')}` | `{step.get('status', 'unknown')}` | {step.get('message', '')} |"
            )

    smoke_warnings = (smoke or {}).get("warnings") or []
    if smoke_warnings:
        lines.extend([
            "",
            "## Warnings",
            "",
        ])
        for warning in smoke_warnings:
            lines.append(f"- {warning.get('message', '')}")

    return "\n".join(lines) + "\n"


def write_step_summary(markdown: str, output_path: str) -> None:
    if not output_path:
        return
    target = Path(output_path)
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(markdown, encoding="utf-8")


def gate_failed(summary: dict[str, Any] | None) -> bool:
    if summary is None:
        return True
    return not bool(summary.get("gate_passed"))


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)
    report_dir = Path(args.report_dir)
    reports = read_reports(report_dir)
    markdown = build_markdown(report_dir, reports)

    print(markdown)

    output_path = args.write_step_summary or os.getenv("GITHUB_STEP_SUMMARY", "")
    write_step_summary(markdown, output_path)

    if args.fail_on_gate and gate_failed(reports["deploy_summary"]):
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))

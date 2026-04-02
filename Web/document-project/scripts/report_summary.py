#!/usr/bin/env python3
"""
Merge deployment report artifacts into a single CI/CD-friendly summary.

Usage:
    python scripts/report_summary.py --report-dir PATH --json-out PATH \
        --shell-stage STAGE --shell-exit-code CODE
"""
from __future__ import annotations

import argparse
import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


ROLLOUT_STAGES = {
    "infrastructure",
    "bootstrap_db",
    "start_services",
    "health",
    "smoke",
}


def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(add_help=True)
    parser.add_argument("--report-dir", required=True)
    parser.add_argument("--json-out", required=True)
    parser.add_argument("--shell-stage", default="unknown")
    parser.add_argument("--shell-exit-code", type=int, default=0)
    return parser.parse_args(argv)


def load_json(path: Path) -> dict[str, Any] | None:
    if not path.exists():
        return None
    return json.loads(path.read_text(encoding="utf-8"))


def report_status(report: dict[str, Any] | None) -> str:
    if report is None:
        return "missing"
    return str(report.get("status", "unknown"))


def report_exit_code(report: dict[str, Any] | None) -> int | None:
    if report is None:
        return None
    value = report.get("exit_code")
    return int(value) if value is not None else None


def derive_gate_status(
    *,
    shell_exit_code: int,
    preflight: dict[str, Any] | None,
    smoke: dict[str, Any] | None,
) -> tuple[str, bool]:
    preflight_ok = report_status(preflight) == "success"
    smoke_ok = report_status(smoke) == "success"

    if shell_exit_code == 0 and preflight_ok and smoke_ok:
        return "success", True
    return "failure", False


def derive_failure_stage(
    *,
    shell_exit_code: int,
    shell_stage: str,
    preflight: dict[str, Any] | None,
    smoke: dict[str, Any] | None,
) -> str | None:
    if shell_exit_code == 0:
        return None

    if report_status(preflight) == "failure":
        return "preflight"
    if report_status(smoke) == "failure":
        error = smoke.get("error") if smoke else None
        if isinstance(error, dict) and error.get("stage"):
            return str(error["stage"])
        return "smoke"
    return shell_stage or "unknown"


def derive_rollback_recommendation(
    *,
    shell_exit_code: int,
    shell_stage: str,
    preflight: dict[str, Any] | None,
) -> bool:
    if shell_exit_code == 0:
        return False
    if report_status(preflight) != "success":
        return False
    return shell_stage in ROLLOUT_STAGES


def build_summary(
    *,
    report_dir: Path,
    shell_stage: str,
    shell_exit_code: int,
    preflight: dict[str, Any] | None,
    smoke: dict[str, Any] | None,
) -> dict[str, Any]:
    status, gate_passed = derive_gate_status(
        shell_exit_code=shell_exit_code,
        preflight=preflight,
        smoke=smoke,
    )
    failure_stage = derive_failure_stage(
        shell_exit_code=shell_exit_code,
        shell_stage=shell_stage,
        preflight=preflight,
        smoke=smoke,
    )
    rollback_recommended = derive_rollback_recommendation(
        shell_exit_code=shell_exit_code,
        shell_stage=shell_stage,
        preflight=preflight,
    )

    return {
        "script": "report_summary",
        "timestamp": utc_now(),
        "status": status,
        "gate_passed": gate_passed,
        "rollback_recommended": rollback_recommended,
        "shell": {
            "stage": shell_stage,
            "exit_code": shell_exit_code,
        },
        "reports": {
            "report_dir": str(report_dir),
            "preflight": {
                "path": str(report_dir / "preflight.json"),
                "status": report_status(preflight),
                "exit_code": report_exit_code(preflight),
            },
            "smoke": {
                "path": str(report_dir / "smoke.json"),
                "status": report_status(smoke),
                "exit_code": report_exit_code(smoke),
            },
        },
        "failure": {
            "stage": failure_stage,
            "message": (
                (smoke or {}).get("error", {}).get("message")
                if failure_stage and report_status(smoke) == "failure" and isinstance((smoke or {}).get("error"), dict)
                else ((preflight or {}).get("errors", [None])[0] if failure_stage == "preflight" else None)
            ),
        },
    }


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)
    report_dir = Path(args.report_dir)
    report_dir.mkdir(parents=True, exist_ok=True)

    preflight = load_json(report_dir / "preflight.json")
    smoke = load_json(report_dir / "smoke.json")
    summary = build_summary(
        report_dir=report_dir,
        shell_stage=args.shell_stage,
        shell_exit_code=args.shell_exit_code,
        preflight=preflight,
        smoke=smoke,
    )

    output_path = Path(args.json_out)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")

    if summary["status"] == "success":
        print(f"[OK] deployment summary written: {output_path}")
    else:
        print(f"[ERROR] deployment summary written: {output_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

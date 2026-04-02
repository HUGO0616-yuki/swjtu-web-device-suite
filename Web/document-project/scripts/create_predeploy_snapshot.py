#!/usr/bin/env python3
"""
Create a pre-deploy MySQL snapshot when an existing stack is already running.

Usage:
    python scripts/create_predeploy_snapshot.py --env-file PATH --report-dir PATH
    python scripts/create_predeploy_snapshot.py --env-file PATH --report-dir PATH --json-out PATH
"""
from __future__ import annotations

import argparse
import json
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


EXIT_CODES = {
    "ok": 0,
    "snapshot_failed": 41,
}


def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(add_help=True)
    parser.add_argument("--env-file", required=True)
    parser.add_argument("--report-dir", required=True)
    parser.add_argument("--json-out", default="")
    return parser.parse_args(argv)


def load_env_file(path: Path) -> dict[str, str]:
    values: dict[str, str] = {}
    for raw_line in path.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        values[key.strip()] = value.strip()
    return values


def compose_base_command(*, root_dir: Path, env_file: Path, project_name: str) -> list[str]:
    return [
        "docker",
        "compose",
        "-p",
        project_name,
        "--env-file",
        str(env_file),
        "-f",
        str(root_dir / "docker-compose.yml"),
        "-f",
        str(root_dir / "compose.production.yml"),
    ]


def run_command(command: list[str], *, capture_output: bool = True) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        command,
        check=False,
        text=True,
        capture_output=capture_output,
    )


def is_mysql_running(compose_cmd: list[str]) -> bool:
    result = run_command([*compose_cmd, "ps", "--status", "running", "--services", "mysql"])
    if result.returncode != 0:
        return False
    return "mysql" in (result.stdout or "").split()


def escape_single_quotes(value: str) -> str:
    return value.replace("'", "'\"'\"'")


def build_report(
    *,
    env_file: Path,
    report_dir: Path,
    status: str,
    mysql_running: bool,
    snapshot_file: str | None,
    snapshot_size_bytes: int | None,
    project_name: str,
    message: str,
    error: str | None = None,
) -> dict[str, Any]:
    return {
        "script": "create_predeploy_snapshot",
        "timestamp": utc_now(),
        "status": status,
        "env_file": str(env_file),
        "report_dir": str(report_dir),
        "project_name": project_name,
        "mysql_running": mysql_running,
        "snapshot_file": snapshot_file,
        "snapshot_size_bytes": snapshot_size_bytes,
        "message": message,
        "error": error,
    }


def write_json(path: str, payload: dict[str, Any]) -> None:
    if not path:
        return
    target = Path(path)
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")


def create_snapshot(
    *,
    root_dir: Path,
    env_file: Path,
    report_dir: Path,
) -> tuple[int, dict[str, Any]]:
    values = load_env_file(env_file)
    project_name = values.get("COMPOSE_PROJECT_NAME", "document-project")
    mysql_password = values.get("MYSQL_ROOT_PASSWORD", "").strip()
    compose_cmd = compose_base_command(root_dir=root_dir, env_file=env_file, project_name=project_name)

    if not is_mysql_running(compose_cmd):
        report = build_report(
            env_file=env_file,
            report_dir=report_dir,
            status="skipped",
            mysql_running=False,
            snapshot_file=None,
            snapshot_size_bytes=None,
            project_name=project_name,
            message="mysql service not running, predeploy snapshot skipped",
        )
        return EXIT_CODES["ok"], report

    snapshot_dir = report_dir / "predeploy-snapshots"
    snapshot_dir.mkdir(parents=True, exist_ok=True)
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    snapshot_file = snapshot_dir / f"mysql_predeploy_{timestamp}.sql"
    dump_command = [
        *compose_cmd,
        "exec",
        "-T",
        "mysql",
        "sh",
        "-lc",
        f"MYSQL_PWD='{escape_single_quotes(mysql_password)}' mysqldump -uroot --databases document_db document_shared_db",
    ]

    with snapshot_file.open("w", encoding="utf-8") as file_obj:
        result = subprocess.run(
            dump_command,
            check=False,
            text=True,
            stdout=file_obj,
            stderr=subprocess.PIPE,
        )

    if result.returncode != 0:
        snapshot_file.unlink(missing_ok=True)
        report = build_report(
            env_file=env_file,
            report_dir=report_dir,
            status="failure",
            mysql_running=True,
            snapshot_file=None,
            snapshot_size_bytes=None,
            project_name=project_name,
            message="predeploy snapshot failed",
            error=(result.stderr or "").strip() or "mysqldump failed",
        )
        return EXIT_CODES["snapshot_failed"], report

    report = build_report(
        env_file=env_file,
        report_dir=report_dir,
        status="success",
        mysql_running=True,
        snapshot_file=str(snapshot_file),
        snapshot_size_bytes=snapshot_file.stat().st_size,
        project_name=project_name,
        message="predeploy snapshot created",
    )
    return EXIT_CODES["ok"], report


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)
    root_dir = Path(__file__).resolve().parent.parent
    env_file = Path(args.env_file)
    report_dir = Path(args.report_dir)
    report_dir.mkdir(parents=True, exist_ok=True)
    json_out = args.json_out or str(report_dir / "predeploy_snapshot.json")

    exit_code, report = create_snapshot(
        root_dir=root_dir,
        env_file=env_file,
        report_dir=report_dir,
    )
    write_json(json_out, report)

    if report["status"] == "success":
        print(f"[OK] {report['message']}: {report['snapshot_file']}")
    elif report["status"] == "skipped":
        print(f"[INFO] {report['message']}")
    else:
        print(f"[ERROR] {report['message']}: {report.get('error')}")

    return exit_code


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))

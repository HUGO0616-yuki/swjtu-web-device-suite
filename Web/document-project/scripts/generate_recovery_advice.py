#!/usr/bin/env python3
"""
Generate rollback/recovery advice from deployment report artifacts.

Usage:
    python scripts/generate_recovery_advice.py --report-dir PATH --json-out PATH
    python scripts/generate_recovery_advice.py --report-dir PATH --append-step-summary PATH
"""
from __future__ import annotations

import argparse
import json
import os
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(add_help=True)
    parser.add_argument("--report-dir", required=True)
    parser.add_argument("--json-out", default="")
    parser.add_argument("--append-step-summary", default="")
    parser.add_argument("--env-file", default="scripts/deploy/production.env")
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


def status_for_advice(summary: dict[str, Any] | None) -> str:
    if summary is None:
        return "manual_review"
    if summary.get("gate_passed"):
        return "no_action_required"
    if summary.get("rollback_recommended"):
        return "rollback_recommended"
    return "retry_recommended"


def stage_specific_actions(stage: str | None, *, env_file: str) -> tuple[list[str], list[str], list[str]]:
    if stage == "preflight":
        return (
            [
                f"修正 `{env_file}` 中的缺失项、弱密钥或非法 CORS 配置。",
                "重新执行预检查，确认 `preflight.json.status == success`。",
            ],
            [
                f"python scripts/preflight_check.py {env_file}",
            ],
            [
                "此阶段未进入应用启动，不建议回滚，优先修配置后重试。",
            ],
        )

    if stage in {"pull", "build", "infrastructure", "bootstrap_db", "start_services", "health"}:
        return (
            [
                "先保留当前报告目录，确认失败是否发生在新版本完全接管流量之前。",
                "检查容器状态、镜像构建结果和服务日志，必要时切回上一版镜像或代码。",
                "若数据库结构已变更，先在测试环境验证回滚 SQL，再进行人工回滚。",
            ],
            [
                f"docker compose --env-file {env_file} -f docker-compose.yml -f compose.production.yml ps",
                f"docker compose --env-file {env_file} -f docker-compose.yml -f compose.production.yml logs --tail=200 shared-service",
                f"docker compose --env-file {env_file} -f docker-compose.yml -f compose.production.yml logs --tail=200 document-service",
            ],
            [
                "若生产流量已切到本次版本且健康检查失败，优先执行版本回退。",
            ],
        )

    if stage in {"smoke", "upload", "backup_restore", "notification_flow"}:
        return (
            [
                "将本次发布判定为业务验收失败，先冻结继续发布动作。",
                "对照 `smoke.json.error.stage` 修复对应链路；若当前版本已承载流量，按 Runbook 进入人工回滚判断。",
                "修复后重新执行最小 smoke-check，确认关键链路恢复。",
            ],
            [
                f"python scripts/smoke_check.py --json-out {Path('.deploy-reports') / 'manual-smoke.json'}",
                f"docker compose --env-file {env_file} -f docker-compose.yml -f compose.production.yml logs --tail=200 document-service",
            ],
            [
                "业务 smoke 失败通常意味着版本不满足上线要求；若已接流量，应优先准备回滚。",
            ],
        )

    if stage == "cleanup":
        return (
            [
                "业务链路可能已经通过，先确认仅为测试资源清理失败。",
                "手工清理临时文档、测试项目和临时文件夹，再重新执行 smoke-check。",
            ],
            [
                f"python scripts/smoke_check.py --json-out {Path('.deploy-reports') / 'manual-smoke.json'}",
            ],
            [
                "此阶段通常不需要回滚，但要确认没有遗留脏测试数据。",
            ],
        )

    return (
        [
            "根据 `deploy_summary.json.failure.stage` 和容器日志进行人工排查。",
            "在未确认数据库兼容性前，不要直接执行破坏性回滚。",
        ],
        [
            f"docker compose --env-file {env_file} -f docker-compose.yml -f compose.production.yml ps",
        ],
        [
            "当前阶段无法自动归类，建议人工评估后再决定是否回滚。",
        ],
    )


def build_advice(
    report_dir: Path,
    reports: dict[str, dict[str, Any] | None],
    *,
    env_file: str,
) -> dict[str, Any]:
    summary = reports["deploy_summary"] or {}
    failure = summary.get("failure") or {}
    failure_stage = failure.get("stage")
    immediate_actions, verification_commands, notes = stage_specific_actions(failure_stage, env_file=env_file)
    advice_status = status_for_advice(reports["deploy_summary"])

    return {
        "script": "generate_recovery_advice",
        "timestamp": utc_now(),
        "status": advice_status,
        "report_dir": str(report_dir),
        "failure_stage": failure_stage,
        "failure_message": failure.get("message"),
        "rollback_recommended": bool(summary.get("rollback_recommended")),
        "gate_passed": bool(summary.get("gate_passed")),
        "immediate_actions": immediate_actions,
        "verification_commands": verification_commands,
        "notes": notes,
        "references": [
            "docs/DEPLOY_RUNBOOK.md",
            "docs/DEPLOY_REPORTS.md",
        ],
    }


def build_markdown(advice: dict[str, Any]) -> str:
    lines = [
        "## Recovery Advice",
        "",
        f"- Status: `{advice.get('status')}`",
        f"- Failure stage: `{advice.get('failure_stage')}`",
        f"- Failure message: `{advice.get('failure_message')}`",
        f"- Rollback recommended: `{advice.get('rollback_recommended')}`",
        "",
        "### Immediate Actions",
        "",
    ]
    for item in advice.get("immediate_actions", []):
        lines.append(f"- {item}")

    commands = advice.get("verification_commands", [])
    if commands:
        lines.extend([
            "",
            "### Verification Commands",
            "",
        ])
        for command in commands:
            lines.append(f"- `{command}`")

    notes = advice.get("notes", [])
    if notes:
        lines.extend([
            "",
            "### Notes",
            "",
        ])
        for note in notes:
            lines.append(f"- {note}")

    return "\n".join(lines) + "\n"


def write_json(path: str, payload: dict[str, Any]) -> None:
    if not path:
        return
    target = Path(path)
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")


def append_step_summary(markdown: str, output_path: str) -> None:
    if not output_path:
        return
    target = Path(output_path)
    target.parent.mkdir(parents=True, exist_ok=True)
    with target.open("a", encoding="utf-8") as file_obj:
        if target.stat().st_size > 0:
            file_obj.write("\n")
        file_obj.write(markdown)


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)
    report_dir = Path(args.report_dir)
    reports = read_reports(report_dir)
    advice = build_advice(report_dir, reports, env_file=args.env_file)
    markdown = build_markdown(advice)

    print(markdown)
    write_json(args.json_out, advice)

    output_path = args.append_step_summary or os.getenv("GITHUB_STEP_SUMMARY", "")
    append_step_summary(markdown, output_path)
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))

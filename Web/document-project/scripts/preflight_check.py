#!/usr/bin/env python3
"""
Deployment preflight checks for the document project.

Usage:
    python scripts/preflight_check.py [path/to/production.env] [--json-out PATH]
"""
from __future__ import annotations

import argparse
import json
import sys
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import urlparse


REQUIRED_KEYS = [
    "APP_ENV",
    "SECRET_KEY",
    "MYSQL_ROOT_PASSWORD",
    "MYSQL_PASSWORD",
    "DOCUMENT_DB_PASSWORD",
    "MYSQL_DATA_DIR",
    "REDIS_DATA_DIR",
    "SHARED_LOG_DIR",
    "DOCUMENT_LOG_DIR",
    "UPLOAD_TMP_DIR",
    "DISK1_HOST_PATH",
    "DISK2_HOST_PATH",
    "DISK3_HOST_PATH",
    "DISK4_HOST_PATH",
    "DISK5_HOST_PATH",
    "DISK6_HOST_PATH",
]

OPTIONAL_PAIRED_KEYS = [
    ("BOOTSTRAP_ADMIN_USERNAME", "BOOTSTRAP_ADMIN_PASSWORD"),
    ("BOOTSTRAP_ROOT_USERNAME", "BOOTSTRAP_ROOT_PASSWORD"),
    ("SMOKE_USERNAME", "SMOKE_PASSWORD"),
    ("SMOKE_ADMIN_USERNAME", "SMOKE_ADMIN_PASSWORD"),
]

EXIT_CODES = {
    "ok": 0,
    "missing_env_file": 11,
    "validation_failed": 12,
    "unexpected_error": 19,
}

LOCAL_ORIGIN_HOSTS = {"localhost", "127.0.0.1", "0.0.0.0"}
PLACEHOLDER_PASSWORDS = {
    "document_root_password",
    "document_shared_password",
    "document_password",
    "change_me",
    "password",
    "root",
}


def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


def parse_args(argv: list[str]) -> argparse.Namespace:
    parser = argparse.ArgumentParser(add_help=True)
    parser.add_argument("env_file", nargs="?", default="scripts/deploy/production.env")
    parser.add_argument("--json-out", dest="json_out", default="")
    return parser.parse_args(argv)


def write_json(path: str, payload: dict) -> None:
    if not path:
        return
    target = Path(path)
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")


def load_env_file(env_file: Path) -> dict[str, str]:
    values: dict[str, str] = {}
    for raw_line in env_file.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        values[key.strip()] = value.strip()
    return values


def ensure(condition: bool, message: str, errors: list[str]) -> None:
    if not condition:
        errors.append(message)


def parse_bool(value: str) -> bool:
    return value.strip().lower() in {"1", "true", "yes", "on"}


def parse_list(value: str) -> list[str]:
    raw = value.strip()
    if not raw:
        return []
    try:
        parsed = json.loads(raw)
    except json.JSONDecodeError:
        return [item.strip() for item in raw.split(",") if item.strip()]
    if isinstance(parsed, list):
        return [str(item).strip() for item in parsed if str(item).strip()]
    return [raw]


def is_local_origin(origin: str) -> bool:
    normalized = origin.strip()
    if not normalized:
        return False
    if normalized == "*":
        return True
    parsed = urlparse(normalized if "://" in normalized else f"http://{normalized}")
    return (parsed.hostname or "").lower() in LOCAL_ORIGIN_HOSTS


def validate_env(values: dict[str, str], env_file: Path) -> list[str]:
    errors: list[str] = []

    for key in REQUIRED_KEYS:
        ensure(bool(values.get(key, "").strip()), f"缺少必填配置: {key}", errors)

    secret_key = values.get("SECRET_KEY", "").strip()
    ensure(len(secret_key) >= 32, "SECRET_KEY 长度至少需要 32 位", errors)
    ensure(
        secret_key != "CHANGE_ME_TO_A_RANDOM_SECRET_WITH_32_PLUS_CHARS",
        "SECRET_KEY 仍是示例占位值",
        errors,
    )

    app_env = values.get("APP_ENV", "").strip().lower()
    ensure(app_env == "production", "APP_ENV 应设置为 production", errors)
    ensure(not parse_bool(values.get("DEBUG", "false")), "生产环境 DEBUG 必须关闭", errors)

    cors_origins = parse_list(values.get("CORS_ORIGINS", ""))
    ensure(bool(cors_origins), "生产环境必须显式配置 CORS_ORIGINS", errors)
    if cors_origins:
        ensure(not any(is_local_origin(origin) for origin in cors_origins), "生产环境禁止使用 localhost/127.0.0.1/* 作为 CORS_ORIGINS", errors)

    for password_key in ("MYSQL_ROOT_PASSWORD", "MYSQL_PASSWORD", "DOCUMENT_DB_PASSWORD"):
        password = values.get(password_key, "").strip()
        ensure(len(password) >= 12, f"{password_key} 长度至少需要 12 位", errors)
        ensure(password.lower() not in PLACEHOLDER_PASSWORDS, f"{password_key} 仍是示例占位值或弱密码", errors)

    ensure(
        not parse_bool(values.get("ALLOW_IN_MEMORY_CACHE_FALLBACK", "false")),
        "生产环境禁止开启 ALLOW_IN_MEMORY_CACHE_FALLBACK",
        errors,
    )
    ensure(
        not parse_bool(values.get("ALLOW_DEV_VERIFICATION_CODE_EXPOSURE", "false")),
        "生产环境禁止开启 ALLOW_DEV_VERIFICATION_CODE_EXPOSURE",
        errors,
    )

    for username_key, password_key in OPTIONAL_PAIRED_KEYS:
        username = values.get(username_key, "").strip()
        password = values.get(password_key, "").strip()
        ensure(
            (not username and not password) or (username and password),
            f"{username_key} 与 {password_key} 必须同时配置或同时留空",
            errors,
        )
        if password:
            ensure(len(password) >= 12, f"{password_key} 长度至少需要 12 位", errors)

    smoke_project_id = values.get("SMOKE_PROJECT_ID", "").strip()
    smoke_folder_id = values.get("SMOKE_FOLDER_ID", "").strip()
    ensure(
        (not smoke_project_id and not smoke_folder_id) or (smoke_project_id and smoke_folder_id),
        "SMOKE_PROJECT_ID 与 SMOKE_FOLDER_ID 必须同时配置或同时留空",
        errors,
    )
    if smoke_project_id:
        ensure(smoke_project_id.isdigit(), "SMOKE_PROJECT_ID 必须是正整数", errors)
    if smoke_folder_id:
        ensure(smoke_folder_id.isdigit(), "SMOKE_FOLDER_ID 必须是正整数", errors)

    smoke_backup_disk_id = values.get("SMOKE_BACKUP_DISK_ID", "").strip()
    if smoke_backup_disk_id:
        ensure(smoke_backup_disk_id.isdigit(), "SMOKE_BACKUP_DISK_ID 必须是正整数", errors)

    smoke_run_backup_restore = values.get("SMOKE_RUN_BACKUP_RESTORE", "").strip().lower()
    if smoke_run_backup_restore in {"1", "true", "yes"}:
        ensure(
            bool(smoke_project_id and smoke_folder_id),
            "开启 SMOKE_RUN_BACKUP_RESTORE 时必须配置 SMOKE_PROJECT_ID 和 SMOKE_FOLDER_ID",
            errors,
        )
        ensure(
            bool(values.get("SMOKE_ADMIN_USERNAME", "").strip() and values.get("SMOKE_ADMIN_PASSWORD", "").strip()),
            "开启 SMOKE_RUN_BACKUP_RESTORE 时必须配置 SMOKE_ADMIN_USERNAME 和 SMOKE_ADMIN_PASSWORD",
            errors,
        )

    smoke_run_notification_flow = values.get("SMOKE_RUN_NOTIFICATION_FLOW", "").strip().lower()
    if smoke_run_notification_flow in {"1", "true", "yes"}:
        ensure(
            bool(smoke_project_id and smoke_folder_id) or values.get("SMOKE_AUTO_PROVISION", "").strip().lower() in {"1", "true", "yes"},
            "开启 SMOKE_RUN_NOTIFICATION_FLOW 时必须配置 SMOKE_PROJECT_ID/SMOKE_FOLDER_ID 或开启 SMOKE_AUTO_PROVISION",
            errors,
        )
        ensure(
            bool(values.get("SMOKE_USERNAME", "").strip() and values.get("SMOKE_PASSWORD", "").strip()),
            "开启 SMOKE_RUN_NOTIFICATION_FLOW 时必须配置 SMOKE_USERNAME 和 SMOKE_PASSWORD",
            errors,
        )
        ensure(
            bool(values.get("SMOKE_ADMIN_USERNAME", "").strip() and values.get("SMOKE_ADMIN_PASSWORD", "").strip()),
            "开启 SMOKE_RUN_NOTIFICATION_FLOW 时必须配置 SMOKE_ADMIN_USERNAME 和 SMOKE_ADMIN_PASSWORD",
            errors,
        )
        ensure(
            values.get("SMOKE_USERNAME", "").strip() != values.get("SMOKE_ADMIN_USERNAME", "").strip(),
            "SMOKE_RUN_NOTIFICATION_FLOW 需要不同的普通用户与管理员账号",
            errors,
        )

    smoke_auto_provision = values.get("SMOKE_AUTO_PROVISION", "").strip().lower()
    if smoke_auto_provision in {"1", "true", "yes"}:
        ensure(
            bool(values.get("SMOKE_ADMIN_USERNAME", "").strip() and values.get("SMOKE_ADMIN_PASSWORD", "").strip()),
            "开启 SMOKE_AUTO_PROVISION 时必须配置 SMOKE_ADMIN_USERNAME 和 SMOKE_ADMIN_PASSWORD",
            errors,
        )

    path_keys = [
        "MYSQL_DATA_DIR",
        "REDIS_DATA_DIR",
        "SHARED_LOG_DIR",
        "DOCUMENT_LOG_DIR",
        "UPLOAD_TMP_DIR",
        "DISK1_HOST_PATH",
        "DISK2_HOST_PATH",
        "DISK3_HOST_PATH",
        "DISK4_HOST_PATH",
        "DISK5_HOST_PATH",
        "DISK6_HOST_PATH",
    ]
    env_dir = env_file.parent
    for key in path_keys:
        raw_value = values.get(key, "").strip()
        if not raw_value:
            continue
        path = Path(raw_value)
        if not path.is_absolute():
            path = (env_dir / raw_value).resolve()
        parent = path.parent
        ensure(parent.exists(), f"{key} 的父目录不存在: {parent}", errors)

    return errors


def build_report(
    *,
    env_file: Path,
    status: str,
    exit_code: int,
    errors: list[str] | None = None,
    values: dict[str, str] | None = None,
) -> dict:
    return {
        "script": "preflight_check",
        "timestamp": utc_now(),
        "status": status,
        "exit_code": exit_code,
        "env_file": str(env_file),
        "checks": {
            "required_keys": len(REQUIRED_KEYS),
            "optional_pairs": len(OPTIONAL_PAIRED_KEYS),
        },
        "errors": errors or [],
        "summary": {
            "app_env": values.get("APP_ENV") if values else None,
            "auto_provision": (values or {}).get("SMOKE_AUTO_PROVISION", "false"),
        },
    }


def run(env_file: Path) -> tuple[int, dict]:
    if not env_file.exists():
        return EXIT_CODES["missing_env_file"], build_report(
            env_file=env_file,
            status="failure",
            exit_code=EXIT_CODES["missing_env_file"],
            errors=[f"环境文件不存在: {env_file}"],
        )

    values = load_env_file(env_file)
    errors = validate_env(values, env_file)
    if errors:
        return EXIT_CODES["validation_failed"], build_report(
            env_file=env_file,
            status="failure",
            exit_code=EXIT_CODES["validation_failed"],
            errors=errors,
            values=values,
        )

    return EXIT_CODES["ok"], build_report(
        env_file=env_file,
        status="success",
        exit_code=EXIT_CODES["ok"],
        errors=[],
        values=values,
    )


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv or sys.argv[1:])
    env_path = Path(args.env_file)
    try:
        exit_code, report = run(env_path)
    except Exception as exc:
        exit_code = EXIT_CODES["unexpected_error"]
        report = build_report(
            env_file=env_path,
            status="failure",
            exit_code=exit_code,
            errors=[f"unexpected error: {exc}"],
        )

    write_json(args.json_out, report)

    if report["status"] == "success":
        print(f"[OK] 预检查通过: {env_path}")
    else:
        print("[ERROR] 预检查失败:")
        for item in report["errors"]:
            print(f"  - {item}")

    return exit_code


if __name__ == "__main__":
    raise SystemExit(main())

#!/usr/bin/env python3
from __future__ import annotations

import argparse
import hashlib
import json
import os
import sys
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime, timezone
from pathlib import Path
from uuid import uuid4

SHARED_BASE_URL = os.getenv("SHARED_BASE_URL", "http://127.0.0.1:8011").rstrip("/")
DOCUMENT_BASE_URL = os.getenv("DOCUMENT_BASE_URL", "http://127.0.0.1:8003").rstrip("/")
UI_BASE_URL = os.getenv("UI_BASE_URL", "http://127.0.0.1:3002").rstrip("/")

SMOKE_USERNAME = os.getenv("SMOKE_USERNAME", "").strip()
SMOKE_PASSWORD = os.getenv("SMOKE_PASSWORD", "").strip()
SMOKE_PROJECT_ID = os.getenv("SMOKE_PROJECT_ID", "").strip()
SMOKE_FOLDER_ID = os.getenv("SMOKE_FOLDER_ID", "").strip()
SMOKE_ADMIN_USERNAME = os.getenv("SMOKE_ADMIN_USERNAME", "").strip()
SMOKE_ADMIN_PASSWORD = os.getenv("SMOKE_ADMIN_PASSWORD", "").strip()
SMOKE_BACKUP_DISK_ID = os.getenv("SMOKE_BACKUP_DISK_ID", "").strip()
SMOKE_RUN_BACKUP_RESTORE = os.getenv("SMOKE_RUN_BACKUP_RESTORE", "false").strip().lower() in {"1", "true", "yes"}
SMOKE_RUN_NOTIFICATION_FLOW = os.getenv("SMOKE_RUN_NOTIFICATION_FLOW", "false").strip().lower() in {"1", "true", "yes"}
SMOKE_AUTO_PROVISION = os.getenv("SMOKE_AUTO_PROVISION", "false").strip().lower() in {"1", "true", "yes"}

HOST_PATH_MAP = {
    "/app/uploads": os.getenv("UPLOAD_TMP_DIR", "").strip(),
    "/disk1": os.getenv("DISK1_HOST_PATH", "").strip(),
    "/disk2": os.getenv("DISK2_HOST_PATH", "").strip(),
    "/disk3": os.getenv("DISK3_HOST_PATH", "").strip(),
    "/disk4": os.getenv("DISK4_HOST_PATH", "").strip(),
    "/disk5": os.getenv("DISK5_HOST_PATH", "").strip(),
    "/disk6": os.getenv("DISK6_HOST_PATH", "").strip(),
}

EXIT_CODES = {
    "ok": 0,
    "health": 21,
    "auth": 22,
    "baseline": 23,
    "scope": 24,
    "upload": 25,
    "backup_restore": 26,
    "notification_flow": 27,
    "cleanup": 28,
    "unexpected": 29,
}


class StageError(RuntimeError):
    def __init__(self, stage: str, detail: str):
        super().__init__(detail)
        self.stage = stage
        self.detail = detail
        self.exit_code = EXIT_CODES[stage]


def now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def parse_args(argv: list[str]) -> argparse.Namespace:
    parser = argparse.ArgumentParser()
    parser.add_argument("--json-out", dest="json_out", default="")
    return parser.parse_args(argv)


def write_json(path: str, payload: dict) -> None:
    if not path:
        return
    target = Path(path)
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")


def build_report() -> dict:
    return {
        "script": "smoke_check",
        "timestamp": now_iso(),
        "status": "running",
        "exit_code": None,
        "config": {
            "shared_base_url": SHARED_BASE_URL,
            "document_base_url": DOCUMENT_BASE_URL,
            "ui_base_url": UI_BASE_URL,
            "has_primary_user": bool(SMOKE_USERNAME and SMOKE_PASSWORD),
            "has_admin_user": bool(SMOKE_ADMIN_USERNAME and SMOKE_ADMIN_PASSWORD),
            "smoke_project_id": SMOKE_PROJECT_ID or None,
            "smoke_folder_id": SMOKE_FOLDER_ID or None,
            "run_backup_restore": SMOKE_RUN_BACKUP_RESTORE,
            "run_notification_flow": SMOKE_RUN_NOTIFICATION_FLOW,
            "auto_provision": SMOKE_AUTO_PROVISION,
        },
        "steps": [],
        "warnings": [],
    }


def add_step(report: dict, stage: str, status: str, message: str, details: dict | None = None) -> None:
    report["steps"].append({
        "stage": stage,
        "status": status,
        "message": message,
        "details": details or {},
        "timestamp": now_iso(),
    })


def add_warning(report: dict, message: str, details: dict | None = None) -> None:
    report["warnings"].append({
        "message": message,
        "details": details or {},
        "timestamp": now_iso(),
    })


def request_raw(
    url: str,
    *,
    method: str = "GET",
    data: bytes | None = None,
    token: str | None = None,
    content_type: str | None = None,
    accept: str = "application/json",
) -> tuple[int, dict[str, str], bytes]:
    headers = {"Accept": accept}
    if content_type:
        headers["Content-Type"] = content_type
    if token:
        headers["Authorization"] = f"Bearer {token}"

    request = urllib.request.Request(url, data=data, headers=headers, method=method)
    try:
        with urllib.request.urlopen(request, timeout=15) as response:
            response_headers = {key.lower(): value for key, value in response.headers.items()}
            return response.status, response_headers, response.read()
    except urllib.error.HTTPError as exc:
        response_headers = {key.lower(): value for key, value in exc.headers.items()}
        return exc.code, response_headers, exc.read()


def request_bytes(
    url: str,
    *,
    method: str = "GET",
    data: bytes | None = None,
    token: str | None = None,
    content_type: str | None = None,
    accept: str = "application/json",
) -> tuple[int, bytes]:
    status, _, body = request_raw(
        url,
        method=method,
        data=data,
        token=token,
        content_type=content_type,
        accept=accept,
    )
    return status, body


def request_bytes_with_headers(
    url: str,
    *,
    method: str = "GET",
    data: bytes | None = None,
    token: str | None = None,
    content_type: str | None = None,
    accept: str = "application/json",
) -> tuple[int, dict[str, str], bytes]:
    return request_raw(
        url,
        method=method,
        data=data,
        token=token,
        content_type=content_type,
        accept=accept,
    )


def request_json(
    url: str,
    *,
    method: str = "GET",
    data: dict | None = None,
    token: str | None = None,
    raw_data: bytes | None = None,
    content_type: str | None = None,
    accept: str = "application/json",
) -> tuple[int, object]:
    payload = raw_data
    if data is not None:
        payload = json.dumps(data).encode("utf-8")
        content_type = "application/json"

    status, body = request_bytes(
        url,
        method=method,
        data=payload,
        token=token,
        content_type=content_type,
        accept=accept,
    )
    try:
        return status, json.loads(body.decode("utf-8")) if body else {}
    except json.JSONDecodeError:
        return status, body.decode("utf-8", errors="replace")


def request_json_with_headers(
    url: str,
    *,
    method: str = "GET",
    data: dict | None = None,
    token: str | None = None,
    raw_data: bytes | None = None,
    content_type: str | None = None,
    accept: str = "application/json",
) -> tuple[int, dict[str, str], object]:
    payload = raw_data
    if data is not None:
        payload = json.dumps(data).encode("utf-8")
        content_type = "application/json"

    status, headers, body = request_raw(
        url,
        method=method,
        data=payload,
        token=token,
        content_type=content_type,
        accept=accept,
    )
    try:
        return status, headers, json.loads(body.decode("utf-8")) if body else {}
    except json.JSONDecodeError:
        return status, headers, body.decode("utf-8", errors="replace")


def assert_ok(label: str, status: int, payload: object, *, stage: str, allowed: tuple[int, ...] = (200,)) -> None:
    if status not in allowed:
        raise StageError(stage, f"{label} failed: status={status}, payload={payload}")
    print(f"[OK] {label}")


def assert_request_id(label: str, headers: dict[str, str], *, stage: str) -> str:
    request_id = (headers.get("x-request-id") or "").strip()
    if not request_id:
        raise StageError(stage, f"{label} missing X-Request-ID header")
    print(f"[OK] {label} request id")
    return request_id


def unwrap_success(payload: object, *, stage: str) -> object:
    if isinstance(payload, dict) and "success" in payload:
        if payload.get("success") is not True:
            raise StageError(stage, f"unsuccessful payload: {payload}")
        return payload.get("data")
    return payload


def build_multipart_form_data(fields: dict[str, str], files: list[tuple[str, str, str, bytes]]) -> tuple[str, bytes]:
    boundary = f"----DocumentSmokeBoundary{uuid4().hex}"
    body = bytearray()

    for name, value in fields.items():
        body.extend(f"--{boundary}\r\n".encode("utf-8"))
        body.extend(f'Content-Disposition: form-data; name="{name}"\r\n\r\n'.encode("utf-8"))
        body.extend(str(value).encode("utf-8"))
        body.extend(b"\r\n")

    for field_name, filename, mime_type, content in files:
        body.extend(f"--{boundary}\r\n".encode("utf-8"))
        body.extend(f'Content-Disposition: form-data; name="{field_name}"; filename="{filename}"\r\n'.encode("utf-8"))
        body.extend(f"Content-Type: {mime_type}\r\n\r\n".encode("utf-8"))
        body.extend(content)
        body.extend(b"\r\n")

    body.extend(f"--{boundary}--\r\n".encode("utf-8"))
    return f"multipart/form-data; boundary={boundary}", bytes(body)


def checksum_bytes(content: bytes) -> str:
    return hashlib.sha256(content).hexdigest()


def login(base_url: str, username: str, password: str, *, stage: str) -> tuple[str, dict]:
    status, headers, payload = request_json_with_headers(
        f"{base_url}/api/v1/auth/login",
        method="POST",
        data={"username": username, "password": password},
    )
    assert_ok("auth login", status, payload, stage=stage)
    assert_request_id("auth login", headers, stage=stage)
    data = unwrap_success(payload, stage=stage)
    if not isinstance(data, dict) or not data.get("access_token"):
        raise StageError(stage, "login succeeded but access_token missing")
    return data["access_token"], data


def get_current_user(token: str, *, stage: str) -> dict:
    status, headers, payload = request_json_with_headers(f"{SHARED_BASE_URL}/api/v1/auth/me", token=token)
    assert_ok("auth me", status, payload, stage=stage)
    assert_request_id("auth me", headers, stage=stage)
    data = unwrap_success(payload, stage=stage)
    if not isinstance(data, dict):
        raise StageError(stage, "auth me payload invalid")
    return data


def get_projects(token: str, *, stage: str, page_size: int = 100) -> list[dict]:
    status, payload = request_json(
        f"{DOCUMENT_BASE_URL}/api/v1/projects?{urllib.parse.urlencode({'page': 1, 'page_size': page_size})}",
        token=token,
    )
    assert_ok("document projects", status, payload, stage=stage)
    data = unwrap_success(payload, stage=stage)
    if not isinstance(data, dict):
        raise StageError(stage, "projects payload invalid")
    return data.get("items", []) or []


def get_folder_tree(token: str, project_id: int, *, stage: str) -> list[dict]:
    status, payload = request_json(f"{DOCUMENT_BASE_URL}/api/v1/projects/{project_id}/folders/tree", token=token)
    assert_ok("folder tree", status, payload, stage=stage)
    data = unwrap_success(payload, stage=stage)
    if not isinstance(data, dict):
        raise StageError(stage, "folder tree payload invalid")
    return data.get("folders", []) or []


def flatten_folders(nodes: list[dict]) -> list[dict]:
    result: list[dict] = []
    for node in nodes:
        result.append(node)
        result.extend(flatten_folders(node.get("children") or []))
    return result


def get_disks(token: str, *, stage: str) -> list[dict]:
    status, payload = request_json(f"{DOCUMENT_BASE_URL}/api/v1/disks", token=token)
    assert_ok("disk list", status, payload, stage=stage)
    data = unwrap_success(payload, stage=stage)
    if not isinstance(data, dict):
        raise StageError(stage, "disk list payload invalid")
    return data.get("items", []) or []


def create_project(admin_token: str, disk_id: int, *, stage: str) -> int:
    status, payload = request_json(
        f"{DOCUMENT_BASE_URL}/api/v1/projects",
        method="POST",
        data={
            "name": f"Smoke Project {uuid4().hex[:8]}",
            "description": "automated smoke project",
            "storage_disk_id": disk_id,
        },
        token=admin_token,
    )
    assert_ok("project create", status, payload, stage=stage, allowed=(200, 201))
    data = unwrap_success(payload, stage=stage)
    if not isinstance(data, dict) or not data.get("id"):
        raise StageError(stage, "project create payload missing id")
    return int(data["id"])


def create_folder(admin_token: str, project_id: int, *, stage: str) -> int:
    status, payload = request_json(
        f"{DOCUMENT_BASE_URL}/api/v1/projects/{project_id}/folders",
        method="POST",
        data={
            "name": f"Smoke Folder {uuid4().hex[:8]}",
            "parent_id": None,
            "target_count": 1,
            "cap_count": 5,
            "sort_order": 0,
        },
        token=admin_token,
    )
    assert_ok("folder create", status, payload, stage=stage, allowed=(200, 201))
    data = payload if not isinstance(payload, dict) or "success" not in payload else unwrap_success(payload, stage=stage)
    if not isinstance(data, dict) or not data.get("id"):
        raise StageError(stage, "folder create payload missing id")
    return int(data["id"])


def add_member(admin_token: str, project_id: int, user_id: int, *, stage: str) -> None:
    status, payload = request_json(
        f"{DOCUMENT_BASE_URL}/api/v1/projects/{project_id}/members",
        method="POST",
        data={"user_id": user_id, "role": "member"},
        token=admin_token,
    )
    assert_ok("member add", status, payload, stage=stage)


def delete_folder(admin_token: str, folder_id: int, *, stage: str) -> None:
    status, payload = request_json(
        f"{DOCUMENT_BASE_URL}/api/v1/folders/{folder_id}",
        method="DELETE",
        token=admin_token,
    )
    if status not in {200, 204}:
        raise StageError(stage, f"folder cleanup failed: status={status}, payload={payload}")


def delete_project(admin_token: str, project_id: int, *, stage: str) -> None:
    status, payload = request_json(
        f"{DOCUMENT_BASE_URL}/api/v1/projects/{project_id}",
        method="DELETE",
        token=admin_token,
    )
    if status not in {200, 204}:
        raise StageError(stage, f"project cleanup failed: status={status}, payload={payload}")


def resolve_host_path(container_path: str) -> Path:
    normalized = container_path.replace("\\", "/")
    for prefix, host_root in HOST_PATH_MAP.items():
        if host_root and (normalized == prefix or normalized.startswith(f"{prefix}/")):
            relative = normalized[len(prefix):].lstrip("/")
            host_path = Path(host_root)
            return host_path / Path(relative) if relative else host_path
    raise RuntimeError(f"无法将容器路径映射到宿主机: {container_path}")


def get_notification_snapshot(token: str, *, stage: str, limit: int = 20) -> dict:
    status, headers, payload = request_json_with_headers(
        f"{DOCUMENT_BASE_URL}/api/v1/notifications?{urllib.parse.urlencode({'limit': limit})}",
        token=token,
    )
    assert_ok("notification list", status, payload, stage=stage)
    assert_request_id("notification list", headers, stage=stage)
    data = unwrap_success(payload, stage=stage)
    if not isinstance(data, dict):
        raise StageError(stage, "notification list payload invalid")
    return data


def get_operation_logs(
    token: str,
    *,
    stage: str,
    action: str | None = None,
    page_size: int = 100,
) -> list[dict]:
    params = {"page": 1, "page_size": page_size}
    if action:
        params["action"] = action
    status, headers, payload = request_json_with_headers(
        f"{DOCUMENT_BASE_URL}/api/v1/statistics/logs?{urllib.parse.urlencode(params)}",
        token=token,
    )
    assert_ok("operation log list", status, payload, stage=stage)
    assert_request_id("operation log list", headers, stage=stage)
    data = unwrap_success(payload, stage=stage)
    if not isinstance(data, dict):
        raise StageError(stage, "operation log payload invalid")
    return data.get("items", []) or []


def ensure_operation_log(
    token: str,
    *,
    stage: str,
    action: str,
    resource_id: int,
) -> dict:
    items = get_operation_logs(token, stage=stage, action=action, page_size=100)
    for item in items:
        if item.get("resource_id") == resource_id:
            print(f"[OK] operation log {action}")
            return item
    raise StageError(stage, f"operation log not found for action={action}, resource_id={resource_id}")


def find_notification_for_document(items: list[dict], document_id: int, notification_type: str, action: str | None = None) -> dict | None:
    for item in items:
        if item.get("document_id") == document_id and item.get("type") == notification_type:
            if action is None or item.get("action") == action:
                return item
    return None


def resolve_test_scope(
    report: dict,
    primary_token: str,
    primary_user: dict,
    admin_token: str | None,
    admin_user: dict | None,
) -> tuple[int, int, list[tuple[str, int]], str | None]:
    cleanup_actions: list[tuple[str, int]] = []

    if SMOKE_PROJECT_ID and SMOKE_FOLDER_ID:
        add_step(report, "scope", "success", "using configured project/folder", {
            "project_id": int(SMOKE_PROJECT_ID),
            "folder_id": int(SMOKE_FOLDER_ID),
        })
        return int(SMOKE_PROJECT_ID), int(SMOKE_FOLDER_ID), cleanup_actions, None

    projects = get_projects(primary_token, stage="scope", page_size=100)
    preferred_project = next((project for project in projects if project.get("is_member")), None)
    if preferred_project:
        folder_tree = get_folder_tree(primary_token, int(preferred_project["id"]), stage="scope")
        folders = flatten_folders(folder_tree)
        if folders:
            add_step(report, "scope", "success", "using discovered project/folder", {
                "project_id": int(preferred_project["id"]),
                "folder_id": int(folders[0]["id"]),
                "auto_provisioned": False,
            })
            return int(preferred_project["id"]), int(folders[0]["id"]), cleanup_actions, None

    if not SMOKE_AUTO_PROVISION:
        raise StageError("scope", "未找到可用项目/文件夹，且未开启 SMOKE_AUTO_PROVISION")
    if not admin_token or not admin_user:
        raise StageError("scope", "自动创建测试资源需要管理员账号")
    if "root_super_admin" not in set(admin_user.get("roles", [])):
        raise StageError("scope", "自动创建和清理临时资源需要 root_super_admin 账号")

    disks = get_disks(admin_token, stage="scope")
    active_disk = next((disk for disk in disks if disk.get("is_active")), None)
    if active_disk is None:
        raise StageError("scope", "没有可用的存储硬盘用于自动创建测试项目")

    project_id = create_project(admin_token, int(active_disk["id"]), stage="scope")
    cleanup_actions.append(("project", project_id))
    add_member(admin_token, project_id, int(primary_user["id"]), stage="scope")
    folder_id = create_folder(admin_token, project_id, stage="scope")
    cleanup_actions.append(("folder", folder_id))

    add_step(report, "scope", "success", "auto provisioned project/folder", {
        "project_id": project_id,
        "folder_id": folder_id,
        "auto_provisioned": True,
    })
    return project_id, folder_id, cleanup_actions, admin_token


def run_upload_acceptance(
    report: dict,
    primary_token: str,
    primary_user: dict,
    admin_token: str | None,
    admin_user: dict | None,
) -> None:
    project_id, folder_id, cleanup_actions, cleanup_admin_token = resolve_test_scope(
        report,
        primary_token,
        primary_user,
        admin_token,
        admin_user,
    )

    multipart_type, multipart_body = build_multipart_form_data(
        {
            "title": f"smoke_{uuid4().hex[:8]}",
            "project_id": str(project_id),
            "folder_id": str(folder_id),
            "description": "automated smoke upload",
        },
        [("file", f"smoke_{uuid4().hex[:8]}.txt", "text/plain", f"document smoke payload {uuid4().hex}\n".encode("utf-8"))],
    )

    uploaded_document_id: int | None = None
    cleanup_token = primary_token
    original_checksum: str | None = None
    detail: dict | None = None
    original_error: StageError | None = None
    upload_request_id: str | None = None
    detail_request_id: str | None = None
    download_request_id: str | None = None

    try:
        status, headers, payload = request_json_with_headers(
            f"{DOCUMENT_BASE_URL}/api/v1/uploads/local",
            method="POST",
            raw_data=multipart_body,
            content_type=multipart_type,
            token=primary_token,
        )
        assert_ok("document upload", status, payload, stage="upload")
        upload_request_id = assert_request_id("document upload", headers, stage="upload")
        upload_data = unwrap_success(payload, stage="upload")
        if not isinstance(upload_data, dict) or not upload_data.get("id"):
            raise StageError("upload", "upload response missing document id")
        uploaded_document_id = int(upload_data["id"])

        status, headers, payload = request_json_with_headers(f"{DOCUMENT_BASE_URL}/api/v1/documents/{uploaded_document_id}", token=primary_token)
        assert_ok("document detail", status, payload, stage="upload")
        detail_request_id = assert_request_id("document detail", headers, stage="upload")
        detail = unwrap_success(payload, stage="upload")
        if not isinstance(detail, dict) or not detail.get("file_path"):
            raise StageError("upload", "document detail missing file_path")

        status, headers, downloaded = request_bytes_with_headers(
            f"{DOCUMENT_BASE_URL}/api/v1/documents/{uploaded_document_id}/download",
            token=primary_token,
            accept="application/octet-stream",
        )
        assert_ok("document download", status, downloaded, stage="upload")
        download_request_id = assert_request_id("document download", headers, stage="upload")
        original_checksum = checksum_bytes(downloaded)
        if admin_token:
            ensure_operation_log(admin_token, stage="upload", action="document_upload", resource_id=uploaded_document_id)
            ensure_operation_log(admin_token, stage="upload", action="document_view", resource_id=uploaded_document_id)
            ensure_operation_log(admin_token, stage="upload", action="document_download", resource_id=uploaded_document_id)
        else:
            add_warning(report, "skipped operation log verification for upload stage", {"reason": "admin token missing"})
        add_step(report, "upload", "success", "document uploaded and downloaded", {
            "document_id": uploaded_document_id,
            "project_id": project_id,
            "folder_id": folder_id,
            "upload_request_id": upload_request_id,
            "detail_request_id": detail_request_id,
            "download_request_id": download_request_id,
        })

        if SMOKE_RUN_BACKUP_RESTORE:
            if not admin_token or detail is None or original_checksum is None:
                raise StageError("backup_restore", "backup/restore acceptance requires admin token and uploaded document")
            backup_payload = {"backup_disk_id": int(SMOKE_BACKUP_DISK_ID)} if SMOKE_BACKUP_DISK_ID else {}
            status, headers, payload = request_json_with_headers(
                f"{DOCUMENT_BASE_URL}/api/v1/backups/documents/{uploaded_document_id}",
                method="POST",
                data=backup_payload,
                token=admin_token,
            )
            assert_ok("backup trigger", status, payload, stage="backup_restore")
            backup_request_id = assert_request_id("backup trigger", headers, stage="backup_restore")
            backup_data = unwrap_success(payload, stage="backup_restore")
            if not isinstance(backup_data, dict) or not backup_data.get("backup_record_id"):
                raise StageError("backup_restore", "backup response missing backup_record_id")

            resolve_host_path(detail["file_path"]).write_bytes(b"corrupted-by-smoke-check\n")
            status, corrupted = request_bytes(
                f"{DOCUMENT_BASE_URL}/api/v1/documents/{uploaded_document_id}/download",
                token=primary_token,
                accept="application/octet-stream",
            )
            assert_ok("corrupted document download", status, corrupted, stage="backup_restore")
            if checksum_bytes(corrupted) == original_checksum:
                raise StageError("backup_restore", "文件破坏校验失败，下载内容未发生变化")

            status, headers, payload = request_json_with_headers(
                f"{DOCUMENT_BASE_URL}/api/v1/backups/records/{backup_data['backup_record_id']}/restore",
                method="POST",
                token=admin_token,
            )
            assert_ok("backup restore", status, payload, stage="backup_restore")
            restore_request_id = assert_request_id("backup restore", headers, stage="backup_restore")
            status, restored = request_bytes(
                f"{DOCUMENT_BASE_URL}/api/v1/documents/{uploaded_document_id}/download",
                token=primary_token,
                accept="application/octet-stream",
            )
            assert_ok("restored document download", status, restored, stage="backup_restore")
            if checksum_bytes(restored) != original_checksum:
                raise StageError("backup_restore", "恢复后的文件校验失败，内容未回到原始状态")
            ensure_operation_log(admin_token, stage="backup_restore", action="document_backup", resource_id=uploaded_document_id)
            ensure_operation_log(admin_token, stage="backup_restore", action="document_restore", resource_id=uploaded_document_id)
            add_step(report, "backup_restore", "success", "backup and restore verified", {
                "document_id": uploaded_document_id,
                "backup_request_id": backup_request_id,
                "restore_request_id": restore_request_id,
            })
        else:
            add_step(report, "backup_restore", "skipped", "backup/restore acceptance disabled")

        if SMOKE_RUN_NOTIFICATION_FLOW:
            if not admin_token:
                raise StageError("notification_flow", "notification acceptance requires admin token")
            status, headers, payload = request_json_with_headers(
                f"{DOCUMENT_BASE_URL}/api/v1/approvals/documents/{uploaded_document_id}/submit",
                method="POST",
                data={"folder_id": int(folder_id), "description": "smoke notification submit"},
                token=primary_token,
            )
            assert_ok("document submit", status, payload, stage="notification_flow")
            submit_request_id = assert_request_id("document submit", headers, stage="notification_flow")

            admin_notifications = get_notification_snapshot(admin_token, stage="notification_flow", limit=50)
            pending_notification = find_notification_for_document(
                admin_notifications.get("items", []),
                uploaded_document_id,
                "approval_pending",
                "pending",
            )
            if pending_notification is None:
                raise StageError("notification_flow", "管理员待审批通知未生成")

            status, headers, payload = request_json_with_headers(
                f"{DOCUMENT_BASE_URL}/api/v1/notifications/read",
                method="POST",
                data={"notification_id": pending_notification["id"]},
                token=admin_token,
            )
            assert_ok("admin notification read", status, payload, stage="notification_flow")
            assert_request_id("admin notification read", headers, stage="notification_flow")

            status, headers, payload = request_json_with_headers(
                f"{DOCUMENT_BASE_URL}/api/v1/approvals/documents/{uploaded_document_id}/approve",
                method="POST",
                data={"reason": "smoke approval"},
                token=admin_token,
            )
            assert_ok("document approve", status, payload, stage="notification_flow")
            approve_request_id = assert_request_id("document approve", headers, stage="notification_flow")
            cleanup_token = admin_token

            primary_notifications = get_notification_snapshot(primary_token, stage="notification_flow", limit=50)
            approval_notification = find_notification_for_document(
                primary_notifications.get("items", []),
                uploaded_document_id,
                "approval",
                "approve",
            )
            if approval_notification is None:
                raise StageError("notification_flow", "上传者审批结果通知未生成")

            status, headers, payload = request_json_with_headers(
                f"{DOCUMENT_BASE_URL}/api/v1/notifications/read",
                method="POST",
                data={"notification_id": approval_notification["id"]},
                token=primary_token,
            )
            assert_ok("primary notification read", status, payload, stage="notification_flow")
            assert_request_id("primary notification read", headers, stage="notification_flow")
            ensure_operation_log(admin_token, stage="notification_flow", action="document_submit", resource_id=uploaded_document_id)
            ensure_operation_log(admin_token, stage="notification_flow", action="document_approve", resource_id=uploaded_document_id)
            add_step(report, "notification_flow", "success", "approval notifications verified", {
                "document_id": uploaded_document_id,
                "submit_request_id": submit_request_id,
                "approve_request_id": approve_request_id,
            })
        else:
            add_step(report, "notification_flow", "skipped", "notification acceptance disabled")
    except StageError as exc:
        original_error = exc
    finally:
        cleanup_failed = False
        cleanup_messages: list[str] = []
        if uploaded_document_id is not None:
            status, payload = request_json(
                f"{DOCUMENT_BASE_URL}/api/v1/documents/{uploaded_document_id}",
                method="DELETE",
                token=cleanup_token,
            )
            if status in {200, 204}:
                cleanup_messages.append("smoke document cleanup")
            else:
                cleanup_failed = True
                cleanup_messages.append(f"smoke document cleanup failed: status={status}, payload={payload}")

        if cleanup_admin_token:
            for resource_type, resource_id in reversed(cleanup_actions):
                try:
                    if resource_type == "folder":
                        delete_folder(cleanup_admin_token, resource_id, stage="cleanup")
                    elif resource_type == "project":
                        delete_project(cleanup_admin_token, resource_id, stage="cleanup")
                    cleanup_messages.append(f"smoke {resource_type} cleanup")
                except StageError as exc:
                    cleanup_failed = True
                    cleanup_messages.append(exc.detail)

        if cleanup_messages:
            add_step(report, "cleanup", "failure" if cleanup_failed else "success", "; ".join(cleanup_messages))

        if original_error is not None:
            if cleanup_failed:
                add_warning(report, "cleanup failed after stage failure", {"original_stage": original_error.stage})
            raise original_error
        if cleanup_failed:
            raise StageError("cleanup", "; ".join(cleanup_messages))


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv or sys.argv[1:])
    report = build_report()

    try:
        for label, url, require_request_id in [
            ("shared health", f"{SHARED_BASE_URL}/health", True),
            ("document health", f"{DOCUMENT_BASE_URL}/health", True),
            ("ui health", f"{UI_BASE_URL}/health", False),
        ]:
            status, headers, payload = request_json_with_headers(url, accept="text/plain")
            assert_ok(label, status, payload, stage="health")
            if require_request_id:
                assert_request_id(label, headers, stage="health")
        add_step(report, "health", "success", "all service health checks passed")

        if not SMOKE_USERNAME or not SMOKE_PASSWORD:
            add_step(report, "auth", "skipped", "no smoke credentials configured")
            report["status"] = "success"
            report["exit_code"] = EXIT_CODES["ok"]
            write_json(args.json_out, report)
            print("[INFO] 未配置 SMOKE_USERNAME/SMOKE_PASSWORD，跳过鉴权与业务验收")
            return EXIT_CODES["ok"]

        primary_token, _ = login(SHARED_BASE_URL, SMOKE_USERNAME, SMOKE_PASSWORD, stage="auth")
        primary_user = get_current_user(primary_token, stage="auth")
        admin_token = None
        admin_user = None
        if SMOKE_ADMIN_USERNAME and SMOKE_ADMIN_PASSWORD:
            admin_token, _ = login(SHARED_BASE_URL, SMOKE_ADMIN_USERNAME, SMOKE_ADMIN_PASSWORD, stage="auth")
            admin_user = get_current_user(admin_token, stage="auth")
        add_step(report, "auth", "success", "authentication succeeded", {
            "primary_user_id": primary_user.get("id"),
            "admin_user_id": admin_user.get("id") if admin_user else None,
        })

        projects = get_projects(primary_token, stage="baseline", page_size=1)
        status, payload = request_json(f"{DOCUMENT_BASE_URL}/api/v1/backups/availability", token=primary_token)
        assert_ok("backup availability", status, payload, stage="baseline")
        add_step(report, "baseline", "success", "baseline API checks passed", {
            "project_count_sampled": len(projects),
        })

        run_upload_acceptance(report, primary_token, primary_user, admin_token, admin_user)

        report["status"] = "success"
        report["exit_code"] = EXIT_CODES["ok"]
        write_json(args.json_out, report)
        print("[OK] Smoke checks completed")
        return EXIT_CODES["ok"]
    except StageError as exc:
        report["status"] = "failure"
        report["exit_code"] = exc.exit_code
        report["error"] = {"stage": exc.stage, "message": exc.detail}
        add_step(report, exc.stage, "failure", exc.detail)
        write_json(args.json_out, report)
        print(f"[ERROR] [{exc.stage}] {exc.detail}")
        return exc.exit_code
    except Exception as exc:
        report["status"] = "failure"
        report["exit_code"] = EXIT_CODES["unexpected"]
        report["error"] = {"stage": "unexpected", "message": str(exc)}
        add_step(report, "unexpected", "failure", str(exc))
        write_json(args.json_out, report)
        print(f"[ERROR] [unexpected] {exc}")
        return EXIT_CODES["unexpected"]


if __name__ == "__main__":
    raise SystemExit(main())

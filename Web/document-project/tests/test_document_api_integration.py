import sys
import shutil
import unittest
from pathlib import Path
from uuid import uuid4

from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker


DOCUMENT_SERVICE_ROOT = Path(__file__).resolve().parent.parent / "backend" / "document-service"
if str(DOCUMENT_SERVICE_ROOT) not in sys.path:
    sys.path.insert(0, str(DOCUMENT_SERVICE_ROOT))

for module_name in list(sys.modules):
    if module_name == "app" or module_name.startswith("app."):
        sys.modules.pop(module_name, None)

from app.config import settings  # noqa: E402

settings.TESTING = True
settings.APP_ENV = "test"

from app.api.v1 import documents as documents_api  # noqa: E402
from app.api.v1 import permissions as permissions_api  # noqa: E402
from app.api.v1 import preview as preview_api  # noqa: E402
from app.api.v1 import uploads as uploads_api  # noqa: E402
from app.core import deps as deps_module  # noqa: E402
from app.database import Base, get_db  # noqa: E402
from app.main import app  # noqa: E402
from app.models import (
    BackupRecord,
    CategoryPermission,
    Document,
    DocumentCategory,
    Folder,
    MemberRequest,
    OperationLog,
    Project,
    ProjectMember,
    StorageDisk,
)  # noqa: E402


class DocumentApiIntegrationTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temp_dir = Path(__file__).resolve().parent / f".tmp_document_api_{uuid4().hex}"
        self.temp_dir.mkdir(parents=True, exist_ok=True)
        self.db_path = self.temp_dir / "integration.sqlite3"
        self.storage_dir = self.temp_dir / "storage"
        self.backup_dir = self.temp_dir / "backup"
        self.storage_dir.mkdir(parents=True, exist_ok=True)
        self.backup_dir.mkdir(parents=True, exist_ok=True)

        self.engine = create_engine(
            f"sqlite:///{self.db_path.as_posix()}",
            connect_args={"check_same_thread": False},
        )
        self.SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=self.engine)
        Base.metadata.create_all(bind=self.engine)

        self.current_user = {
            "user_id": 1,
            "username": "admin",
            "nickname": "Admin",
            "roles": ["super_admin"],
        }

        def override_get_db():
            db = self.SessionLocal()
            try:
                yield db
            finally:
                db.close()

        app.dependency_overrides[get_db] = override_get_db
        app.dependency_overrides[deps_module.get_current_user] = lambda: self.current_user
        app.dependency_overrides[deps_module.require_super_admin] = lambda: self.current_user
        app.dependency_overrides[deps_module.require_root_admin] = lambda: self.current_user

        async def fake_get_user(user_id: int):
            return {"id": user_id, "username": "admin", "nickname": "Admin"}

        self.original_get_user = documents_api.auth_client.get_user
        documents_api.auth_client.get_user = fake_get_user

        with self.SessionLocal() as db:
            primary_disk = StorageDisk(
                name="disk1",
                mount_path=self.storage_dir.as_posix(),
                total_space=10_000_000,
                used_space=0,
                is_active=True,
                is_backup=False,
            )
            backup_disk = StorageDisk(
                name="backup1",
                mount_path=self.backup_dir.as_posix(),
                total_space=10_000_000,
                used_space=0,
                is_active=True,
                is_backup=True,
                is_default=True,
            )
            db.add(primary_disk)
            db.add(backup_disk)
            db.flush()

            project = Project(
                name="集成测试项目",
                description="integration",
                storage_disk_id=primary_disk.id,
                status="active",
                created_by=self.current_user["user_id"],
            )
            db.add(project)
            db.flush()

            folder = Folder(
                project_id=project.id,
                parent_id=None,
                name="资料",
                path_key="ziliao",
                target_count=1,
                cap_count=10,
                status="active",
                sort_order=0,
                created_by=self.current_user["user_id"],
            )
            db.add(folder)
            db.commit()

            self.project_id = project.id
            self.folder_id = folder.id

        self.client = TestClient(app)

    def tearDown(self) -> None:
        app.dependency_overrides.clear()
        documents_api.auth_client.get_user = self.original_get_user
        shutil.rmtree(self.temp_dir, ignore_errors=True)

    def test_document_flow_generates_operation_logs(self) -> None:
        upload_response = self.client.post(
            "/api/v1/uploads/local",
            data={
                "title": "测试文档",
                "project_id": str(self.project_id),
                "folder_id": str(self.folder_id),
            },
            files={"file": ("test.txt", b"hello integration", "text/plain")},
        )

        self.assertEqual(200, upload_response.status_code)
        self.assertIn("X-Request-ID", upload_response.headers)
        upload_payload = upload_response.json()
        document_id = upload_payload["id"]

        detail_response = self.client.get(f"/api/v1/documents/{document_id}")
        self.assertEqual(200, detail_response.status_code)

        download_response = self.client.get(f"/api/v1/documents/{document_id}/download")
        self.assertEqual(200, download_response.status_code)
        self.assertEqual(b"hello integration", download_response.content)

        submit_response = self.client.post(
            f"/api/v1/approvals/documents/{document_id}/submit",
            json={"folder_id": self.folder_id, "description": "提交审批"},
        )
        self.assertEqual(200, submit_response.status_code)

        approve_response = self.client.post(
            f"/api/v1/approvals/documents/{document_id}/approve",
            json={"reason": "通过"},
        )
        self.assertEqual(200, approve_response.status_code)

        backup_response = self.client.post(f"/api/v1/backups/documents/{document_id}", json={})
        self.assertEqual(200, backup_response.status_code)
        backup_payload = backup_response.json()
        backup_record_id = backup_payload["backup_record_id"]

        restore_response = self.client.post(f"/api/v1/backups/records/{backup_record_id}/restore")
        self.assertEqual(200, restore_response.status_code)

        logs_response = self.client.get(
            "/api/v1/statistics/logs",
            params={"page": 1, "page_size": 20},
        )
        self.assertEqual(200, logs_response.status_code)
        logs_payload = logs_response.json()
        actions = [item["action"] for item in logs_payload["items"]]

        self.assertIn("document_upload", actions)
        self.assertIn("document_view", actions)
        self.assertIn("document_download", actions)
        self.assertIn("document_submit", actions)
        self.assertIn("document_approve", actions)
        self.assertIn("document_backup", actions)
        self.assertIn("document_restore", actions)

        upload_logs = [item for item in logs_payload["items"] if item["action"] == "document_upload"]
        self.assertTrue(any(item["resource_id"] == document_id for item in upload_logs))

        with self.SessionLocal() as db:
            document = db.query(Document).filter(Document.id == document_id).first()
            self.assertIsNotNone(document)
            self.assertEqual("approved", document.status)

            backup_record = db.query(BackupRecord).filter(BackupRecord.id == backup_record_id).first()
            self.assertIsNotNone(backup_record)

            operation_log_count = db.query(OperationLog).count()
            self.assertGreaterEqual(operation_log_count, 7)

    def test_markdown_preview_content_updates_view_count_and_logs_operation(self) -> None:
        upload_response = self.client.post(
            "/api/v1/uploads/local",
            data={
                "title": "Markdown文档",
                "project_id": str(self.project_id),
                "folder_id": str(self.folder_id),
            },
            files={"file": ("notes.md", b"# hello\npreview body", "text/markdown")},
        )

        self.assertEqual(200, upload_response.status_code)
        document_id = upload_response.json()["id"]

        preview_info_response = self.client.get(f"/api/v1/preview/{document_id}/info")
        self.assertEqual(200, preview_info_response.status_code)
        self.assertEqual("direct", preview_info_response.json()["preview_type"])

        preview_response = self.client.get(f"/api/v1/preview/{document_id}/content")
        self.assertEqual(200, preview_response.status_code)
        self.assertEqual("# hello\npreview body", preview_response.text)
        self.assertEqual("text/markdown; charset=utf-8", preview_response.headers["content-type"])

        with self.SessionLocal() as db:
            document = db.query(Document).filter(Document.id == document_id).first()
            self.assertIsNotNone(document)
            self.assertEqual(1, document.view_count)

            preview_logs = db.query(OperationLog).filter(OperationLog.action == "document_preview").all()
            self.assertTrue(any(log.resource_id == document_id for log in preview_logs))
            self.assertTrue(any('"preview_kind": "markdown"' in (log.details or "") for log in preview_logs))

    def test_word_preview_convert_returns_pdf_and_logs_operation(self) -> None:
        upload_response = self.client.post(
            "/api/v1/uploads/local",
            data={
                "title": "Word文档",
                "project_id": str(self.project_id),
                "folder_id": str(self.folder_id),
            },
            files={
                "file": (
                    "report.docx",
                    b"fake-word-content",
                    "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
                )
            },
        )

        self.assertEqual(200, upload_response.status_code)
        document_id = upload_response.json()["id"]

        fake_pdf_path = self.temp_dir / "converted-preview.pdf"
        fake_pdf_path.write_bytes(b"%PDF-1.4\n% preview pdf")

        original_convert_word_to_pdf = preview_api.preview_service.convert_word_to_pdf

        async def fake_convert_word_to_pdf(_: str) -> str:
            return fake_pdf_path.as_posix()

        preview_api.preview_service.convert_word_to_pdf = fake_convert_word_to_pdf
        try:
            preview_response = self.client.get(f"/api/v1/preview/{document_id}/convert")
        finally:
            preview_api.preview_service.convert_word_to_pdf = original_convert_word_to_pdf

        self.assertEqual(200, preview_response.status_code)
        self.assertEqual("application/pdf", preview_response.headers["content-type"])
        self.assertEqual(b"%PDF-1.4\n% preview pdf", preview_response.content)

        with self.SessionLocal() as db:
            document = db.query(Document).filter(Document.id == document_id).first()
            self.assertIsNotNone(document)
            self.assertEqual(1, document.view_count)

            preview_logs = db.query(OperationLog).filter(OperationLog.action == "document_preview").all()
            self.assertTrue(any(log.resource_id == document_id for log in preview_logs))
            self.assertTrue(any('"preview_kind": "word"' in (log.details or "") for log in preview_logs))

    def test_project_admin_listing_member_requests_only_returns_member_role_requests(self) -> None:
        with self.SessionLocal() as db:
            db.add(ProjectMember(
                project_id=self.project_id,
                user_id=self.current_user["user_id"],
                role="admin",
            ))
            db.add(MemberRequest(
                user_id=2,
                project_id=self.project_id,
                requested_role="member",
                status="pending",
                reason="申请加入团队",
            ))
            db.add(MemberRequest(
                user_id=3,
                project_id=self.project_id,
                requested_role="project_admin",
                status="pending",
                reason="申请负责人",
            ))
            db.commit()

        self.current_user["roles"] = ["user"]

        list_response = self.client.get(
            "/api/v1/members/member-requests",
            params={"project_id": self.project_id, "status": "pending"},
        )
        self.assertEqual(200, list_response.status_code)
        payload = list_response.json()
        self.assertEqual(1, payload["total"])
        self.assertEqual(["member"], [item["requested_role"] for item in payload["items"]])

        forbidden_response = self.client.get("/api/v1/members/member-requests")
        self.assertEqual(403, forbidden_response.status_code)

    def test_super_admin_batch_approve_grants_admin_for_project_admin_requests(self) -> None:
        with self.SessionLocal() as db:
            member_request = MemberRequest(
                user_id=2,
                project_id=self.project_id,
                requested_role="member",
                status="pending",
                reason="申请成员",
            )
            admin_request = MemberRequest(
                user_id=3,
                project_id=self.project_id,
                requested_role="project_admin",
                status="pending",
                reason="申请项目管理员",
            )
            db.add(member_request)
            db.add(admin_request)
            db.commit()
            member_request_id = member_request.id
            admin_request_id = admin_request.id

        response = self.client.post(
            "/api/v1/members/member-requests/batch-approve",
            json={
                "request_ids": [member_request_id, admin_request_id],
                "approve": True,
            },
        )
        self.assertEqual(200, response.status_code)

        with self.SessionLocal() as db:
            approved_requests = db.query(MemberRequest).filter(
                MemberRequest.id.in_([member_request_id, admin_request_id])
            ).all()
            self.assertTrue(all(req.status == "approved" for req in approved_requests))

            project_members = db.query(ProjectMember).filter(
                ProjectMember.project_id == self.project_id,
                ProjectMember.user_id.in_([2, 3])
            ).all()
            granted_roles = {member.user_id: member.role for member in project_members}
            self.assertEqual("member", granted_roles[2])
            self.assertEqual("admin", granted_roles[3])

    def test_accessible_categories_include_user_and_role_permissions(self) -> None:
        with self.SessionLocal() as db:
            user_category = DocumentCategory(
                name="用户分类",
                code="user-category",
                parent_id=None,
                category_type="department",
                level=1,
                created_by=self.current_user["user_id"],
            )
            role_category = DocumentCategory(
                name="角色分类",
                code="role-category",
                parent_id=None,
                category_type="department",
                level=1,
                created_by=self.current_user["user_id"],
            )
            db.add(user_category)
            db.add(role_category)
            db.flush()

            db.add(CategoryPermission(
                category_id=user_category.id,
                permission_type="user",
                target_id=self.current_user["user_id"],
                can_view=1,
                created_by=self.current_user["user_id"],
            ))
            db.add(CategoryPermission(
                category_id=role_category.id,
                permission_type="role",
                target_id=101,
                can_view=1,
                created_by=self.current_user["user_id"],
            ))
            db.commit()

        original_get_user_role_details = permissions_api.auth_client.get_user_role_details

        async def fake_get_user_role_details(_: int):
            return [{"id": 101, "code": "project_member", "name": "项目成员"}]

        permissions_api.auth_client.get_user_role_details = fake_get_user_role_details
        try:
            response = self.client.get("/api/v1/permissions/categories/accessible")
        finally:
            permissions_api.auth_client.get_user_role_details = original_get_user_role_details

        self.assertEqual(200, response.status_code)
        payload = response.json()
        category_codes = {item["code"] for item in payload}
        self.assertEqual({"user-category", "role-category"}, category_codes)

    def test_chunk_upload_init_allows_files_when_max_upload_size_is_unlimited(self) -> None:
        original_limit = settings.MAX_UPLOAD_SIZE_MB
        settings.MAX_UPLOAD_SIZE_MB = 0
        try:
            response = self.client.post(
                "/api/v1/uploads/chunk/init",
                data={
                    "title": "超限初始化测试",
                    "project_id": str(self.project_id),
                    "folder_id": str(self.folder_id),
                    "filename": "large.txt",
                    "content_type": "text/plain",
                    "file_size": str(2 * 1024 * 1024),
                    "total_chunks": "2",
                },
            )
        finally:
            settings.MAX_UPLOAD_SIZE_MB = original_limit

        self.assertEqual(200, response.status_code)
        payload = response.json()
        self.assertIn("upload_id", payload)
        self.assertEqual(1024 * 1024, payload["chunk_size"])

    def test_single_upload_with_enable_backup_creates_backup_record(self) -> None:
        response = self.client.post(
            "/api/v1/uploads/local",
            data={
                "title": "带备份文档",
                "project_id": str(self.project_id),
                "folder_id": str(self.folder_id),
                "enable_backup": "true",
            },
            files={"file": ("backup.txt", b"backup-content", "text/plain")},
        )

        self.assertEqual(200, response.status_code)
        payload = response.json()
        self.assertEqual("success", payload["backup_status"])
        document_id = payload["id"]

        detail_response = self.client.get(f"/api/v1/documents/{document_id}")
        self.assertEqual(200, detail_response.status_code)
        detail_payload = detail_response.json()
        self.assertTrue(detail_payload["is_backed_up"])
        self.assertEqual("backup1", detail_payload["backup_disk_name"])
        self.assertIsNotNone(detail_payload["backed_up_at"])

        with self.SessionLocal() as db:
            document = db.query(Document).filter(Document.id == document_id).first()
            self.assertIsNotNone(document)
            self.assertEqual(1, document.is_backed_up)
            self.assertIsNotNone(document.backup_disk_id)

            backup_record = db.query(BackupRecord).filter(BackupRecord.document_id == document_id).first()
            self.assertIsNotNone(backup_record)
            self.assertEqual("completed", backup_record.status)
            self.assertTrue(Path(backup_record.backup_path).exists())

    def test_chunk_upload_complete_with_enable_backup_creates_backup_record(self) -> None:
        file_content = b"chunked-backup-content"

        init_response = self.client.post(
            "/api/v1/uploads/chunk/init",
            data={
                "title": "分片备份文档",
                "project_id": str(self.project_id),
                "folder_id": str(self.folder_id),
                "filename": "chunked.txt",
                "content_type": "text/plain",
                "file_size": str(len(file_content)),
                "total_chunks": "1",
                "enable_backup": "true",
            },
        )
        self.assertEqual(200, init_response.status_code)
        upload_id = init_response.json()["upload_id"]

        upload_chunk_response = self.client.post(
            "/api/v1/uploads/chunk/upload",
            data={
                "upload_id": upload_id,
                "chunk_index": "0",
            },
            files={"chunk": ("chunk_0", file_content, "application/octet-stream")},
        )
        self.assertEqual(200, upload_chunk_response.status_code)

        complete_response = self.client.post(
            "/api/v1/uploads/chunk/complete",
            data={"upload_id": upload_id},
        )
        self.assertEqual(200, complete_response.status_code)
        payload = complete_response.json()
        self.assertEqual("success", payload["backup_status"])
        document_id = payload["id"]

        with self.SessionLocal() as db:
            document = db.query(Document).filter(Document.id == document_id).first()
            self.assertIsNotNone(document)
            self.assertEqual(1, document.is_backed_up)

            backup_record = db.query(BackupRecord).filter(BackupRecord.document_id == document_id).first()
            self.assertIsNotNone(backup_record)
            self.assertEqual("completed", backup_record.status)
            self.assertTrue(Path(backup_record.backup_path).exists())

    def test_validate_file_type_accepts_video_archive_and_cad_formats(self) -> None:
        supported_cases = [
            ("drawing.dwg", "application/octet-stream"),
            ("bundle.zip", "application/zip"),
            ("video.mp4", "video/mp4"),
        ]

        for filename, content_type in supported_cases:
            is_valid, error_message = uploads_api.validate_file_type(filename, content_type)
            self.assertTrue(is_valid, f"{filename} should be allowed, got: {error_message}")

        is_valid, _ = uploads_api.validate_file_type("malware.exe", "application/octet-stream")
        self.assertFalse(is_valid)

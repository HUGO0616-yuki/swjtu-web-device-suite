import sys
import unittest
from datetime import datetime
from pathlib import Path


DOCUMENT_SERVICE_ROOT = Path(__file__).resolve().parent.parent / "backend" / "document-service"
if str(DOCUMENT_SERVICE_ROOT) not in sys.path:
    sys.path.insert(0, str(DOCUMENT_SERVICE_ROOT))

for module_name in list(sys.modules):
    if module_name == "app" or module_name.startswith("app."):
        sys.modules.pop(module_name, None)

from app.api.v1.statistics import _serialize_operation_log  # noqa: E402
from app.models.operation_log import OperationLog  # noqa: E402


class DocumentOperationLogTests(unittest.TestCase):
    def test_serialize_operation_log_parses_json_details(self) -> None:
        log = OperationLog(
            id=12,
            action="document_upload",
            user_id=5,
            project_id=8,
            resource_type="document",
            resource_id=21,
            resource_name="设计说明书",
            details='{"file_name":"a.pdf","file_size":1024}',
            created_at=datetime(2026, 1, 1, 12, 0, 0),
        )

        payload = _serialize_operation_log(log)

        self.assertEqual("12", payload["id"])
        self.assertEqual("document_upload", payload["action"])
        self.assertEqual({"file_name": "a.pdf", "file_size": 1024}, payload["details"])

    def test_serialize_operation_log_falls_back_for_invalid_json(self) -> None:
        log = OperationLog(
            id=13,
            action="folder_delete",
            resource_type="folder",
            resource_id=2,
            resource_name="root",
            details="not-json",
            created_at=datetime(2026, 1, 1, 12, 0, 0),
        )

        payload = _serialize_operation_log(log)

        self.assertEqual({"raw": "not-json"}, payload["details"])

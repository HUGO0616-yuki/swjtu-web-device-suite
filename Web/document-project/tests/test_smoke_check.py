import unittest
from unittest.mock import patch

from scripts.smoke_check import StageError, assert_request_id, ensure_operation_log


class SmokeCheckTests(unittest.TestCase):
    def test_assert_request_id_returns_header_value(self) -> None:
        request_id = assert_request_id(
            "document upload",
            {"x-request-id": "req-123"},
            stage="upload",
        )

        self.assertEqual("req-123", request_id)

    def test_assert_request_id_raises_when_missing(self) -> None:
        with self.assertRaises(StageError) as context:
            assert_request_id("document upload", {}, stage="upload")

        self.assertEqual("upload", context.exception.stage)
        self.assertIn("X-Request-ID", context.exception.detail)

    def test_ensure_operation_log_matches_resource(self) -> None:
        with patch("scripts.smoke_check.get_operation_logs", return_value=[
            {"resource_id": 10, "action": "document_upload"},
            {"resource_id": 11, "action": "document_upload"},
        ]):
            item = ensure_operation_log(
                "token",
                stage="upload",
                action="document_upload",
                resource_id=11,
            )

        self.assertEqual(11, item["resource_id"])

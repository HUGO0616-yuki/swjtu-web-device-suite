import sys
import unittest
from datetime import datetime, timedelta
from pathlib import Path


SHARED_SERVICE_ROOT = Path(__file__).resolve().parent.parent / "backend" / "shared-service"
if str(SHARED_SERVICE_ROOT) not in sys.path:
    sys.path.insert(0, str(SHARED_SERVICE_ROOT))

for module_name in list(sys.modules):
    if module_name == "app" or module_name.startswith("app."):
        sys.modules.pop(module_name, None)

from app.api.v1.auth import (  # noqa: E402
    build_login_lock_message,
    clear_expired_login_lock,
    register_failed_login_attempt,
    reset_login_security_state,
)
from app.config import settings  # noqa: E402
from app.models.user import User  # noqa: E402


class SharedAuthSecurityTests(unittest.TestCase):
    def test_register_failed_login_attempt_locks_after_threshold(self) -> None:
        user = User(username="alice", password_hash="hashed")
        now = datetime(2026, 1, 1, 12, 0, 0)

        for _ in range(settings.LOGIN_MAX_FAILURES - 1):
            attempts, locked_until = register_failed_login_attempt(user, now=now)
            self.assertIsNone(locked_until)

        attempts, locked_until = register_failed_login_attempt(user, now=now)

        self.assertEqual(settings.LOGIN_MAX_FAILURES, attempts)
        self.assertIsNotNone(locked_until)
        self.assertEqual(now + timedelta(minutes=settings.LOGIN_LOCK_MINUTES), locked_until)

    def test_reset_login_security_state_clears_lock(self) -> None:
        user = User(
            username="bob",
            password_hash="hashed",
            failed_login_attempts=3,
            locked_until=datetime(2026, 1, 1, 12, 15, 0),
        )

        reset_login_security_state(user)

        self.assertEqual(0, user.failed_login_attempts)
        self.assertIsNone(user.locked_until)

    def test_clear_expired_login_lock_resets_user_state(self) -> None:
        user = User(
            username="carol",
            password_hash="hashed",
            failed_login_attempts=settings.LOGIN_MAX_FAILURES,
            locked_until=datetime(2026, 1, 1, 11, 59, 0),
        )

        changed = clear_expired_login_lock(user, now=datetime(2026, 1, 1, 12, 0, 0))

        self.assertTrue(changed)
        self.assertEqual(0, user.failed_login_attempts)
        self.assertIsNone(user.locked_until)

    def test_build_login_lock_message_contains_remaining_minutes(self) -> None:
        now = datetime(2026, 1, 1, 12, 0, 0)
        user = User(
            username="dave",
            password_hash="hashed",
            locked_until=now + timedelta(minutes=3, seconds=10),
        )

        message = build_login_lock_message(user, now=now)

        self.assertIn("锁定", message)
        self.assertIn("4", message)

"""Phase 5 测试: Profile Service, Docker Sandbox, Session Fork。"""

from __future__ import annotations

import pytest

from agenthub.services.profile_service import ProfileDefinition, ProfileService
from agenthub.services.docker_service import DockerSandboxConfig, DockerSandboxInfo
from agenthub.services.session_fork import ForkOptions, ForkedSessionInfo, SessionForkService


# ── ProfileDefinition 测试 ──────────────────────

class TestProfileDefinition:

    def test_creation_defaults(self):
        p = ProfileDefinition(id="p1", name="test")
        assert p.agent_type == "claude_code"
        assert p.agent_timeout == 600
        assert p.max_sessions == 5
        assert p.notification_enabled is False
        assert p.docker_enabled is False

    def test_creation_custom(self):
        p = ProfileDefinition(
            id="p2",
            name="custom",
            description="A custom profile",
            agent_type="gemini_cli",
            agent_timeout=300,
            max_sessions=3,
            notification_enabled=True,
            docker_enabled=True,
            docker_image="agenthub-sandbox:latest",
        )
        assert p.agent_type == "gemini_cli"
        assert p.notification_enabled is True
        assert p.docker_image == "agenthub-sandbox:latest"

    def test_immutable(self):
        p = ProfileDefinition(id="x", name="y")
        with pytest.raises(AttributeError):
            p.name = "changed"

    def test_to_dict(self):
        p = ProfileDefinition(id="p1", name="test", extra={"key": "val"})
        d = p.to_dict()
        assert d["id"] == "p1"
        assert d["name"] == "test"
        assert d["extra"]["key"] == "val"

    def test_to_toml_string(self):
        p = ProfileDefinition(
            id="toml-test",
            name="TOML Test",
            agent_timeout=120,
            notification_enabled=True,
        )
        toml_str = p.to_toml_string()
        assert 'id = "toml-test"' in toml_str
        assert 'name = "TOML Test"' in toml_str
        assert "agent_timeout = 120" in toml_str
        assert "enabled = true" in toml_str


# ── ProfileService 测试 ─────────────────────────

class TestProfileService:

    def test_create_and_load(self, tmp_path):
        svc = ProfileService(profiles_dir=str(tmp_path))
        profile = ProfileDefinition(id="svc1", name="Service Test")
        svc.create(profile)

        loaded = svc.load("svc1")
        assert loaded is not None
        assert loaded.name == "Service Test"
        assert loaded.id == "svc1"

    def test_load_nonexistent(self, tmp_path):
        svc = ProfileService(profiles_dir=str(tmp_path))
        assert svc.load("nope") is None

    def test_list_profiles(self, tmp_path):
        svc = ProfileService(profiles_dir=str(tmp_path))
        svc.create(ProfileDefinition(id="a1", name="Alpha"))
        svc.create(ProfileDefinition(id="b2", name="Beta"))

        profiles = svc.list_profiles()
        assert len(profiles) == 2
        names = {p.name for p in profiles}
        assert names == {"Alpha", "Beta"}

    def test_set_and_get_active(self, tmp_path):
        svc = ProfileService(profiles_dir=str(tmp_path))
        svc.create(ProfileDefinition(id="active1", name="Active"))
        svc.create(ProfileDefinition(id="active2", name="Inactive"))

        assert svc.set_active("active1")
        assert svc.active_id == "active1"

        active = svc.get_active()
        assert active is not None
        assert active.name == "Active"

    def test_set_active_nonexistent(self, tmp_path):
        svc = ProfileService(profiles_dir=str(tmp_path))
        assert svc.set_active("nonexistent") is False

    def test_delete(self, tmp_path):
        svc = ProfileService(profiles_dir=str(tmp_path))
        svc.create(ProfileDefinition(id="del1", name="ToDelete"))
        assert svc.load("del1") is not None

        assert svc.delete("del1")
        assert svc.load("del1") is None

    def test_delete_nonexistent(self, tmp_path):
        svc = ProfileService(profiles_dir=str(tmp_path))
        assert svc.delete("nope") is False

    def test_delete_active_clears(self, tmp_path):
        svc = ProfileService(profiles_dir=str(tmp_path))
        svc.create(ProfileDefinition(id="will_del", name="X"))
        svc.set_active("will_del")
        svc.delete("will_del")
        assert svc.active_id is None

    def test_create_default(self, tmp_path):
        svc = ProfileService(profiles_dir=str(tmp_path))
        p = svc.create_default("我的方案")
        assert p.name == "我的方案"
        assert p.description == "默认配置方案"
        assert len(p.id) > 0

    def test_persistence_across_instances(self, tmp_path):
        svc1 = ProfileService(profiles_dir=str(tmp_path))
        svc1.create(ProfileDefinition(id="persist", name="Persist Test"))

        svc2 = ProfileService(profiles_dir=str(tmp_path))
        loaded = svc2.load("persist")
        assert loaded is not None
        assert loaded.name == "Persist Test"


# ── DockerSandboxConfig 测试 ────────────────────

class TestDockerSandboxConfig:

    def test_defaults(self):
        cfg = DockerSandboxConfig()
        assert cfg.image == "agenthub-sandbox:latest"
        assert cfg.memory_limit == "2g"
        assert cfg.cpu_limit == 2
        assert cfg.auto_remove is True

    def test_custom(self):
        cfg = DockerSandboxConfig(
            image="my-image:v2",
            memory_limit="4g",
            cpu_limit=4,
            network_mode="host",
        )
        assert cfg.image == "my-image:v2"
        assert cfg.memory_limit == "4g"
        assert cfg.cpu_limit == 4

    def test_immutable(self):
        cfg = DockerSandboxConfig()
        with pytest.raises(AttributeError):
            cfg.image = "other"


# ── DockerSandboxInfo 测试 ──────────────────────

class TestDockerSandboxInfo:

    def test_creation(self):
        info = DockerSandboxInfo(
            container_id="abc123",
            name="sandbox-abc123",
            status="running",
            image="agenthub-sandbox:latest",
            workdir_mount="/workspace/abc123",
            created_at="2024-01-01T00:00:00",
        )
        assert info.container_id == "abc123"
        assert info.status == "running"

    def test_immutable(self):
        info = DockerSandboxInfo(
            container_id="x", name="y", status="z",
            image="i", workdir_mount="/w", created_at="c",
        )
        with pytest.raises(AttributeError):
            info.status = "stopped"


# ── SessionForkService 测试 ─────────────────────

class TestForkOptions:

    def test_defaults(self):
        opts = ForkOptions()
        assert opts.inherit_output is True
        assert opts.inherit_mcp is True
        assert opts.inherit_worktree is False
        assert opts.new_prompt is None

    def test_custom(self):
        opts = ForkOptions(
            inherit_output=False,
            new_prompt="Continue from here",
            adapter_override="gemini_cli",
        )
        assert opts.inherit_output is False
        assert opts.adapter_override == "gemini_cli"

    def test_immutable(self):
        opts = ForkOptions()
        with pytest.raises(AttributeError):
            opts.inherit_output = False


class TestForkedSessionInfo:

    def test_creation(self):
        info = ForkedSessionInfo(
            original_session_id="parent-1",
            new_session_id="child-1",
            inherited_context={"output_history": ["line1"]},
            adapter_type="claude_code",
        )
        assert info.original_session_id == "parent-1"
        assert info.new_session_id == "child-1"
        assert info.adapter_type == "claude_code"

    def test_immutable(self):
        info = ForkedSessionInfo(
            original_session_id="p",
            new_session_id="c",
            inherited_context={},
            adapter_type="claude_code",
        )
        with pytest.raises(AttributeError):
            info.adapter_type = "gemini_cli"


class TestSessionForkService:

    def test_initial_state(self):
        svc = SessionForkService()
        assert svc._fork_history == {}

    @pytest.mark.asyncio
    async def test_get_fork_info_nonexistent(self):
        svc = SessionForkService()
        assert await svc.get_fork_info("nonexistent") is None

    @pytest.mark.asyncio
    async def test_list_forks_empty(self):
        svc = SessionForkService()
        forks = await svc.list_forks("parent-1")
        assert forks == []

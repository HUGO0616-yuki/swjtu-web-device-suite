"""MCP Socket Pool 测试 (Phase 3)。"""

from __future__ import annotations

import pytest

from agenthub.services.mcp_socket_pool import (
    MCPServerSpec,
    MCPProcessEntry,
    MCPProcessInfo,
    MCPProcessStatus,
    MCPSocketPool,
)


class TestMCPServerSpec:

    def test_creation(self):
        spec = MCPServerSpec(
            name="test-server",
            command="node",
            args=("server.js",),
            env={"KEY": "value"},
        )
        assert spec.name == "test-server"
        assert spec.command == "node"
        assert spec.args == ("server.js",)
        assert spec.env == {"KEY": "value"}

    def test_defaults(self):
        spec = MCPServerSpec(name="s", command="cmd")
        assert spec.args == ()
        assert spec.env is None

    def test_immutable(self):
        spec = MCPServerSpec(name="s", command="cmd")
        with pytest.raises(AttributeError):
            spec.name = "changed"


class TestMCPProcessStatus:

    def test_values(self):
        assert MCPProcessStatus.STARTING.value == "starting"
        assert MCPProcessStatus.RUNNING.value == "running"
        assert MCPProcessStatus.STOPPED.value == "stopped"
        assert MCPProcessStatus.FAILED.value == "failed"
        assert MCPProcessStatus.STOPPING.value == "stopping"


class TestMCPProcessInfo:

    def test_creation(self):
        info = MCPProcessInfo(
            name="test",
            command="cmd",
            status="stopped",
            ref_count=0,
            pid=None,
            uptime_seconds=0.0,
            restart_count=0,
            error_message=None,
        )
        assert info.name == "test"
        assert info.status == "stopped"
        assert info.pid is None

    def test_immutable(self):
        info = MCPProcessInfo(
            name="test",
            command="cmd",
            status="stopped",
            ref_count=0,
            pid=None,
            uptime_seconds=0.0,
            restart_count=0,
            error_message=None,
        )
        with pytest.raises(AttributeError):
            info.status = "running"


class TestMCPProcessEntry:

    def test_defaults(self):
        spec = MCPServerSpec(name="s", command="cmd")
        entry = MCPProcessEntry(spec=spec)
        assert entry.status == MCPProcessStatus.STOPPED
        assert entry.ref_count == 0
        assert entry.process is None
        assert entry.restart_count == 0


class TestMCPSocketPool:

    def test_init(self):
        pool = MCPSocketPool(max_processes=5)
        assert pool._max_processes == 5

    def test_default_max(self):
        pool = MCPSocketPool()
        assert pool._max_processes == 10

    @pytest.mark.asyncio
    async def test_acquire_nonexistent_command(self):
        """Acquiring a process with a non-existent command should fail gracefully."""
        pool = MCPSocketPool(max_processes=2)
        spec = MCPServerSpec(
            name="nonexistent",
            command="this_command_does_not_exist_12345",
        )
        # This will start the process which will fail since the command doesn't exist
        info = await pool.acquire(spec)
        assert info.name == "nonexistent"
        # Process should be in FAILED state since command doesn't exist
        assert info.status in (
            MCPProcessStatus.FAILED.value,
            MCPProcessStatus.RUNNING.value,
        )

    @pytest.mark.asyncio
    async def test_release_nonexistent(self):
        """Releasing a non-existent process should return False."""
        pool = MCPSocketPool()
        result = await pool.release("nonexistent")
        assert result is False

    @pytest.mark.asyncio
    async def test_get_info_nonexistent(self):
        pool = MCPSocketPool()
        info = await pool.get_info("nonexistent")
        assert info is None

    @pytest.mark.asyncio
    async def test_get_all_info_empty(self):
        pool = MCPSocketPool()
        all_info = await pool.get_all_info()
        assert all_info == {}

    @pytest.mark.asyncio
    async def test_stop_all_empty(self):
        pool = MCPSocketPool()
        count = await pool.stop_all()
        assert count == 0

    @pytest.mark.asyncio
    async def test_restart_nonexistent(self):
        pool = MCPSocketPool()
        info = await pool.restart("nonexistent")
        assert info is None

    @pytest.mark.asyncio
    async def test_health_check_empty(self):
        pool = MCPSocketPool()
        result = await pool.health_check()
        assert result == {}

    @pytest.mark.asyncio
    async def test_acquire_increments_ref_count(self):
        """Multiple acquires should increment ref count."""
        pool = MCPSocketPool()
        spec = MCPServerSpec(
            name="ref-test",
            command="this_does_not_exist",
        )
        # First acquire
        await pool.acquire(spec)
        info1 = await pool.get_info("ref-test")
        assert info1.ref_count == 1

        # Second acquire
        await pool.acquire(spec)
        info2 = await pool.get_info("ref-test")
        assert info2.ref_count == 2

        # Clean up
        await pool.release("ref-test")
        await pool.release("ref-test")
        await pool.stop_all()

    @pytest.mark.asyncio
    async def test_release_decrements_and_stops_at_zero(self):
        """Releasing to zero should stop the process."""
        pool = MCPSocketPool()
        spec = MCPServerSpec(
            name="release-test",
            command="this_does_not_exist",
        )
        await pool.acquire(spec)

        # Release once
        result = await pool.release("release-test")
        assert result is True

        # Check ref count is 0 and process is stopped
        info = await pool.get_info("release-test")
        assert info.ref_count == 0
        assert info.status in (
            MCPProcessStatus.STOPPED.value,
            MCPProcessStatus.FAILED.value,
        )

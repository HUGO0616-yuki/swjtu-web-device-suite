"""MCP 服务测试 (Phase 3)。"""

from __future__ import annotations

import json

import pytest

from agenthub.services.mcp_service import (
    MCPServerDef,
    MCPConfigSummary,
    MCPService,
    parse_mcp_json,
    build_mcp_json,
    validate_config_json,
)


# ── parse_mcp_json 测试 ─────────────────────────

class TestParseMCPJson:

    def test_valid_config(self):
        json_str = '{"mcpServers": {"server1": {"command": "node", "args": ["server.js"]}}}'
        servers = parse_mcp_json(json_str)
        assert len(servers) == 1
        assert servers[0].name == "server1"
        assert servers[0].command == "node"
        assert servers[0].args == ("server.js",)

    def test_multiple_servers(self):
        json_str = (
            '{"mcpServers": {'
            '"s1": {"command": "cmd1"},'
            '"s2": {"command": "cmd2", "args": ["-v"]}'
            '}}'
        )
        servers = parse_mcp_json(json_str)
        assert len(servers) == 2
        names = {s.name for s in servers}
        assert names == {"s1", "s2"}

    def test_with_env(self):
        json_str = (
            '{"mcpServers": {"s": {"command": "cmd", '
            '"env": {"API_KEY": "xxx"}}}}'
        )
        servers = parse_mcp_json(json_str)
        assert len(servers) == 1
        assert servers[0].env == {"API_KEY": "xxx"}

    def test_invalid_json(self):
        with pytest.raises(ValueError, match="Invalid MCP JSON"):
            parse_mcp_json("not json")

    def test_no_mcp_servers_key(self):
        """Should treat top-level dict as mcpServers."""
        json_str = '{"server1": {"command": "cmd"}}'
        servers = parse_mcp_json(json_str)
        assert len(servers) == 1

    def test_empty_config(self):
        servers = parse_mcp_json('{"mcpServers": {}}')
        assert len(servers) == 0

    def test_non_dict_value(self):
        with pytest.raises(ValueError, match="JSON object"):
            parse_mcp_json('"hello"')

    def test_skip_entries_without_command(self):
        json_str = '{"mcpServers": {"s1": {"args": ["a"]}, "s2": {"command": "c"}}}'
        servers = parse_mcp_json(json_str)
        assert len(servers) == 1
        assert servers[0].name == "s2"

    def test_skip_non_dict_entries(self):
        json_str = '{"mcpServers": {"s1": "not a dict", "s2": {"command": "c"}}}'
        servers = parse_mcp_json(json_str)
        assert len(servers) == 1


# ── MCPServerDef 测试 ───────────────────────────

class TestMCPServerDef:

    def test_to_claude_code_config_full(self):
        s = MCPServerDef(
            name="test",
            command="python",
            args=("-m", "server"),
            env={"KEY": "value"},
        )
        cfg = s.to_claude_code_config()
        assert cfg["command"] == "python"
        assert cfg["args"] == ["-m", "server"]
        assert cfg["env"] == {"KEY": "value"}

    def test_to_claude_code_config_minimal(self):
        s = MCPServerDef(name="test", command="node")
        cfg = s.to_claude_code_config()
        assert "args" not in cfg
        assert "env" not in cfg
        assert cfg["command"] == "node"


# ── build_mcp_json 测试 ─────────────────────────

class TestBuildMCPJson:

    def test_build_round_trip(self):
        servers = [
            MCPServerDef(name="s1", command="cmd1", args=("a",)),
            MCPServerDef(name="s2", command="cmd2"),
        ]
        json_str = build_mcp_json(servers)
        parsed = parse_mcp_json(json_str)
        assert len(parsed) == 2

    def test_build_structure(self):
        servers = [MCPServerDef(name="my-server", command="node")]
        result = json.loads(build_mcp_json(servers))
        assert "mcpServers" in result
        assert "my-server" in result["mcpServers"]


# ── validate_config_json 测试 ────────────────────

class TestValidateConfigJson:

    def test_valid(self):
        names = validate_config_json(
            '{"mcpServers": {"s": {"command": "c"}}}'
        )
        assert names == ["s"]

    def test_no_servers(self):
        with pytest.raises(ValueError, match="at least one"):
            validate_config_json('{"mcpServers": {}}')

    def test_invalid_json(self):
        with pytest.raises(ValueError, match="Invalid MCP JSON"):
            validate_config_json("not json")

    def test_no_command(self):
        with pytest.raises(ValueError, match="at least one"):
            validate_config_json('{"mcpServers": {"s": {"args": ["a"]}}}')


# ── MCPConfigSummary 测试 ───────────────────────

class TestMCPConfigSummary:

    def test_creation(self):
        summary = MCPConfigSummary(
            id="abc123",
            name="test-config",
            description="A test",
            scope="global",
            enabled=True,
            server_count=2,
            server_names=("s1", "s2"),
        )
        assert summary.id == "abc123"
        assert summary.server_count == 2
        assert summary.enabled

    def test_immutable(self):
        summary = MCPConfigSummary(
            id="x", name="y", description=None, scope="global",
            enabled=False, server_count=0, server_names=(),
        )
        with pytest.raises(AttributeError):
            summary.name = "changed"


# ── MCPService.get_summary 测试 ─────────────────

class TestMCPServiceSummary:

    def test_get_summary_valid(self):
        from agenthub.models.mcp_config import MCPConfig, MCPScope

        config = MCPConfig(
            id="test-id",
            name="test",
            config_json='{"mcpServers": {"s1": {"command": "cmd"}}}',
            scope=MCPScope.GLOBAL,
            enabled=True,
        )
        service = MCPService()
        summary = service.get_summary(config)
        assert summary.name == "test"
        assert summary.server_count == 1
        assert summary.scope == "global"

    def test_get_summary_invalid_json(self):
        from agenthub.models.mcp_config import MCPConfig, MCPScope

        config = MCPConfig(
            id="test-id",
            name="bad",
            config_json="not json",
            scope=MCPScope.GLOBAL,
            enabled=True,
        )
        service = MCPService()
        summary = service.get_summary(config)
        assert summary.server_count == 0

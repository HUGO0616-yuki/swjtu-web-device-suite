"""MCP 管理屏幕。

可视化 MCP 服务器配置，启用/禁用、编辑。
"""

from __future__ import annotations

from textual.app import ComposeResult
from textual.binding import Binding
from textual.containers import Horizontal, Vertical, VerticalScroll
from textual.screen import Screen
from textual.widgets import Button, Input, Label, Static, Switch


class MCPCard(Static):
    """单个 MCP 配置卡片。"""

    def __init__(
        self,
        config_id: str,
        name: str,
        server_count: int,
        scope: str,
        enabled: bool,
        **kwargs,
    ) -> None:
        super().__init__(**kwargs)
        self._config_id = config_id
        self._name = name
        self._server_count = server_count
        self._scope = scope
        self._enabled = enabled

    def compose(self) -> ComposeResult:
        status = "ON" if self._enabled else "OFF"
        with Horizontal(classes="mcp-card-row"):
            yield Label(
                f"[{status}] {self._name} ({self._server_count} servers, {self._scope})",
                classes="mcp-name",
            )
            yield Switch(value=self._enabled, id=f"mcp-switch-{self._config_id[:8]}")
            yield Button(
                "Delete",
                variant="error",
                classes="mcp-delete",
                id=f"mcp-del-{self._config_id[:8]}",
            )


class MCPManagerScreen(Screen):
    """MCP 管理屏幕。"""

    BINDINGS = [
        Binding("a", "add_config", "Add"),
        Binding("r", "refresh", "Refresh"),
        Binding("escape", "go_back", "Back"),
    ]

    def compose(self) -> ComposeResult:
        with Vertical(id="mcp-screen"):
            yield Label("MCP Server Management", classes="screen-title")

            with Horizontal(id="mcp-add-form"):
                yield Input(placeholder="Config name", id="mcp-name-input")
                yield Input(
                    placeholder='JSON: {"mcpServers": {...}}',
                    id="mcp-json-input",
                )
                yield Button("Add [A]", variant="primary", id="btn-add-mcp")

            yield Label("Configurations", classes="section-title")
            with VerticalScroll(id="mcp-list"):
                yield Static("Loading...", id="mcp-placeholder")

    async def on_mount(self) -> None:
        await self._load_configs()

    async def _load_configs(self) -> None:
        """Load and display MCP configs."""
        from agenthub.services.mcp_service import MCPService

        mcp_list = self.query_one("#mcp-list", VerticalScroll)
        mcp_list.remove_children()

        try:
            service = MCPService()
            configs = await service.list_configs()

            if not configs:
                mcp_list.mount(Static("No MCP configurations. Add one above."))
                return

            for config in configs:
                summary = service.get_summary(config)
                card = MCPCard(
                    config_id=summary.id,
                    name=summary.name,
                    server_count=summary.server_count,
                    scope=summary.scope,
                    enabled=summary.enabled,
                )
                mcp_list.mount(card)

        except Exception as exc:
            mcp_list.mount(Static(f"Error: {exc}"))

    async def on_button_pressed(self, event: Button.Pressed) -> None:
        button_id = event.button.id

        if button_id == "btn-add-mcp":
            await self._add_config()
        elif button_id and button_id.startswith("mcp-del-"):
            config_id_prefix = button_id.replace("mcp-del-", "")
            await self._delete_config(config_id_prefix)

    async def on_switch_changed(self, event: Switch.Changed) -> None:
        """Handle MCP enable/disable toggle."""
        switch_id = event.switch.id
        config_id_prefix = switch_id.replace("mcp-switch-", "")

        from agenthub.services.mcp_service import MCPService

        service = MCPService()
        configs = await service.list_configs()
        for config in configs:
            if config.id[:8] == config_id_prefix:
                await service.toggle_enabled(config.id, event.value)
                await self._load_configs()
                break

    async def _add_config(self) -> None:
        """Add a new MCP config."""
        name = self.query_one("#mcp-name-input", Input).value.strip()
        json_str = self.query_one("#mcp-json-input", Input).value.strip()

        if not name or not json_str:
            self.notify("Name and JSON required", severity="warning")
            return

        try:
            from agenthub.services.mcp_service import MCPService

            service = MCPService()
            await service.create_config(name=name, config_json=json_str)
            self.notify(f"MCP config '{name}' created")
            await self._load_configs()
        except Exception as exc:
            self.notify(f"Failed: {exc}", severity="error")

    async def _delete_config(self, config_id_prefix: str) -> None:
        """Delete an MCP config."""
        from agenthub.services.mcp_service import MCPService

        service = MCPService()
        configs = await service.list_configs()
        for config in configs:
            if config.id[:8] == config_id_prefix:
                await service.delete_config(config.id)
                self.notify(f"MCP config '{config.name}' deleted")
                await self._load_configs()
                break

    def action_refresh(self) -> None:
        import asyncio
        asyncio.create_task(self._load_configs())

    def action_add_config(self) -> None:
        self.query_one("#mcp-name-input", Input).focus()

    def action_go_back(self) -> None:
        app = self.app
        if hasattr(app, "action_show_dashboard"):
            app.action_show_dashboard()

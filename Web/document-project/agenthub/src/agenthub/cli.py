"""AgentHub CLI 入口。"""

from __future__ import annotations

import click


@click.group(invoke_without_command=True)
@click.option("--tui", "launch_tui", is_flag=True, help="启动 TUI 界面")
@click.option("--web", "launch_web", is_flag=True, help="启动 Web API 服务")
@click.option("--port", default=8888, type=int, help="Web API 端口")
@click.pass_context
def main(
    ctx: click.Context,
    launch_tui: bool,
    launch_web: bool,
    port: int,
) -> None:
    """智能体码头 - 个性化 AI Agent 管理工具。"""
    ctx.ensure_object(dict)

    if launch_tui or (not launch_web and ctx.invoked_subcommand is None):
        _launch_tui()
    elif launch_web:
        _launch_web(port)


@main.command()
def tui() -> None:
    """启动 TUI 界面。"""
    _launch_tui()


@main.command()
@click.option("--port", default=8888, type=int, help="服务端口")
@click.option("--host", default="0.0.0.0", help="监听地址")
def serve(port: int, host: str) -> None:
    """启动 Web API 服务。"""
    _launch_web(port, host)


@main.command()
def init() -> None:
    """初始化配置和数据目录。"""
    from agenthub.config import ConfigManager

    config = ConfigManager()
    config.initialize()
    click.echo("✓ AgentHub 初始化完成")
    click.echo(f"  配置文件: {config.config_path}")
    click.echo(f"  数据目录: {config.data_dir}")


@main.command()
def status() -> None:
    """查看当前运行状态。"""
    click.echo("AgentHub 状态:")
    click.echo("  未实现 - 请使用 tui 或 serve 命令")


def _launch_tui() -> None:
    """启动 Textual TUI 应用。"""
    from agenthub.tui.app import AgentHubApp

    app = AgentHubApp()
    app.run()


def _launch_web(port: int, host: str = "0.0.0.0") -> None:
    """启动 FastAPI Web 服务。"""
    import uvicorn

    uvicorn.run(
        "agenthub.api.app:create_app",
        factory=True,
        host=host,
        port=port,
        reload=False,
    )


if __name__ == "__main__":
    main()

"""
pi (earendil-works/pi coding agent) Hook Protocol Handler (Pure Function).

pi 没有命令钩子，只有 TypeScript 扩展。扩展（正本 backend/harness/pi-extension.ts，挂法见该文件开头）
把 pi 的事件翻成和 opencode 插件相同的事件和 payload，从 stdin 交给
`run_gateway.py <事件> --adapter pi`。事件、payload 和返回值见 adapters/opencode.py 开头，
处理逻辑也共用（handle_plugin_event）。工具名和参数按 pi 原样匹配
（bash、powershell、read、edit、write，路径字段是 path）；pi 的 MCP 工具本来就叫 mcp__<服务器>__<工具>。
"""

from __future__ import annotations

from typing import Any

from backend.db import HoronDB
from backend.harness.adapters.opencode import handle_plugin_event

ADAPTER = "pi"


def handle_pi(
    event_name: str,
    payload: dict[str, Any],
    db: HoronDB,
) -> tuple[int, dict[str, Any] | None, str | None]:
    """处理 pi 扩展转来的事件。返回 (exit_code, stdout_dict, stderr)。"""
    return handle_plugin_event(event_name, payload, db, adapter=ADAPTER)

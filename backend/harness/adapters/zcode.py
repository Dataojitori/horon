"""
ZCode Hook Protocol Handler (Pure Function).

协议与 Claude Code 相同，复用 handle_claude_code。ZCode 忽略非 JSON 的 stdout，
所以 SessionStart / UserPromptSubmit 的提醒放进 additionalContext。
"""

from __future__ import annotations

from typing import Any

from backend.db import HoronDB
from backend.harness.adapters.claude_code import as_context_json, handle_claude_code

ADAPTER = "zcode"


def handle_zcode(
    event_name: str,
    payload: dict[str, Any],
    db: HoronDB,
) -> tuple[int, str | dict[str, Any] | None, str | None]:
    """处理 ZCode 的钩子事件。返回 (exit_code, stdout, stderr)。"""
    exit_code, stdout, stderr = handle_claude_code(event_name, payload, db, adapter=ADAPTER)
    if event_name in ("SessionStart", "UserPromptSubmit"):
        stdout = as_context_json(event_name, stdout)
    return exit_code, stdout, stderr

"""
Qoder / Qoder CLI Hook Protocol Handler (Pure Function).

协议与 Claude Code 相同，复用 handle_claude_code，只改以下几处：
- SessionStart / UserPromptSubmit 的提醒放进 additionalContext。
- Stop 拦截用 exit 2 + stderr。
- QueryEnd（打断、出错）时补一次 end_turn。
- SessionStart 把会话 ID 写进 QODER_ENV_FILE，Bash 里的 cli.py 靠它认会话。
"""

from __future__ import annotations

import os
import shlex
from typing import Any

from backend.db import HoronDB
from backend.harness.adapters.claude_code import handle_claude_code
from backend.harness.core import end_turn, sync_session

ADAPTER = "qoder"


def handle_qoder(
    event_name: str,
    payload: dict[str, Any],
    db: HoronDB,
) -> tuple[int, str | dict[str, Any] | None, str | None]:
    """处理 Qoder 的钩子事件。返回 (exit_code, stdout, stderr)。"""
    if event_name == "QueryEnd":
        sync_session(db, ADAPTER)
        end_turn(db)
        return 0, None, None

    if event_name == "SessionStart" and (env_file := os.environ.get("QODER_ENV_FILE")):
        with open(env_file, "a", encoding="utf-8") as f:
            f.write(f"export HORON_QODER_SESSION_ID={shlex.quote(db.session_id)}\n")

    exit_code, stdout, stderr = handle_claude_code(event_name, payload, db, adapter=ADAPTER)

    if event_name in ("SessionStart", "UserPromptSubmit") and isinstance(stdout, str) and stdout:
        return exit_code, {"hookSpecificOutput": {"hookEventName": event_name, "additionalContext": stdout}}, stderr

    if event_name == "Stop" and isinstance(stdout, dict) and stdout.get("decision") == "block":
        return 2, None, f"{stdout.get('reason', '')}\n"

    return exit_code, stdout, stderr

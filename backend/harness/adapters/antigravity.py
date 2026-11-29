"""
Antigravity / Cursor IDE Hook Protocol Handler (Pure Function).
"""

from __future__ import annotations

import json
import logging
import os
from pathlib import Path
from typing import Any

from backend.db import HoronDB
from backend.harness.core import drain, end_turn, guard, sense, sync_session, wrap_harness_message

logger = logging.getLogger("horon.harness.adapters.antigravity")


def _extract_text(content: Any) -> str:
    """安全提取步骤内容中的纯文本（兼容纯字符串、字典或结构化 block 列表）。"""
    if isinstance(content, str):
        return content
    if isinstance(content, list):
        chunks: list[str] = []
        for item in content:
            if isinstance(item, str):
                chunks.append(item)
            elif isinstance(item, dict):
                if "text" in item and isinstance(item["text"], str):
                    chunks.append(item["text"])
                elif "content" in item and isinstance(item["content"], str):
                    chunks.append(item["content"])
        return "\n".join(chunks).strip()
    if isinstance(content, dict):
        if "text" in content and isinstance(content["text"], str):
            return content["text"]
        if "content" in content and isinstance(content["content"], str):
            return content["content"]
    return ""


def _system_step(text: str) -> dict[str, Any]:
    """把提醒包成反重力的 systemMessage 步骤。

    用 userMessage 注入时，模型看到的就是“用户又说了一句”，Gemini 对 user 角色的话
    盲从得最厉害。systemMessage 会被反重力包成「The following is a <SYSTEM_MESSAGE>
    not actually sent by the user...」交给模型，明说这不是用户发的。
    格式见 agy-customizations/docs/hooks.md：systemMessage 要嵌套对象，不能是字符串。
    """
    return {"systemMessage": {"systemMessage": text}}


def get_latest_transcript_entries(transcript_path: str | None, max_entries: int = 10) -> list[dict[str, Any]]:
    """从 transcript.jsonl 日志文件中倒序读取最新的步骤记录。"""
    if not transcript_path:
        return []
    p = Path(transcript_path)
    if not p.exists() or not p.is_file():
        return []

    entries: list[dict[str, Any]] = []
    chunk_size = 64 * 1024

    try:
        with open(p, "rb") as f:
            f.seek(0, os.SEEK_END)
            file_size = f.tell()
            if file_size == 0:
                return []

            cursor = file_size
            buffer = b""

            while cursor > 0 and len(entries) < max_entries:
                read_size = min(chunk_size, cursor)
                cursor -= read_size
                f.seek(cursor)
                chunk = f.read(read_size)
                buffer = chunk + buffer

                lines = buffer.split(b"\n")
                if cursor > 0:
                    buffer = lines[0]
                    complete_lines = lines[1:]
                else:
                    buffer = b""
                    complete_lines = lines

                for raw_line in reversed(complete_lines):
                    line_str = raw_line.decode("utf-8", errors="replace").strip()
                    if not line_str:
                        continue
                    try:
                        data = json.loads(line_str)
                        if isinstance(data, dict):
                            entries.append(data)
                            if len(entries) >= max_entries:
                                break
                    except Exception:
                        continue

            if buffer and len(entries) < max_entries:
                line_str = buffer.decode("utf-8", errors="replace").strip()
                if line_str:
                    try:
                        data = json.loads(line_str)
                        if isinstance(data, dict):
                            entries.append(data)
                    except Exception:
                        pass

        return entries
    except Exception as e:
        logger.debug(f"Failed to read transcript: {e}")
        return []


def handle_antigravity(event_name: str, payload: dict[str, Any], db: HoronDB) -> dict[str, Any]:
    """处理 Antigravity / Cursor 的 Hook 事件并返回响应字典。"""
    if event_name == "PreInvocation":
        notifications: list[str] = []
        if init_msg := sync_session(db, "antigravity"):
            notifications.append(init_msg)

        # PreInvocation 在同一回合的每次模型调用前都会发生。只有第一次调用
        # 代表新的用户回合；否则会在工具调用之间误清 turn 传感器，并重复感知同一条用户消息。
        if payload.get("invocationNum") == 0:
            end_turn(db)

            # 从 transcript 提取用户最新真实输入
            transcript_path = payload.get("transcriptPath")
            entries = get_latest_transcript_entries(transcript_path, max_entries=5)
            user_text = ""
            # 宿主切模型等设置变更也记成 source=USER 的步骤（type=USER_SETTINGS_CHANGE，
            # 正文含 "Gemini 3.8 Flash" 之类），排在真实发言之后；不跳过就会把它当成她说的话去感知。
            for entry in entries:
                if entry.get("type") == "USER_SETTINGS_CHANGE":
                    continue
                if entry.get("source") in ("USER_EXPLICIT", "USER"):
                    content = _extract_text(entry.get("content", ""))
                    if not content:
                        continue
                    user_text = content
                    break

            if user_text:
                fired = sense(db, event_type="user_message", text=user_text)
                notifications.extend(fired)

        if broadcast := drain(db, extra_messages=notifications):
            return {"injectSteps": [_system_step(broadcast)]}
        return {}

    elif event_name == "PreToolUse":
        sync_session(db, "antigravity")

        tool_call = payload.get("toolCall", {})
        tool_name = tool_call.get("name") or payload.get("toolName") or payload.get("tool", "")
        tool_args = (
            tool_call.get("args")
            or tool_call.get("arguments")
            or tool_call.get("parameters")
            or tool_call.get("input")
            or payload.get("toolInput")
            or payload.get("args")
            or {}
        )

        allowed, deny_reason, fired = guard(db, tool_name, tool_args)
        if not allowed:
            deny_items = [*fired, deny_reason] if deny_reason else fired
            return {
                "decision": "deny",
                "reason": wrap_harness_message(deny_items),
            }

        if fired:
            db.push_pending_notifications(fired)
        return {"decision": "allow"}

    elif event_name == "PostToolUse":
        sync_session(db, "antigravity")

        tool_call = payload.get("toolCall", {})
        tool_name = tool_call.get("name") or payload.get("toolName") or payload.get("tool", "")
        error = payload.get("error")
        result = payload.get("result") if payload.get("result") is not None else payload.get("output")
        if result is None:
            result = payload.get("response")

        result_str = json.dumps(result, ensure_ascii=False) if isinstance(result, (dict, list)) else (str(result) if result is not None else "")
        combined = f"{error}\n{result_str}" if error else result_str

        fired = sense(db, event_type="tool_result", text=combined, tool_name=tool_name)
        if fired:
            db.push_pending_notifications(fired)
        return {}

    elif event_name == "PostInvocation":
        sync_session(db, "antigravity")

        transcript_path = payload.get("transcriptPath")
        entries = get_latest_transcript_entries(transcript_path, max_entries=5)
        # 只看最新一条模型步骤。只调工具不说话的步骤也是 PLANNER_RESPONSE，
        # 只是没有 content；这时本次调用就算没说话，不能继续往前翻——
        # 往前翻会拿到上一回合的回复，把旧话当新话再感知一遍（误报「说了记住但没写入」）。
        model_text = ""
        for entry in entries:
            if entry.get("type") == "PLANNER_RESPONSE" and entry.get("source") == "MODEL":
                model_text = _extract_text(entry.get("content", "")).strip()
                break

        fired_msgs: list[str] = []
        if model_text:
            fired_msgs = sense(db, event_type="model_message", text=model_text)

        if fired_msgs and (broadcast := wrap_harness_message(fired_msgs)):
            return {
                "injectSteps": [_system_step(broadcast)],
                "terminationBehavior": "force_continue",
            }
        return {}

    elif event_name == "Stop":
        sync_session(db, "antigravity")

        pending = db.pop_pending_notifications()
        if pending:
            return {
                "decision": "continue",
                "reason": wrap_harness_message(pending),
            }

        end_turn(db)
        return {"decision": "allow"}

    return {}

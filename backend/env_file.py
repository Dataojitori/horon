"""读仓库根目录的 .env；读之前把改过名的旧变量在文件里换成新名字。

所有入口（CLI、钩子、服务、integrity 补向量）都经 load_env 读 .env，代码里不认旧名字：
旧名字在第一次启动时被改写进文件，以后就不存在了。原文件先备份成 .env.bak（已有就加时间戳）。

现在的改名规则（模型服务改成按服务配置地址、key、模型之后）：
    OPENROUTER_API_KEY=k   -> HORON_EMBEDDING_API_KEY=k、HORON_NAMER_API_KEY=k、HORON_JEV_API_KEY=k
                              （某个服务已经在文件里配了地址或 key 的，不动它）
    OPENCODE_GO_API_KEY=k  -> 起名改走 OpenCode Go：HORON_NAMER_BASE_URL / _API_KEY / _MODEL
                              （值为空就只注释掉旧行，不写新行）
旧行不删，前面加 "# " 注释掉，新行写在它下面；文件里别处同名的空占位行（如 `HORON_NAMER_API_KEY=`）
也注释掉，否则 dotenv 后读到的空值会盖掉改名写进去的值。

新会话开局几个钩子进程会同时启动，所以改写在 .env.migrating 这把锁里做，拿到锁后重读文件：
别的进程已经改好了就什么都不做。
"""

from __future__ import annotations

import io
import os
import re
import shutil
import sys
import time
from datetime import datetime
from pathlib import Path

from dotenv import dotenv_values, load_dotenv

_SERVICES = ("EMBEDDING", "NAMER", "JEV")
_OLD_NAMES = ("OPENROUTER_API_KEY", "OPENCODE_GO_API_KEY")
_GO_BASE_URL = "https://opencode.ai/zen/go/v1"
_GO_NAMER_MODEL = "gpt-6-luna"
_LINE = re.compile(r"^\s*(?:export\s+)?([A-Za-z_][A-Za-z0-9_]*)\s*=(.*)$")
_LOCK_WAIT_SECONDS = 10
_LOCK_STALE_SECONDS = 60  # 拿着锁的进程崩了留下的锁，过了这么久就当作废


def _lines(text: str) -> list[str]:
    """按 \\n 或 \\r\\n 切行（不像 str.splitlines 那样也在 \\x0b、U+2028 之类处切）。"""
    lines = re.split(r"\r?\n", text)
    return lines[:-1] if text.endswith("\n") else lines


def _key(line: str) -> str | None:
    m = _LINE.match(line)
    return m.group(1) if m else None


def _has_old_names(text: str) -> bool:
    return any(_key(line) in _OLD_NAMES for line in _lines(text))


def _renamed_lines(old: str, raw_value: str, values: dict[str, str | None]) -> list[str]:
    """旧变量 old（原样的值文本 raw_value）换成的新行；返回空列表表示只注释掉旧行、不写新行。"""
    value = (values.get(old) or "").strip()
    if not value:
        return []
    configured = {s for s in _SERVICES
                  if values.get(f"HORON_{s}_BASE_URL") or values.get(f"HORON_{s}_API_KEY")}
    if old == "OPENCODE_GO_API_KEY":
        if "NAMER" in configured:
            return []
        return [f"HORON_NAMER_BASE_URL={_GO_BASE_URL}",
                f"HORON_NAMER_API_KEY={raw_value}",
                f"HORON_NAMER_MODEL={_GO_NAMER_MODEL}"]
    # OPENROUTER_API_KEY：同一个文件里还有 Go 的 key 时，起名归 Go
    skip = configured | ({"NAMER"} if (values.get("OPENCODE_GO_API_KEY") or "").strip() else set())
    return [f"HORON_{s}_API_KEY={raw_value}" for s in _SERVICES if s not in skip]


def _rewrite(text: str) -> tuple[str, list[str]]:
    """返回 (改名后的全文, 改了哪些旧名字)。值只从 text 本身解析，不再读文件。"""
    newline = "\r\n" if "\r\n" in text else "\n"
    values = dotenv_values(stream=io.StringIO(text))
    out: list[str] = []
    renamed: list[str] = []
    written: set[str] = set()
    for line in _lines(text):
        old = _key(line)
        if old not in _OLD_NAMES:
            out.append(line)
            continue
        renamed.append(old)
        out.append(f"# {line}")
        new = _renamed_lines(old, _LINE.match(line).group(2).strip(), values)
        written |= {_key(n) for n in new}
        out.extend(new)

    def empty_placeholder(line: str) -> bool:
        key = _key(line)
        return key in written and not (dotenv_values(stream=io.StringIO(line)).get(key) or "").strip()

    out = [f"# {line}" if empty_placeholder(line) else line for line in out]
    return newline.join(out) + (newline if text.endswith("\n") else ""), renamed


def _acquire(lock: Path) -> bool:
    """拿 .env.migrating 锁；等不到返回 False（这次不改名，照常读文件）。"""
    deadline = time.monotonic() + _LOCK_WAIT_SECONDS
    while True:
        try:
            os.close(os.open(lock, os.O_CREAT | os.O_EXCL | os.O_WRONLY))
            return True
        except FileExistsError:
            try:
                if time.time() - lock.stat().st_mtime > _LOCK_STALE_SECONDS:
                    lock.unlink(missing_ok=True)
                    continue
            except FileNotFoundError:
                continue
            if time.monotonic() > deadline:
                return False
            time.sleep(0.05)


def migrate_env_file(path: Path) -> list[str]:
    """把 path 里的旧变量名改成新名字，返回改了哪些旧名字（没改返回空列表，文件不动）。"""
    try:
        if not _has_old_names(path.read_bytes().decode("utf-8")):
            return []
    except FileNotFoundError:
        return []
    lock = path.with_name(path.name + ".migrating")
    if not _acquire(lock):
        return []
    try:
        text = path.read_bytes().decode("utf-8")  # 等锁期间别的进程可能已经改好了
        if not _has_old_names(text):
            return []
        new_text, renamed = _rewrite(text)
        backup = path.with_name(path.name + ".bak")
        if backup.exists():
            backup = path.with_name(f"{path.name}.bak.{datetime.now():%Y%m%d%H%M%S}")
        tmp = path.with_name(f"{path.name}.tmp.{os.getpid()}")
        try:
            with open(tmp, "w", encoding="utf-8", newline="") as f:
                f.write(new_text)
            shutil.copymode(path, tmp)  # .env 常是 600，别让改写后的文件变成谁都能读
            shutil.copy2(path, backup)
            try:
                os.replace(tmp, path)
            except OSError:
                backup.unlink(missing_ok=True)
                raise
        finally:
            tmp.unlink(missing_ok=True)
    finally:
        lock.unlink(missing_ok=True)
    print(f"[Horon] .env: renamed {', '.join(renamed)} to the HORON_*_API_KEY settings "
          f"(backup: {backup.name})", file=sys.stderr)
    return renamed


def load_env(path: Path) -> None:
    """改名（见模块说明）后 load_dotenv(path)。改名失败不挡启动，照常读文件。"""
    try:
        migrate_env_file(path)
    except OSError as e:
        print(f"[Horon] .env rename skipped: {e}", file=sys.stderr)
    load_dotenv(path)

"""Database integrity checks run at session start.

Three things can go wrong in the database that no write path catches:
- a when_to_read has no embedding, or one from an older embedding model. Setting a
  when_to_read embeds it right after commit, but if that call fails (no key, network,
  API error) the failure is only logged, and the node silently drops out of
  search_semantic. Embedding takes an API call per node, so it is repaired in a
  background process (`python -m backend.integrity`) instead of inside the hook.
- a composition member (compose_members) is not a sensor or logic node. Only a judgement
  call can fix that, so it is reported in the session-start broadcast.
- a sensor or guard rule holds a regex that does not compile. Binding rejects these, so they
  come from rows older than that check or from a restored backup. Reported the same way.
"""

from __future__ import annotations

import hashlib
import logging
import os
import re
import subprocess
import sys
import time
from pathlib import Path
from typing import Iterator, NamedTuple

from backend.embedding import sync_embeddings
from backend.llm import CostMeter, embedding_dimensions, embedding_model

logger = logging.getLogger("horon.integrity")

_PROJECT_ROOT = Path(__file__).resolve().parent.parent

# 同一个库同一时刻只跑一个补向量进程：重复起的进程会把同一批书腰各嵌一遍，白花钱。
# 进程被杀掉会留下锁文件，超过这个秒数的锁当作过期。
_BACKFILL_LOCK_STALE_SECONDS = 15 * 60


def backfill_lock_path(db_path: Path) -> Path:
    """db_path（已 resolve）对应的补向量锁文件。放在 .horon-local/ 下（已被 git 忽略），
    不放库旁边：库默认就在仓库根目录。文件名带库的完整路径的哈希，同名的不同库各用各的锁。"""
    digest = hashlib.sha1(str(db_path).encode("utf-8")).hexdigest()[:16]
    return _PROJECT_ROOT / ".horon-local" / f"backfill-{db_path.name}-{digest}.lock"


def claim_backfill(db_path: Path) -> bool:
    """抢这个库的补向量锁；抢到返回 True，已有进程在补返回 False。
    抢到的一方补完自己删锁：backfill_lock_path(db_path).unlink(missing_ok=True)。"""
    lock = backfill_lock_path(db_path)
    lock.parent.mkdir(exist_ok=True)
    for _ in range(2):
        try:
            os.close(os.open(lock, os.O_CREAT | os.O_EXCL | os.O_WRONLY))
            return True
        except FileExistsError:
            try:
                if time.time() - lock.stat().st_mtime < _BACKFILL_LOCK_STALE_SECONDS:
                    return False
                lock.unlink()
            except FileNotFoundError:
                pass
    return False


def stale_embeddings(db) -> list[tuple[int, str]]:
    """Nodes whose when_to_read needs (re-)embedding.

    Input: an open HoronDB.
    Output: (id, when_to_read) for every node with a non-empty when_to_read that has no
    row in concept_embeddings, or whose row was made by a model other than embedding_model(),
    or whose vector is not embedding_dimensions() long. When that is None (the model's native
    length) the length is not compared: one model always returns the same length.
    """
    dimensions = embedding_dimensions()
    expected_bytes = dimensions * 4 if dimensions is not None else None
    rows = db.conn.execute(
        "SELECT c.id, c.when_to_read FROM concepts c "
        "LEFT JOIN concept_embeddings ce ON c.id = ce.concept_id "
        "WHERE c.when_to_read IS NOT NULL AND c.when_to_read != '' "
        "AND (ce.embedding IS NULL OR ce.embedding_model IS NOT ? "
        "OR (? IS NOT NULL AND length(ce.embedding) != ?))",
        (embedding_model(), expected_bytes, expected_bytes),
    ).fetchall()
    return [(r["id"], r["when_to_read"]) for r in rows]


def circuit_violations(db) -> list[str]:
    """Composition members that are not sensor or logic nodes.

    Input: an open HoronDB.
    Output: one line per violation, "[parent id] parent name (role) → [member id] member
    name (role)"; empty when every member is a circuit node.
    """
    rows = db.conn.execute(
        "SELECT cm.parent_concept_id AS pid, p.name AS pname, p.role AS prole, "
        "cm.member_concept_id AS mid, m.name AS mname, m.role AS mrole "
        "FROM compose_members cm "
        "JOIN concepts p ON cm.parent_concept_id = p.id "
        "JOIN concepts m ON cm.member_concept_id = m.id "
        "WHERE m.role NOT IN ('sensor', 'logic') ORDER BY cm.parent_concept_id"
    ).fetchall()
    return [f"[{r['pid']}] {r['pname']}（{r['prole']}）→ [{r['mid']}] {r['mname']}（{r['mrole']}）"
            for r in rows]


def broken_regexes(db) -> list[str]:
    """Stored sensor and guard rules whose regex does not compile.

    Input: an open HoronDB.
    Output: one line per bad regex, "[node id] node name field 'pattern': error"; empty when
    every rule compiles.
    """
    columns = (("sensor_hooks", "sensor_concept_id", "tool"),
               ("sensor_hooks", "sensor_concept_id", "match_pattern"),
               ("tool_guards", "guard_concept_id", "tool"),
               ("tool_guards", "guard_concept_id", "args_pattern"))
    problems = []
    for table, id_column, field in columns:
        rows = db.conn.execute(
            f"SELECT t.{id_column} AS cid, c.name, t.{field} AS pattern FROM {table} t "
            f"JOIN concepts c ON t.{id_column} = c.id WHERE t.{field} IS NOT NULL"
        ).fetchall()
        for r in rows:
            try:
                re.compile(r["pattern"])
            except Exception as e:
                problems.append(f"[{r['cid']}] {r['name']} {field} {r['pattern']!r}: {e}")
    return problems


def check_at_session_start(db, start_repair: bool = True) -> str | None:
    """Run the checks; start the embedding repair in the background if needed.

    Input: an open HoronDB (called once per new session from sync_session).
    start_repair=False skips the repair, for callers that run it themselves.
    Side effect: when start_repair is true and stale_embeddings is non-empty (and no repair
    is already running on this database), spawns `python -m backend.integrity --db <this database>`
    detached from the hook, so the hook does not wait on embedding API calls.
    Output: broadcast text listing circuit violations and broken regexes, one item per line,
    or None when there are none. The embedding repair is not announced; failures land in the repair process's log.
    """
    # HORON_EMBEDDING_DIMENSIONS 写错时不补向量，把错报进广播，其余检查照跑
    setting_error = None
    try:
        stale = start_repair and stale_embeddings(db)
    except RuntimeError as e:
        stale, setting_error = False, f"嵌入设置有误，书腰向量没有补：{e}"
    if stale and claim_backfill(db.db_path):
        # CREATE_NO_WINDOW alone: the child gets its own hidden console. DETACHED_PROCESS would leave it
        # with none, and a venv's python.exe is a launcher whose real interpreter then opens a visible one.
        flags = subprocess.CREATE_NO_WINDOW if sys.platform == "win32" else 0
        try:
            subprocess.Popen([sys.executable, "-m", "backend.integrity", "--db", str(db.db_path)],
                             cwd=_PROJECT_ROOT,
                             stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                             creationflags=flags, start_new_session=sys.platform != "win32")
        except Exception:
            backfill_lock_path(db.db_path).unlink(missing_ok=True)
            raise
    problems = [setting_error] if setting_error else []
    violations = circuit_violations(db)
    if violations:
        problems.append("电路组合里混进了不是 sensor/logic 的成员，求值会出错，读这些节点改掉规则："
                        + "；".join(violations))
    broken = broken_regexes(db)
    if broken:
        problems.append("These rules have a broken regex. A broken sensor rule never fires and a broken "
                        "guard rule blocks calls until you bind it again with a valid regex: "
                        + "; ".join(broken))
    return "\n- ".join(problems) or None


class RepairedBatch(NamedTuple):
    written: int      # embeddings stored in this batch
    failed: int       # nodes whose request failed (the whole batch when it fails)
    cost_usd: float   # what this batch's embedding request cost


def iter_repair_embeddings(db, batch_size: int = 64) -> Iterator[RepairedBatch]:
    """Embed every node returned by stale_embeddings, batch_size nodes at a time (one request each,
    or a few smaller ones when the service caps the request size), and yield one RepairedBatch per batch.

    Input: an open HoronDB.
    Output: a RepairedBatch per batch, so a caller can bill each batch as soon as it is paid
    for. A node whose when_to_read changed meanwhile counts as neither written nor failed;
    its own write path embeds the new text.
    """
    stale = stale_embeddings(db)
    for start in range(0, len(stale), batch_size):
        batch = stale[start:start + batch_size]
        written = failed = 0
        with CostMeter() as meter:
            try:
                written = sync_embeddings(db, batch, timeout=120)
            except Exception as e:
                failed = len(batch)
                logger.warning("embedding for concepts %s..%s failed: %s", batch[0][0], batch[-1][0], e)
        yield RepairedBatch(written, failed, meter.cost_usd)


def repair_embeddings(db, batch_size: int = 64) -> tuple[int, int]:
    """iter_repair_embeddings run to the end. Output: (written, failed) in total."""
    written = failed = 0
    for batch in iter_repair_embeddings(db, batch_size):
        written += batch.written
        failed += batch.failed
    return written, failed


if __name__ == "__main__":
    import argparse
    from contextlib import closing

    from backend.env_file import load_env

    from backend.db import HoronDB, database_exists

    # 不靠从启动它的进程继承 HORON_EMBEDDING_* 等模型设置：手动跑、或由没读过 .env 的进程拉起时也能嵌。
    load_env(_PROJECT_ROOT / ".env")
    parser = argparse.ArgumentParser(description="Embed every node whose when_to_read has no current embedding.")
    parser.add_argument("--db", required=True, help="database file to repair")
    cli_args = parser.parse_args()

    (_PROJECT_ROOT / ".horon-local").mkdir(exist_ok=True)
    logging.basicConfig(filename=_PROJECT_ROOT / ".horon-local" / "integrity.log", level=logging.INFO,
                        format="%(asctime)s %(levelname)s %(message)s")
    # 这个 try 只管一件事：进程不管怎么结束（补完、库不在、出错），都删掉自己的锁文件。
    try:
        if not database_exists(cli_args.db):
            # 库在补向量进程启动前已被删掉：不重建
            logger.info("embedding repair skipped: database %s no longer exists", cli_args.db)
            sys.exit(0)
        # 这个进程脱离了发起它的请求，开销没法随那次请求返回，所以只记在日志里。
        with closing(HoronDB(session_id="integrity-repair", db_path=cli_args.db)) as repair_db, \
                CostMeter() as meter:
            written, failed = repair_embeddings(repair_db)
        logger.info("embedding repair of %s: %d written, %d failed, cost_usd=%.8f, input_tokens=%d",
                    cli_args.db, written, failed, meter.cost_usd, meter.summary()["input_tokens"])
    finally:
        backfill_lock_path(Path(cli_args.db).resolve()).unlink(missing_ok=True)

"""Query / read mixin for HoronDB."""
from __future__ import annotations

from contextlib import closing
from datetime import datetime, timedelta, timezone
from itertools import groupby, islice
from typing import Any, Literal

import numpy as np

from ._db_common import _now, parse_jev_questions, transactional
from .evaluator import load_active_states
from .embedding import embed_texts
from .llm import embedding_dimensions, embedding_model
from .models import (
    Concept, ComposeMemberDetail, MutationResult, ReadResult,
    TransitionSuggestion,
    SearchMatch, ConceptSearchResult, SensorHookDetail, ToolGuardDetail, InhibitionDetail,
)

_DECAY_GAMMA = 0.95
_PRUNING_THRESHOLD = 0.05
_AUTO_TRANSITION_STEP = 0.8
_TRANSITION_LOOKBACK_READS = 30  # record_transition 往回最多看的读取次数（一批算一次）
_PLACE_TOP_GAP = 1.0     # place 放到第 1 名时，比原第 1 名高出的权重
_PLACE_BELOW_LAST = 0.9  # place 放到所有边之后时，取最后一名权重的这个倍数
_SUGGESTION_LIMIT = 8     # 读节点和 place/cut 后展示的推荐条数
_TIE_EPSILON = 1e-9      # 两条边权重差不超过它就算等权（批量读取平摊出的份量会精确相等）


class QueryMixin:
    """Search, read, expression lookup, directed-relation queries, and attention routing."""

    # ── Tag filter ────────────────────────────────────────────────────────────

    @staticmethod
    def _build_tag_filter_subquery(tag_expr: str) -> tuple[str, list]:
        """Parse a tag filter expression and return (subquery_sql, parameters).

        Syntax mirrors Horon's composition operators (& and | are
        forbidden in concept/tag names, so they are unambiguous):
          "鳥類 & 会飛ぶ"  → AND
          "鳥類 | 会飛ぶ"  → OR
          "plan"           → AND

        Mixing & and | in one expression is rejected.
        """
        has_and = "&" in tag_expr
        has_or = "|" in tag_expr
        if has_and and has_or:
            raise ValueError(
                "Tag filter cannot mix & and |. "
                "Use one operator per --tag expression."
            )

        if has_or:
            parts = [p.strip() for p in tag_expr.split("|")]
            mode = "OR"
        elif has_and:
            parts = [p.strip() for p in tag_expr.split("&")]
            mode = "AND"
        else:
            parts = [tag_expr.strip()]
            mode = "AND"

        parts = list(dict.fromkeys([p for p in parts if p]))
        if not parts:
            raise ValueError("Tag filter expression is empty.")

        placeholders = ",".join("?" for _ in parts)
        if mode == "AND":
            subq = (
                f"SELECT concept_id FROM concept_tags "
                f"WHERE tag IN ({placeholders}) "
                f"GROUP BY concept_id "
                f"HAVING COUNT(DISTINCT tag) = ?"
            )
            params = list(parts) + [len(parts)]
        else:
            subq = (
                f"SELECT DISTINCT concept_id FROM concept_tags "
                f"WHERE tag IN ({placeholders})"
            )
            params = list(parts)

        return subq, params

    @staticmethod
    def _make_snippet(
        text: str, query: str, prefix_chars: int = 12, suffix_chars: int = 40
    ) -> str:
        """Extract a text snippet around the first occurrence of *query*, keeping query near the start for narrow UI."""
        pos = text.lower().find(query.lower())
        if pos == -1:
            return text[:60] + ("..." if len(text) > 60 else "")
        start = max(0, pos - prefix_chars)
        end = min(len(text), pos + len(query) + suffix_chars)
        snippet = text[start:end]
        if start > 0:
            snippet = "..." + snippet
        if end < len(text):
            snippet = snippet + "..."
        return snippet

    def search_concepts(
        self, query: str, tag_expr: str | None = None, limit: int | None = 50,
    ) -> list[ConceptSearchResult]:
        """按 alias、when_to_read 或 content 模糊搜索 concept，可選按 tag 過濾。
        query 按空格切成几个词，每个词都要在这个 concept 里出现（字段不限）才算命中。

        返回 ConceptSearchResult（concept 身份 + 命中字段明細）。
        query 為必需的非空字符串；可選 limit 限制返回数量（默认 50）。
        """
        if not query or not query.strip():
            raise ValueError(
                "search_keyword requires a non-empty query string. "
                "Use list_concepts [--tag ...] to browse concepts."
            )
        query = query.strip()

        tag_join = ""
        tag_params: list = []
        if tag_expr:
            subq, params = self._build_tag_filter_subquery(tag_expr)
            tag_join = f"JOIN ({subq}) ct_filter ON c.id = ct_filter.concept_id"
            tag_params = params

        # 空格隔开的几个词都要在这个节点里出现（名字、别名、书腰、正文哪里都行，不要求同一处）。
        # SQL 先取出含任一个词的字段，下面再按节点筛掉缺词的。
        terms = list(dict.fromkeys(query.split()))
        likes = ["%" + t.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_") + "%"
                 for t in terms]

        def any_term(col: str) -> str:
            return "(" + " OR ".join(f"{col} LIKE ? ESCAPE '\\'" for _ in terms) + ")"

        # ── Single-pass SQL UNION ALL search for match attribution ──
        sql = f"""
        WITH target_concepts AS (
            SELECT DISTINCT c.id, c.name, c.when_to_read, c.content FROM concepts c
            {tag_join}
        )
        SELECT tc.id AS concept_id, tc.name AS concept_name, 'name' AS field, NULL AS target_id, tc.name AS text
        FROM target_concepts tc
        WHERE {any_term("tc.name")}

        UNION ALL

        SELECT tc.id AS concept_id, tc.name AS concept_name, 'alias' AS field, NULL AS target_id, a.alias AS text
        FROM target_concepts tc
        JOIN aliases a ON tc.id = a.concept_id
        WHERE {any_term("a.alias")} AND a.alias != tc.name

        UNION ALL

        SELECT tc.id AS concept_id, tc.name AS concept_name, 'when_to_read' AS field, NULL AS target_id, tc.when_to_read AS text
        FROM target_concepts tc
        WHERE {any_term("tc.when_to_read")} AND tc.when_to_read IS NOT NULL

        UNION ALL

        SELECT tc.id AS concept_id, tc.name AS concept_name, 'content' AS field, NULL AS target_id, tc.content AS text
        FROM target_concepts tc
        WHERE {any_term("tc.content")} AND tc.content IS NOT NULL

        ORDER BY concept_id
        """

        rows = self.conn.execute(sql, tag_params + likes * 4).fetchall()

        terms_lower = [t.lower() for t in terms]
        found: dict[int, str] = {}
        for r in rows:
            found[r["concept_id"]] = found.get(r["concept_id"], "") + "\n" + r["text"].lower()
        rows = [r for r in rows if all(t in found[r["concept_id"]] for t in terms_lower)]

        # Rank each concept by its best-matching field, then cut to limit.
        # Lower is better: name/alias equal < starts with < contains
        # < when_to_read < content. Ties: more total occurrences of the terms
        # (case-insensitive, across all matched fields) first, then id.
        q_lower = query.lower()

        def field_rank(field: str, text: str) -> int:
            if field in ("name", "alias"):
                t = text.lower()
                return 0 if t == q_lower else 1 if t.startswith(q_lower) else 2
            return 3 if field == "when_to_read" else 4

        best: dict[int, int] = {}
        hits: dict[int, int] = {}
        for r in rows:
            rank = field_rank(r["field"], r["text"])
            cid = r["concept_id"]
            if rank < best.get(cid, 99):
                best[cid] = rank
            hits[cid] = hits.get(cid, 0) + sum(r["text"].lower().count(t) for t in terms_lower)
        order = sorted(best, key=lambda cid: (best[cid], -hits[cid], cid))
        if limit is not None and limit > 0:
            order = order[:limit]

        kept = set(order)
        results_by_cid: dict[int, ConceptSearchResult] = {}
        for r in rows:
            cid = r["concept_id"]
            cname = r["concept_name"]
            field = r["field"]
            target_id = r["target_id"]
            text = r["text"]

            if cid not in kept:
                continue
            if cid not in results_by_cid:
                results_by_cid[cid] = ConceptSearchResult(
                    concept_id=cid, concept_name=cname, matches=[]
                )

            # 片段围着这个字段里出现的第一个词截
            first = next((t for t in terms if t.lower() in text.lower()), query)
            snippet = text if field in ("name", "alias") else self._make_snippet(text, first)
            results_by_cid[cid].matches.append(
                SearchMatch(
                    field=field,
                    target_id=str(target_id) if target_id is not None else None,
                    snippet=snippet,
                )
            )

        return [results_by_cid[cid] for cid in order]

    def get_all_concepts(self) -> list[Concept]:
        """获取所有 concept。"""
        rows = self.conn.execute("SELECT * FROM concepts ORDER BY id").fetchall()
        concepts = []
        for row in rows:
            d = dict(row)
            content_str = d.get("content")
            d["byte_size"] = len(content_str.encode("utf-8")) if content_str else 0
            concepts.append(Concept(**d))
        return concepts

    def get_all_concepts_overview(
        self, tag_expr: str | None = None,
    ) -> list[dict]:
        """获取所有概念及变体表达式的概览（供 CLI 和前端展示用，无 N+1 问题）。
        tag_expr: 可选 tag 过滤表达式（"A & B" = AND, "A | B" = OR）。
        返回的 is_active 是本连接会话下的激活状态。"""
        if tag_expr:
            subq, child_params = self._build_tag_filter_subquery(tag_expr)
            join_clause = f"JOIN ({subq}) ct_filter ON c.id = ct_filter.concept_id"

            rows = self.conn.execute(
                f"SELECT DISTINCT c.* FROM concepts c {join_clause} ORDER BY c.id", child_params
            ).fetchall()
            concepts = []
            for row in rows:
                d = dict(row)
                content_str = d.get("content")
                d["byte_size"] = len(content_str.encode("utf-8")) if content_str else 0
                concepts.append(Concept(**d))

            if not concepts:
                return []

            where_clause = f"WHERE concept_id IN ({subq})"
            mem_where_clause = f"WHERE cm.parent_concept_id IN ({subq})"
        else:
            concepts = self.get_all_concepts()
            if not concepts:
                return []
            where_clause = ""
            mem_where_clause = ""
            child_params = []

        cids = [c.id for c in concepts]

        mem_rows = self.conn.execute(
            f"SELECT cm.parent_concept_id AS concept_id, cm.order_index, c.name "
            f"FROM compose_members cm "
            f"JOIN concepts c ON cm.member_concept_id = c.id "
            f"{mem_where_clause} ORDER BY cm.parent_concept_id, cm.order_index, cm.member_concept_id", child_params
        ).fetchall()
        mems_by_cid: dict[int, list[str]] = {}
        for r in mem_rows:
            mems_by_cid.setdefault(r["concept_id"], []).append(r["name"])

        tag_rows = self.conn.execute(
            f"SELECT concept_id, tag FROM concept_tags "
            f"{where_clause} ORDER BY concept_id, tag", child_params
        ).fetchall()
        tags_by_cid: dict[int, list[str]] = {}
        for r in tag_rows:
            tags_by_cid.setdefault(r["concept_id"], []).append(r["tag"])

        _OP = {"CHAIN": " → ", "AND": " & ", "OR": " | "}
        states = load_active_states(self.conn, self.session_id)

        result = []
        for c in concepts:
            rule = None
            if c.activation_type and c.id in mems_by_cid:
                rule = _OP.get(c.activation_type, " & ").join(mems_by_cid[c.id])

            c_dict = {
                "id": c.id,
                "name": c.name,
                "content": c.content,
                "when_to_read": c.when_to_read,
                "role": c.role,
                "is_active": states[c.id],
                "lifespan": c.lifespan,
                "activation_type": c.activation_type,
                "activation_rule": rule,
                "on_fire": c.on_fire,
                "byte_size": c.byte_size,
                "tags": tags_by_cid.get(c.id, []),
            }
            result.append(c_dict)

        return result

    # ── Activation Rule & composition helpers ─────────────────────────────────

    def _get_activation_rule(self, concept_id: int) -> str | None:
        """取概念的激活规则字符串。若无激活规则返回 None。"""
        row = self.conn.execute(
            "SELECT activation_type FROM concepts WHERE id = ?", (concept_id,)
        ).fetchone()
        if not row or not row["activation_type"]:
            return None

        vtype = row["activation_type"]
        rows = self.conn.execute(
            "SELECT c.name "
            "FROM compose_members cm "
            "JOIN concepts c ON cm.member_concept_id = c.id "
            "WHERE cm.parent_concept_id = ? "
            "ORDER BY cm.order_index",
            (concept_id,),
        ).fetchall()
        if not rows:
            return None

        names = [r["name"] for r in rows]
        op = {"CHAIN": " → ", "AND": " & ", "OR": " | "}
        return op.get(vtype, " & ").join(names)

    def _find_composition_concept(
        self, vtype: str, member_ids: list[int], role: str | None = None
    ) -> int | None:
        """找到持有某个组合的概念 ID。

        CHAIN 按有序列表比较；AND/OR 按排序后的集合比较（忽略顺序），
        且 activation_type 必须相同。可选按 role 过滤。
        """
        if not member_ids:
            return None

        total_members = len(member_ids)
        if vtype == "CHAIN":
            target_sig: tuple[int, ...] = tuple(member_ids)
        else:
            target_sig = tuple(sorted(member_ids))

        placeholders = ",".join("?" * total_members)
        role_clause = "AND c.role = ? " if role else ""
        params: list[Any] = [*member_ids, vtype]
        if role:
            params.append(role)
        params.append(total_members)

        candidates = self.conn.execute(
            f"SELECT cm.parent_concept_id AS concept_id "
            f"FROM compose_members cm "
            f"JOIN concepts c ON cm.parent_concept_id = c.id "
            f"WHERE cm.member_concept_id IN ({placeholders}) "
            f"AND c.activation_type = ? "
            f"{role_clause}"
            f"GROUP BY cm.parent_concept_id "
            f"HAVING COUNT(*) = ?",
            params,
        ).fetchall()

        for cand in candidates:
            rows = self.conn.execute(
                "SELECT member_concept_id FROM compose_members "
                "WHERE parent_concept_id = ? "
                "ORDER BY order_index",
                (cand["concept_id"],),
            ).fetchall()
            if len(rows) != total_members:
                continue
            cand_ids = [r["member_concept_id"] for r in rows]
            if vtype == "CHAIN":
                cand_sig = tuple(cand_ids)
            else:
                cand_sig = tuple(sorted(cand_ids))
            if cand_sig == target_sig:
                return cand["concept_id"]
        return None

    # ── Compose members ──────────────────────────────────────────────────────

    def _get_compose_members(self, concept_id: int, states: dict[int, int]) -> list[ComposeMemberDetail]:
        """列出组合节点的成员。states 是 load_active_states 的结果，用来填每个成员的激活状态。"""
        rows = self.conn.execute(
            "SELECT c.id AS concept_id, c.name, c.when_to_read, c.role, cm.order_index "
            "FROM compose_members cm "
            "JOIN concepts c ON cm.member_concept_id = c.id "
            "WHERE cm.parent_concept_id = ? "
            "ORDER BY cm.order_index, cm.member_concept_id",
            (concept_id,),
        ).fetchall()
        return [
            ComposeMemberDetail(
                concept_id=r["concept_id"],
                name=r["name"],
                order_index=r["order_index"],
                when_to_read=r["when_to_read"],
                is_active=states[r["concept_id"]],
                role=r["role"],
            )
            for r in rows
        ]

    def _get_sensor_hooks(self, concept_id: int) -> list[SensorHookDetail]:
        rows = self.conn.execute(
            "SELECT id, sensor_concept_id, event_type, tool, match_pattern, adapter, "
            "jev_question, jev_threshold, created_at "
            "FROM sensor_hooks WHERE sensor_concept_id = ? ORDER BY id",
            (concept_id,),
        ).fetchall()
        hooks = []
        for r in rows:
            d = dict(r)
            questions = parse_jev_questions(d.pop("jev_question"))
            hooks.append(SensorHookDetail(**d, jev_questions=questions))
        return hooks

    def _get_tool_guards(self, concept_id: int) -> list[ToolGuardDetail]:
        rows = self.conn.execute(
            "SELECT id, guard_concept_id, tool, args_pattern, adapter, created_at "
            "FROM tool_guards WHERE guard_concept_id = ? ORDER BY id",
            (concept_id,),
        ).fetchall()
        return [ToolGuardDetail(**dict(r)) for r in rows]

    def _get_inhibitions(
        self, concept_id: int, states: dict[int, int],
        direction: Literal["incoming", "outgoing"] = "incoming",
    ) -> list[InhibitionDetail]:
        """查询概念的抑制关系。

        - direction="incoming": 谁抑制了当前概念 (inhibitor -> current)
        - direction="outgoing": 当前概念抑制了谁 (current -> target)
        states 是 load_active_states 的结果，用来填抑制源和被抑制节点的激活状态。
        """
        if direction == "incoming":
            filter_col = "i.target_concept_id"
            order_col = "i.inhibitor_concept_id"
        elif direction == "outgoing":
            filter_col = "i.inhibitor_concept_id"
            order_col = "i.target_concept_id"
        else:
            raise ValueError(f"Invalid direction '{direction}'. Use 'incoming' or 'outgoing'.")

        rows = self.conn.execute(
            f"SELECT i.target_concept_id, i.inhibitor_concept_id, "
            f"c_inh.name AS inhibitor_name, c_tgt.name AS target_name, "
            f"c_inh.role AS inhibitor_role, c_tgt.role AS target_role, "
            f"c_inh.lifespan AS inhibitor_lifespan, "
            f"i.created_at "
            f"FROM inhibitions i "
            f"JOIN concepts c_inh ON i.inhibitor_concept_id = c_inh.id "
            f"JOIN concepts c_tgt ON i.target_concept_id = c_tgt.id "
            f"WHERE {filter_col} = ? ORDER BY {order_col}",
            (concept_id,),
        ).fetchall()
        return [
            InhibitionDetail(
                **dict(r),
                inhibitor_is_active=states[r["inhibitor_concept_id"]],
                target_is_active=states[r["target_concept_id"]],
            )
            for r in rows
        ]

    # ── read_concept ─────────────────────────────────────────────────────────

    def read_concept(self, concept) -> ReadResult:
        """读取概念的完整视图。激活状态与 CHAIN 进度按本连接的会话显示。"""
        cid = self._resolve_id(concept)
        row = self.conn.execute(
            "SELECT * FROM concepts WHERE id = ?", (cid,)
        ).fetchone()
        if not row:
            raise ValueError(f"Concept not found: {concept}")

        states = load_active_states(self.conn, self.session_id)
        activation_rule = self._get_activation_rule(cid)
        members = self._get_compose_members(cid, states)
        sensor_hooks = self._get_sensor_hooks(cid)
        tool_guards = self._get_tool_guards(cid)
        inhibitions = self._get_inhibitions(cid, states, direction="incoming")
        inhibiting = self._get_inhibitions(cid, states, direction="outgoing")

        active_chain_orders: list[int] = []
        if row["activation_type"] == "CHAIN":
            ac_rows = self.conn.execute(
                "SELECT current_order FROM active_chain_instances "
                "WHERE chain_concept_id = ? AND session_id = ? "
                "ORDER BY current_order",
                (cid, self.session_id),
            ).fetchall()
            active_chain_orders = [r["current_order"] for r in ac_rows]

        aliases = [
            ar["alias"] for ar in self.conn.execute(
                "SELECT alias FROM aliases WHERE concept_id = ? ORDER BY alias", (cid,)
            ).fetchall()
        ]

        tags = [
            tr["tag"] for tr in self.conn.execute(
                "SELECT tag FROM concept_tags WHERE concept_id = ? ORDER BY tag", (cid,)
            ).fetchall()
        ]

        tag_source_info = None
        ts_row = self.conn.execute(
            "SELECT t.name, COUNT(ct.concept_id) AS cnt "
            "FROM tags t "
            "LEFT JOIN concept_tags ct ON t.name = ct.tag AND ct.concept_id != ? "
            "WHERE t.source_concept_id = ? "
            "GROUP BY t.name",
            (cid, cid),
        ).fetchone()
        if ts_row:
            tag_source_info = (
                f"This concept's name is registered as tag "
                f"'{ts_row['name']}'. "
                f"Currently used by {ts_row['cnt']} other concept(s)."
            )

        suggested_next = self._get_suggested_transitions(cid)
        content_val = row["content"]
        byte_size = len(content_val.encode("utf-8")) if content_val else 0

        return ReadResult(
            id=cid,
            name=row["name"],
            content=content_val,
            when_to_read=row["when_to_read"],
            role=row["role"],
            is_active=states[cid],
            lifespan=row["lifespan"],
            activation_type=row["activation_type"],
            activation_rule=activation_rule,
            on_fire=row["on_fire"],
            byte_size=byte_size,
            aliases=aliases,
            tags=tags,
            tag_source_info=tag_source_info,
            members=members,
            sensor_hooks=sensor_hooks,
            tool_guards=tool_guards,
            inhibitions=inhibitions,
            inhibiting=inhibiting,
            active_chain_orders=active_chain_orders,
            suggested_next=suggested_next,
        )

    # ── Intent-based vector search ──────────────────────────────────────────

    def search_by_intent(
        self, intent_text: str, limit: int = 10,
    ) -> list[dict]:
        """Search concept when_to_read by semantic similarity to an intent string.

        Computes the intent's embedding, then ranks all concepts that have
        stored when_to_read embeddings by cosine similarity. Returns top-N results.
        """
        query_vec = embed_texts([intent_text], timeout=30)[0]

        rows = self.conn.execute(
            "SELECT c.id, c.name, c.when_to_read, ce.embedding "
            "FROM concept_embeddings ce "
            "JOIN concepts c ON ce.concept_id = c.id "
            "WHERE c.when_to_read IS NOT NULL AND c.when_to_read != '' AND ce.embedding_model = ?",
            (embedding_model(),),
        ).fetchall()

        if not rows:
            return []

        # embed_texts 已保证查询向量的长度对；库里长度不同的向量不可比，跳过
        dimensions = len(query_vec)
        expected_bytes = dimensions * 4
        valid_rows = []
        valid_blobs = []
        for r in rows:
            blob = r["embedding"]
            if isinstance(blob, (bytes, bytearray, memoryview)) and len(blob) == expected_bytes:
                valid_rows.append(r)
                valid_blobs.append(blob)

        if not valid_rows:
            return []

        matrix = np.frombuffer(b"".join(valid_blobs), dtype=np.float32).reshape(
            len(valid_rows), dimensions
        )
        q_vec = np.asarray(query_vec, dtype=np.float32)
        sims = matrix @ q_vec

        n_results = min(limit, len(valid_rows))
        if n_results <= 0:
            return []

        if len(sims) <= limit:
            top_indices = np.argsort(-sims)
        else:
            top_k_unsorted = np.argpartition(-sims, n_results)[:n_results]
            top_indices = top_k_unsorted[np.argsort(-sims[top_k_unsorted])]

        return [
            {
                "concept_id": valid_rows[i]["id"],
                "concept_name": valid_rows[i]["name"],
                "when_to_read_text": valid_rows[i]["when_to_read"],
                "similarity": round(float(sims[i]), 4),
            }
            for i in top_indices
        ]

    # ── Attention routing ────────────────────────────────────────────────────

    def _get_suggested_transitions(
        self, concept_id: int, limit: int = _SUGGESTION_LIMIT,
    ) -> list[TransitionSuggestion]:
        """按转移权重取推荐跳转；当前节点是 plain 时，顺带给其中的 plain 推荐算书腰相似度和是否同 Tag。

        输入：当前节点 ID、推荐条数上限。
        输出：TransitionSuggestion 列表（按权重降序）。when_to_read_similarity / shares_tag 只在
        当前节点与该推荐都是 plain、且两边都有书腰向量时填写，其余为 None。只用库里已存的向量，不调 API。
        """
        rows = self.conn.execute(
            "SELECT ct.to_concept_id, c.name, c.when_to_read, c.role, ct.weight "
            "FROM concept_transitions ct "
            "JOIN concepts c ON ct.to_concept_id = c.id "
            "WHERE ct.from_concept_id = ? "
            "ORDER BY ct.weight DESC, ct.to_concept_id ASC LIMIT ?",
            (concept_id, limit),
        ).fetchall()

        sims: dict[int, float] = {}
        shared: dict[int, bool] = {}
        plain_ids = [r["to_concept_id"] for r in rows if r["role"] == "plain"]
        own = self.conn.execute(
            "SELECT c.role, ce.embedding FROM concepts c "
            "LEFT JOIN concept_embeddings ce ON ce.concept_id = c.id AND ce.embedding_model = ? WHERE c.id = ?",
            (model := embedding_model(), concept_id),
        ).fetchone()
        # 维度用模型原生长度（None）时没有设定值可比，以当前节点自己的向量长度为准。
        # HORON_EMBEDDING_DIMENSIONS 写错时这里不报错：读节点不该因为嵌入设置坏掉，只是不算相似度（嵌入时会报出来）。
        try:
            dimensions = embedding_dimensions()
        except RuntimeError:
            dimensions, plain_ids = None, []
        own_blob = own["embedding"] if own else None
        expected_bytes = dimensions * 4 if dimensions is not None else len(own_blob or b"")
        if (plain_ids and own and own["role"] == "plain"
                and own_blob and len(own_blob) == expected_bytes):
            own_vec = np.frombuffer(own["embedding"], dtype=np.float32)
            own_vec = own_vec / np.linalg.norm(own_vec)
            ph = ",".join("?" * len(plain_ids))
            for e in self.conn.execute(
                f"SELECT concept_id, embedding FROM concept_embeddings "
                f"WHERE embedding_model = ? AND concept_id IN ({ph})",
                [model, *plain_ids],
            ).fetchall():
                if e["embedding"] and len(e["embedding"]) == expected_bytes:
                    v = np.frombuffer(e["embedding"], dtype=np.float32)
                    sims[e["concept_id"]] = round(float(own_vec @ v / np.linalg.norm(v)), 4)
            own_tags = {t["tag"] for t in self.conn.execute(
                "SELECT tag FROM concept_tags WHERE concept_id = ?", (concept_id,)
            ).fetchall()}
            for t in self.conn.execute(
                f"SELECT concept_id, tag FROM concept_tags WHERE concept_id IN ({ph})", plain_ids
            ).fetchall():
                if t["tag"] in own_tags:
                    shared[t["concept_id"]] = True

        return [
            TransitionSuggestion(
                concept_id=r["to_concept_id"],
                concept_name=r["name"],
                when_to_read=r["when_to_read"],
                weight=round(r["weight"], 4),
                when_to_read_similarity=sims.get(r["to_concept_id"]),
                shares_tag=shared.get(r["to_concept_id"], False) if r["to_concept_id"] in sims else None,
            )
            for r in rows
        ]

    def get_read_counts(self) -> dict[int, int]:
        """How many times each concept has been read with read_concept, across all sessions.

        Input: none; reads cli_audit_log (login's boot expansion is not logged there).
        Output: {concept_id: read count}; concepts never read are absent.
        """
        rows = self.conn.execute(
            "SELECT concept_id, COUNT(*) FROM cli_audit_log "
            "WHERE command = 'read_concept' AND concept_id IS NOT NULL GROUP BY concept_id"
        ).fetchall()
        return {cid: n for cid, n in rows}

    @transactional
    def record_transition(self, to_ids: list[int]) -> None:
        """Record an implicit attention transition A → B from sequential reads.

        一个节点的出边权重是"从这里出发、下一步读什么"的分布。每次读取，给每个来源
        记一次温和的共现观察：to_ids 是这次读到的节点（单读传一个，read_concept 批量读取传整批，
        批内顺序不建边）；去向是一批时，这一次观察的份量在批内 N 个节点间平摊。
        一批在往回追溯时算一次读取（审计日志里 sub_action 相同的相邻行），批内每个
        节点各自是一个完整的来源——它们各自都观察到了"下一步是这次读取"。

        自动共读只留轻痕迹（_AUTO_TRANSITION_STEP = 0.8），避免单次误读或跨话题切换
        因高惊奇度直接冲上推荐榜首；真正的强连接靠多次共读自然累积，或由 place 命令直接指定名次。

        Traces back up to 3 recent distinct reads (a batch counts as one read), among the last
        _TRANSITION_LOOKBACK_READS reads.
        The most recent read has relevance 1.0, the second 0.5, and the third 0.25.

        Algorithm for each traced 'from_id':
        1. Decay all outgoing weights from A by γ^relevance (0.95 / ≈0.975 / ≈0.987):
           the decay is scaled the same way as the gain, so a distant source that only
           gains 0.2 is not discounted as hard as the most recent one
        2. Prune dead edges (weight < 0.05)
        3. new_weight = w₀ + _AUTO_TRANSITION_STEP * relevance / N   — N = len(to_ids)
           A new edge whose weight would be below the pruning line is not written: step 2
           deletes it the next time this source is updated, before anything is added to it,
           so it could never grow. With a large batch this is most of the pairs.
        """
        if not to_ids:
            return

        def contiguous_reads(rows):
            last_time = datetime.now(timezone.utc)
            for row in rows:
                row_time = datetime.fromisoformat(row["timestamp"])
                if last_time - row_time > timedelta(minutes=30):
                    break
                last_time = row_time
                yield row

        recent_reads = self.conn.execute(
            "SELECT id, concept_id, timestamp, sub_action FROM cli_audit_log "
            "WHERE command = 'read_concept' AND success = 1 AND session_id = ? "
            "ORDER BY timestamp DESC, id DESC",
            (self.session_id,),
        )

        # 每批可有任意多行，按有新节点的读取次数截断，保留第三批的全部成员。
        # 只翻最近 _TRANSITION_LOOKBACK_READS 次读取：没有新节点的读取会被跳过，不设上限的话，
        # 反复读同几个节点时会一路翻回很久以前的读取，把它当成这次的来源。
        sources: list[tuple[int, float]] = []
        used = set(to_ids)
        n_reads = 0
        with closing(recent_reads):
            reads = groupby(contiguous_reads(recent_reads), key=lambda r: r["sub_action"] or r["id"])
            for _, batch in islice(reads, _TRANSITION_LOOKBACK_READS):
                fresh = {r["concept_id"] for r in batch} - used
                if not fresh:
                    continue
                used.update(fresh)
                sources.extend((m, 0.5 ** n_reads) for m in fresh)
                n_reads += 1
                if n_reads == 3:
                    break

        now_str = _now()
        delta_base = _AUTO_TRANSITION_STEP / len(to_ids)

        for from_id, relevance in sources:
            exists = self.conn.execute(
                "SELECT 1 FROM concepts WHERE id = ?", (from_id,)
            ).fetchone()
            if not exists:
                continue

            self.conn.execute(
                "UPDATE concept_transitions SET weight = weight * ? "
                "WHERE from_concept_id = ?",
                (_DECAY_GAMMA ** relevance, from_id),
            )

            self.conn.execute(
                "DELETE FROM concept_transitions "
                "WHERE from_concept_id = ? AND weight < ?",
                (from_id, _PRUNING_THRESHOLD),
            )

            gain = delta_base * relevance
            weights = dict(self.conn.execute(
                "SELECT to_concept_id, weight FROM concept_transitions WHERE from_concept_id = ?",
                (from_id,),
            ).fetchall())
            updates = []
            for to_id in to_ids:
                w0 = weights.get(to_id)
                if w0 is None and gain < _PRUNING_THRESHOLD:
                    continue
                weights[to_id] = (w0 or 0.0) + gain
                updates.append((from_id, to_id, weights[to_id], now_str))

            self.conn.executemany(
                "INSERT INTO concept_transitions "
                "(from_concept_id, to_concept_id, weight, last_accessed_at) "
                "VALUES (?, ?, ?, ?) "
                "ON CONFLICT (from_concept_id, to_concept_id) "
                "DO UPDATE SET weight = excluded.weight, last_accessed_at = excluded.last_accessed_at",
                updates,
            )

    def _get_transition_rank(self, src_id: int, dst_id: int) -> int | None:
        """返回 dst_id 在 src_id 所有出边中的 1-based 排名（与推荐列表同一排序）；没有这条边返回 None。"""
        rows = self.conn.execute(
            "SELECT to_concept_id FROM concept_transitions "
            "WHERE from_concept_id = ? ORDER BY weight DESC, to_concept_id ASC",
            (src_id,),
        ).fetchall()
        for idx, r in enumerate(rows, 1):
            if r["to_concept_id"] == dst_id:
                return idx
        return None

    def _format_suggestion_list(self, src_id: int) -> list[str]:
        """把 src 当前的推荐前 _SUGGESTION_LIMIT 条格式化成多行文本，给 place / cut 的回显用。"""
        name = self._resolve_concept_name(src_id)
        rows = self.conn.execute(
            "SELECT ct.to_concept_id, c.name, ct.weight FROM concept_transitions ct "
            "JOIN concepts c ON ct.to_concept_id = c.id "
            "WHERE ct.from_concept_id = ? "
            "ORDER BY ct.weight DESC, ct.to_concept_id ASC LIMIT ?",
            (src_id, _SUGGESTION_LIMIT),
        ).fetchall()
        lines = [f"Suggestions from [{src_id}] {name} now:"]
        if not rows:
            lines.append("  (none)")
        for idx, r in enumerate(rows, 1):
            lines.append(f"  #{idx} [{r['to_concept_id']}] {r['name']}")
        return lines

    @transactional
    def place_transition(self, from_concept, to_concept, rank: int) -> MutationResult:
        """把 from → to 这条推荐边放到 from 的推荐列表第 rank 位（1 = 最前）。

        输入：起点、目标（名称/别名/ID）、目标名次（正整数，可以大于 _SUGGESTION_LIMIT，表示放到展示范围之外）。
        行为：取 from 除这条边以外的所有出边按权重降序排好，给这条边算一个刚好落在第 rank 位的权重：
          - rank = 1：比当前第 1 名高 _PLACE_TOP_GAP；
          - 落在两条边之间：取两者权重的中点；两者等权时，把插入点以上与之等权的边抬高一点腾出空当
            （不越过更靠前的边，其余顺序不变）；
          - rank 超过其余边的条数：取最后一名权重的 _PLACE_BELOW_LAST 倍（没有其余边时给 _PLACE_TOP_GAP）。
          边不存在就新建。之后的自动共读与衰减照常作用在这条边上，名次会随之变化。
        输出：MutationResult，message 含这条边的实际名次，以及 from 当前展示的推荐列表。
        """
        if rank < 1:
            raise ValueError(f"Rank must be a positive integer, got {rank}.")
        from_id = self._resolve_id(from_concept)
        to_id = self._resolve_id(to_concept)
        from_name = self._resolve_concept_name(from_id)
        if to_id == from_id:
            raise ValueError(
                f"Cannot place a transition from a concept to itself: '{from_name}' (id={from_id})."
            )

        others = [
            (r["to_concept_id"], r["weight"]) for r in self.conn.execute(
                "SELECT to_concept_id, weight FROM concept_transitions "
                "WHERE from_concept_id = ? AND to_concept_id != ? "
                "ORDER BY weight DESC, to_concept_id ASC",
                (from_id, to_id),
            ).fetchall()
        ]
        now_str = _now()
        raised: list[int] = []
        if not others:
            new_weight = _PLACE_TOP_GAP
        elif rank == 1:
            new_weight = others[0][1] + _PLACE_TOP_GAP
        elif rank <= len(others):
            above_w, below_w = others[rank - 2][1], others[rank - 1][1]
            if above_w - below_w > _TIE_EPSILON:
                new_weight = (above_w + below_w) / 2
            else:
                # 插入点两侧等权（批量读取平摊的份量就会产生这种状态），中点没有空当。
                # 把插入点以上、与它等权的那几条边一起抬高 delta，再把这条边放在抬高前后之间。
                # delta 取到上一档不同权重距离的一半，所以不会越过更靠前的边，其余边的相对顺序不变。
                tie_w = above_w
                higher = [w for _, w in others[:rank - 1] if w - tie_w > _TIE_EPSILON]
                delta = (min(higher) - tie_w) / 2 if higher else _PLACE_TOP_GAP
                raised = [oid for oid, w in others[:rank - 1] if abs(w - tie_w) <= _TIE_EPSILON]
                for oid in raised:
                    self.conn.execute(
                        "UPDATE concept_transitions SET weight = weight + ? "
                        "WHERE from_concept_id = ? AND to_concept_id = ?",
                        (delta, from_id, oid),
                    )
                new_weight = tie_w + delta / 2
        else:
            new_weight = others[-1][1] * _PLACE_BELOW_LAST

        self.conn.execute(
            "INSERT INTO concept_transitions "
            "(from_concept_id, to_concept_id, weight, last_accessed_at) "
            "VALUES (?, ?, ?, ?) "
            "ON CONFLICT (from_concept_id, to_concept_id) "
            "DO UPDATE SET weight = ?, last_accessed_at = ?",
            (from_id, to_id, new_weight, now_str, new_weight, now_str),
        )

        to_name = self._resolve_concept_name(to_id)
        actual = self._get_transition_rank(from_id, to_id)
        lines = [
            f"Success. Placed [{from_id}] {from_name} -> [{to_id}] {to_name}: "
            f"requested #{rank}, now #{actual}."
        ]
        expected = min(rank, len(others) + 1)
        if actual != expected:
            raise RuntimeError(
                f"place landed [{to_id}] at #{actual} instead of #{expected} in [{from_id}]'s list; "
                "nothing was changed."
            )
        if raised:
            lines.append(
                f"  ({len(raised)} edge(s) above had the same weight; raised them slightly to make room, "
                "their order is unchanged.)"
            )
        if new_weight < _PRUNING_THRESHOLD:
            lines.append(
                f"  (Weight is below the pruning threshold {_PRUNING_THRESHOLD}; "
                "the edge will be removed the next time this source decays.)"
            )
        lines.extend(self._format_suggestion_list(from_id))
        return MutationResult(message="\n".join(lines), concept_id=from_id, concept_name=from_name)

    @transactional
    def cut_transition(self, from_concept, to_concepts: list, both: bool = False) -> MutationResult:
        """删除 from → 每个 to 的推荐边（both=True 时反方向的边也删）。

        输入：起点、一个或多个目标（名称/别名/ID）。
        行为：边存在就删除；不存在的列出来，不报错。以后真被一起读，这条边会从 0 重新长。
        输出：MutationResult，message 含每条边的处理结果，以及受影响起点当前展示的推荐列表。
        """
        from_id = self._resolve_id(from_concept)
        from_name = self._resolve_concept_name(from_id)
        if not to_concepts:
            raise ValueError("At least one target concept is required.")
        to_ids: list[int] = []
        for t in to_concepts:
            tid = self._resolve_id(t)
            if tid == from_id:
                raise ValueError(
                    f"Cannot cut a transition from a concept to itself: '{from_name}' (id={from_id})."
                )
            if tid not in to_ids:
                to_ids.append(tid)
        pairs = [(from_id, tid) for tid in to_ids]
        if both:
            pairs += [(tid, from_id) for tid in to_ids]

        lines = ["Success. Cut transition(s):"]
        sources: list[int] = []
        for src_id, dst_id in pairs:
            row = self.conn.execute(
                "SELECT weight FROM concept_transitions "
                "WHERE from_concept_id = ? AND to_concept_id = ?",
                (src_id, dst_id),
            ).fetchone()
            label = (f"  [{src_id}] {self._resolve_concept_name(src_id)} -> "
                     f"[{dst_id}] {self._resolve_concept_name(dst_id)}")
            if not row:
                lines.append(f"{label}: no existing edge")
                continue
            self.conn.execute(
                "DELETE FROM concept_transitions "
                "WHERE from_concept_id = ? AND to_concept_id = ?",
                (src_id, dst_id),
            )
            lines.append(f"{label}: cut")
            if src_id not in sources:
                sources.append(src_id)

        for src_id in sources:
            lines.extend(self._format_suggestion_list(src_id))
        return MutationResult(message="\n".join(lines), concept_id=from_id, concept_name=from_name)

    # ── Recent mutations ────────────────────────────────────────────────────

    # 会改变图谱内容的 CLI 命令（读、检索、审计、编译不算）
    _MUTATING_COMMANDS = (
        "create_concept", "update", "set", "add", "delete",
        "create_tag", "delete_tag",
    )

    # 同一节点相邻两次写操作间隔超过它，就算不同的修改批次。
    # 离线 CLI 全部记在 OFFLINE_DEV_SESSION_ID 下，只按 session 分组会把几天的改动并成一批。
    _RECENT_BATCH_GAP = timedelta(minutes=30)

    def recent_mutations(self, limit: int = 10) -> list[dict[str, Any]]:
        """最近被修改过的节点，按最后一次修改时间倒序。

        输入: limit — 最多返回多少个不同节点。
        行为: 读 cli_audit_log 中成功的写命令（见 _MUTATING_COMMANDS），按
              concept_id 去重。从每个节点最后一条写操作往回数，同一 session 且相邻
              两条间隔不超过 _RECENT_BATCH_GAP 的算同一批，只汇总这一批——即"上次
              动它时做了什么"，不带整段历史（离线模式 session 恒为 devonly，必须靠
              时间间隔划界）。
              不用 concepts.updated_at，因为求值器每回合重置 turn/session 传感器、
              电位变化时都会刷新它，而加 Tag/别名又不会刷新。
        输出: dict 列表，每项含 concept_id, name（节点已删除时为日志里最后的名字）,
              deleted (bool), last_at, actions（该批次内 [("命令:子动作", 次数)]，
              最近优先）, when_to_read。
        """
        ph = ",".join("?" for _ in self._MUTATING_COMMANDS)
        rows = self.conn.execute(
            f"SELECT a.concept_id, a.session_id, a.timestamp AS last_at, "
            f"       a.concept_name AS logged_name, "
            f"       c.name AS cur_name, c.when_to_read AS when_to_read "
            f"FROM cli_audit_log a "
            f"JOIN (SELECT concept_id, MAX(id) AS max_id FROM cli_audit_log "
            f"      WHERE success = 1 AND concept_id IS NOT NULL AND command IN ({ph}) "
            f"      GROUP BY concept_id) last ON last.max_id = a.id "
            f"LEFT JOIN concepts c ON c.id = a.concept_id "
            f"ORDER BY a.id DESC LIMIT ?",
            (*self._MUTATING_COMMANDS, limit),
        ).fetchall()

        results = []
        for r in rows:
            acts = self.conn.execute(
                f"SELECT command, sub_action, timestamp FROM cli_audit_log "
                f"WHERE concept_id = ? AND session_id = ? AND success = 1 "
                f"  AND command IN ({ph}) ORDER BY id DESC",
                (r["concept_id"], r["session_id"], *self._MUTATING_COMMANDS),
            ).fetchall()
            counts: dict[str, int] = {}
            prev_ts = None
            for a in acts:
                ts = datetime.fromisoformat(a["timestamp"])
                if prev_ts is not None and prev_ts - ts > self._RECENT_BATCH_GAP:
                    break
                prev_ts = ts
                label = a["command"] + (f":{a['sub_action']}" if a["sub_action"] else "")
                counts[label] = counts.get(label, 0) + 1
            actions = list(counts.items())
            deleted = r["cur_name"] is None
            results.append({
                "concept_id": r["concept_id"],
                "name": r["logged_name"] if deleted else r["cur_name"],
                "deleted": deleted,
                "last_at": r["last_at"],
                "actions": actions,
                "when_to_read": r["when_to_read"],
            })
        return results

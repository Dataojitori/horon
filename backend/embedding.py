"""书腰的语义向量：调嵌入模型取向量、向量和 SQLite blob 互转、写进 concept_embeddings。
用哪个嵌入模型、怎么发请求、记账，都在 backend/llm.py。"""
from __future__ import annotations

import math
import struct

from .llm import HTTPStatusError, embedding_dimensions, embedding_model, fetch_embeddings


def embedding_to_blob(emb: list[float] | None) -> bytes | None:
    """Serialize a float vector to a little-endian binary blob for SQLite storage."""
    if not emb:
        return None
    return struct.pack(f'<{len(emb)}f', *emb)


def blob_to_embedding(blob: bytes | None) -> list[float] | None:
    """Deserialize a little-endian binary blob from SQLite into a list of floats."""
    if not blob:
        return None
    count = len(blob) // 4
    return list(struct.unpack(f'<{count}f', blob))


def _fetch_in_halves(texts: list[str], timeout: int) -> list[list[float]]:
    """fetch_embeddings, splitting the texts in half and retrying each half when the service rejects them.

    Some OpenAI-compatible services and gateways cap how many inputs one request may carry (e.g. 20)
    and answer a larger request with an HTTP error, or return fewer vectors than texts sent. Either way
    the texts are split in half and each half is sent again, down to one text per request. A single text
    that still fails raises that error: the cause is not the request size. No response at all
    (network error, timeout) raises at once without splitting.
    """
    try:
        vectors = fetch_embeddings(texts, timeout)
    except HTTPStatusError:
        if len(texts) <= 1:
            raise
    else:
        if len(vectors) == len(texts):
            return vectors
        if len(texts) <= 1:
            raise ValueError(f"Got {len(vectors)} embeddings for {len(texts)} texts")
    mid = len(texts) // 2
    return _fetch_in_halves(texts[:mid], timeout) + _fetch_in_halves(texts[mid:], timeout)


def embed_texts(texts: list[str], timeout: int = 120) -> list[list[float]]:
    """Embed several texts with the current embedding model (backend/llm.py), in one request when the
    service accepts that many; otherwise in smaller requests (_fetch_in_halves).

    Input: non-empty texts; timeout in seconds for each request.
    Output: one unit-length vector per text, in input order. Each is embedding_dimensions() long;
    when that is None (the model's native length), all vectors just have the same length.
    Raises if the API key is missing, a request fails, or the response is malformed.
    """
    vectors = _fetch_in_halves(texts, timeout)

    dimensions = embedding_dimensions()
    if dimensions is None and vectors and isinstance(vectors[0], list):
        dimensions = len(vectors[0])
    normalised = []
    for vector in vectors:
        if not isinstance(vector, list) or not vector or len(vector) != dimensions:
            got = len(vector) if isinstance(vector, list) else type(vector).__name__
            raise ValueError(f"Unexpected embedding shape (expected {dimensions} floats, got {got}); "
                             "check HORON_EMBEDDING_DIMENSIONS against what the model supports")
        norm = math.sqrt(sum(x * x for x in vector))
        normalised.append([float(x) / norm for x in vector])
    return normalised


def sync_embeddings(db_instance, items: list[tuple[int, str]], timeout: int = 30) -> int:
    """Fetch the embeddings of several when_to_read texts (embed_texts) and store them.

    Input: the HoronDB and (concept id, the when_to_read text it had when queued) pairs.
    Called AFTER the main transaction has committed, so it doesn't hold up the database
    lock; failures (no key, network, API error) are raised to the caller, which logs them
    without undoing the mutation.
    Output: how many embeddings were written. A concept whose when_to_read no longer equals
    its queued text (it was changed again meanwhile) is skipped.
    """
    from ._db_common import _now
    if not items:
        return 0
    model = embedding_model()
    vectors = embed_texts([text for _, text in items], timeout=timeout)
    written = 0
    # We are outside the main transaction lock now, so a quick new transaction is safe.
    with db_instance.conn:
        for (concept_id, text), vector in zip(items, vectors):
            cursor = db_instance.conn.execute(
                """
                INSERT INTO concept_embeddings (concept_id, embedding, embedding_model, updated_at)
                SELECT id, ?, ?, ?
                FROM concepts
                WHERE id = ? AND when_to_read = ?
                ON CONFLICT(concept_id) DO UPDATE SET
                    embedding=excluded.embedding,
                    embedding_model=excluded.embedding_model,
                    updated_at=excluded.updated_at
                """,
                (embedding_to_blob(vector), model, _now(), concept_id, text)
            )
            written += cursor.rowcount
    return written


def sync_single_embedding(db_instance, concept_id: int, text: str) -> bool:
    """sync_embeddings for one node. Output: True if written, False if its when_to_read changed meanwhile."""
    return sync_embeddings(db_instance, [(concept_id, text)]) > 0

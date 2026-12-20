"""Horon 调用外部模型的唯一入口：用哪些模型、怎么调、每次花了多少钱。

模型：
    嵌入   书腰的语义向量（search_semantic、补向量）
    起名   suggest_name
    Jev    传感器复核、audit 里的逐行跑题判断
嵌入、起名走 OpenAI 兼容接口，Jev 走 decisions 接口，各用 .env 的 HORON_{EMBEDDING,NAMER,JEV}_{BASE_URL,API_KEY,MODEL}；
地址和模型默认在 OpenRouter。key 没设就不发，缺 key 由服务报错。

调用：
    fetch_embeddings(texts, timeout)          嵌入，按输入顺序返回向量（归一化在 backend/embedding.py）
    complete_text(prompt, kind=...)           让起名模型回一段文字
    ask_jev(state, questions, timeout)        Jev，返回每道题各选项的概率
地址是 OpenRouter 时请求带上 ZERO_RETENTION：只路由到零数据留存、不拿请求训练的端点；没有这样的端点时 OpenRouter
回 404，宁可失败也不发给会留存的提供方。换模型前先查它有没有零留存端点（https://openrouter.ai/api/v1/endpoints/zdr）。
每次调用自己记账，调用方不用管。

记账：用 CostMeter 把一段代码包起来，就能拿到这段代码里所有模型调用的合计：

    with CostMeter() as meter:
        ...跑命令...
    meter.summary()   # {"cost_usd": ..., "input_tokens": ..., "output_tokens": ..., "calls": [...], ...}

美元数优先用提供方在响应里给的 usage.cost（OpenRouter 的嵌入、Jev、聊天都给，OpenCode Go 包月给 0）。
响应里没有 cost 的，按 PRICES_PER_TOKEN 里同一模型 ID 的单价折算；表里也没有这个模型，
cost_usd 记 None，合计里按 0 算，并在 summary 的 unpriced_calls 里数出来——换了模型忘了补单价，
会在这里露出来，不会悄悄套用别的模型的价格。

用 ContextVar 保存当前的 meter，所以每个线程、每个请求各记各的；没有 meter 时 record_usage 什么都不做。
"""
from __future__ import annotations

import json
import os
import urllib.error
import urllib.parse
import urllib.request
import uuid
from contextvars import ContextVar
from typing import Any, NamedTuple

# ── 模型与接口 ───────────────────────────────────────────────────────────────

DEFAULT_BASE_URL = "https://openrouter.ai/api/v1"
DEFAULT_EMBEDDING_MODEL = "qwen/qwen3-embedding-8b"
DEFAULT_EMBEDDING_DIMENSIONS = 1024
DEFAULT_NAMER_MODEL = "openai/gpt-6-luna"
# 嵌入走 OpenRouter 时优先用 DeepInfra：同一模型下它的延迟稳定（单条约 1 秒），Nebius 从 1 秒到几十秒不等，
# 而 OpenRouter 按延迟排序时仍可能选中 Nebius。DeepInfra 不可用时退到其他零留存端点。
EMBEDDING_PROVIDER_ORDER = ["DeepInfra"]
DEFAULT_JEV_BASE_URL = "https://openrouter.ai/api/alpha"
DEFAULT_JEV_MODEL = "perplexity/pplx-decider-v1.2"

# OpenCode Go 等服务不接受 Python-urllib 这类库名做 User-Agent。
USER_AGENT = "horon"

# 每个 OpenRouter 请求都带上：只走零数据留存（zdr）的端点，并拒绝会拿请求训练的提供方。
ZERO_RETENTION = {"zdr": True, "data_collection": "deny"}

# 响应里不带 cost 时用的单价（美元/token），键是完整模型 ID。
# 数字取自 https://openrouter.ai/api/v1/models 里该模型的 pricing.prompt / pricing.completion；
# 没算缓存折扣和超长输入加价，所以是近似。
PRICES_PER_TOKEN: dict[str, dict[str, float]] = {
    "openai/gpt-6-luna": {"input": 0.0000001, "output": 0.0000005},
}


class Endpoint(NamedTuple):
    """一个模型服务的地址、key（可为空）和模型 ID。"""
    base_url: str
    api_key: str
    model: str

    @property
    def is_openrouter(self) -> bool:
        return urllib.parse.urlparse(self.base_url).hostname == "openrouter.ai"

    @property
    def is_opencode(self) -> bool:
        return urllib.parse.urlparse(self.base_url).hostname == "opencode.ai"


def _endpoint(prefix: str, default_model: str, default_base_url: str = DEFAULT_BASE_URL) -> Endpoint:
    """读 HORON_{prefix}_BASE_URL / _API_KEY / _MODEL，地址和模型没设用默认值。"""
    def env(name: str) -> str:
        return os.environ.get(f"HORON_{prefix}_{name}", "").strip()

    return Endpoint((env("BASE_URL") or default_base_url).rstrip("/"), env("API_KEY"), env("MODEL") or default_model)


def embedding_endpoint() -> Endpoint:
    return _endpoint("EMBEDDING", DEFAULT_EMBEDDING_MODEL)


def namer_endpoint() -> Endpoint:
    return _endpoint("NAMER", DEFAULT_NAMER_MODEL)


def jev_endpoint() -> Endpoint:
    return _endpoint("JEV", DEFAULT_JEV_MODEL, DEFAULT_JEV_BASE_URL)


def embedding_model() -> str:
    """当前嵌入模型 ID，存进 concept_embeddings.embedding_model；和它不同的旧向量算过期。"""
    return embedding_endpoint().model


def embedding_dimensions() -> int | None:
    """嵌入维度。None 表示用模型原生的长度。

    设了 HORON_EMBEDDING_DIMENSIONS 就用它。没设时：用默认模型（DEFAULT_EMBEDDING_MODEL）则是
    DEFAULT_EMBEDDING_DIMENSIONS，两者是一套默认配置；换了别的模型则返回 None。
    不是 None 时随请求发出 dimensions，返回的向量必须是这个长度，长度不符的旧向量算过期。
    None 时请求不带 dimensions：有的服务对不支持截断的模型会拒绝这个字段（如 vLLM 上的 bge-m3 回 400）。
    """
    raw = os.environ.get("HORON_EMBEDDING_DIMENSIONS", "").strip()
    if not raw:
        return DEFAULT_EMBEDDING_DIMENSIONS if embedding_model() == DEFAULT_EMBEDDING_MODEL else None
    if not raw.isdigit() or int(raw) <= 0:
        raise RuntimeError(f"HORON_EMBEDDING_DIMENSIONS={raw!r} 要写成正整数")
    return int(raw)


def namer_model() -> str:
    """起名模型 ID。"""
    return namer_endpoint().model

# ── 记账 ─────────────────────────────────────────────────────────────────────

_CURRENT: ContextVar["CostMeter | None"] = ContextVar("horon_cost_meter", default=None)


class CostMeter:
    """收集 `with` 块内发生的模型调用。可以嵌套：内层记的调用也会算进外层。"""

    def __init__(self) -> None:
        self.calls: list[dict[str, Any]] = []
        self._token = None

    def __enter__(self) -> "CostMeter":
        self._outer = _CURRENT.get()
        self._token = _CURRENT.set(self)
        return self

    def __exit__(self, *exc) -> None:
        _CURRENT.reset(self._token)
        if self._outer is not None:
            self._outer.calls.extend(self.calls)

    def add(self, kind: str, model: str, input_tokens: int | None,
            output_tokens: int | None, cost_usd: float | None) -> None:
        self.calls.append({
            "kind": kind,
            "model": model,
            "input_tokens": input_tokens or 0,
            "output_tokens": output_tokens or 0,
            "cost_usd": cost_usd,
        })

    @property
    def cost_usd(self) -> float:
        return sum(c["cost_usd"] for c in self.calls if c["cost_usd"] is not None)

    def summary(self) -> dict[str, Any]:
        return {
            "cost_usd": self.cost_usd,
            "input_tokens": sum(c["input_tokens"] for c in self.calls),
            "output_tokens": sum(c["output_tokens"] for c in self.calls),
            "unpriced_calls": sum(1 for c in self.calls if c["cost_usd"] is None),
            "calls": list(self.calls),
        }


def _number(value: Any) -> int | float | None:
    return value if isinstance(value, (int, float)) and not isinstance(value, bool) else None


def record_usage(kind: str, model: str, usage: Any) -> None:
    """记一次模型调用。model 是完整模型 ID；usage 是响应里的 usage 字段（可能缺失或字段名不同）。

    token 数兼容两种写法：prompt_tokens/completion_tokens（嵌入、聊天）、
    input_tokens/output_tokens（decisions、responses）。美元数取 usage.cost；没有就按
    PRICES_PER_TOKEN[model] 折算；单价表里也没有、或 token 数缺失，记 None。
    """
    meter = _CURRENT.get()
    if meter is None:
        return
    usage = usage if isinstance(usage, dict) else {}
    tokens_in = _number(usage.get("prompt_tokens", usage.get("input_tokens")))
    tokens_out = _number(usage.get("completion_tokens", usage.get("output_tokens")))
    cost = _number(usage.get("cost"))
    price = PRICES_PER_TOKEN.get(model)
    if cost is None and price is not None and tokens_in is not None and tokens_out is not None:
        cost = tokens_in * price["input"] + tokens_out * price["output"]
    meter.add(kind, model, tokens_in, tokens_out, cost)

# ── 调用 ─────────────────────────────────────────────────────────────────────

class HTTPStatusError(RuntimeError):
    """服务回了 HTTP 错误状态。和断网、超时（没收到响应）分开，调用方可以据此决定要不要换个请求重试。"""


def _post_json(url: str, payload: dict, api_key: str, timeout: float) -> dict:
    """POST JSON，返回解码后的回复；key 为空不发 Authorization。HTTP 出错抛 HTTPStatusError（带状态码和响应正文）。
    发往 opencode.ai 的请求带一个新的 x-opencode-session：OpenCode Go 缺了它回 400 MissingSessionID。"""
    headers = {"Content-Type": "application/json", "User-Agent": USER_AGENT}
    if api_key:
        headers["Authorization"] = f"Bearer {api_key}"
    if urllib.parse.urlparse(url).hostname == "opencode.ai":
        headers["x-opencode-session"] = str(uuid.uuid4())
    req = urllib.request.Request(url, data=json.dumps(payload, ensure_ascii=False).encode("utf-8"),
                                 headers=headers, method="POST")
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            return json.loads(resp.read().decode("utf-8"))
    except urllib.error.HTTPError as e:
        body = e.read().decode("utf-8", errors="replace")
        raise HTTPStatusError(f"HTTP {e.code} from {url}: {body}") from e


def fetch_embeddings(texts: list[str], timeout: float = 120) -> list[list[float]]:
    """一次给几段文字算向量，按输入顺序返回（未归一化）。embedding_dimensions() 不是 None 时才带 dimensions。
    走 OpenRouter 时带上零留存和 EMBEDDING_PROVIDER_ORDER。"""
    endpoint = embedding_endpoint()
    payload: dict[str, Any] = {"model": endpoint.model, "input": texts}
    if (dimensions := embedding_dimensions()) is not None:
        payload["dimensions"] = dimensions
    if endpoint.is_openrouter:
        payload["provider"] = {"order": EMBEDDING_PROVIDER_ORDER, **ZERO_RETENTION}
    reply = _post_json(f"{endpoint.base_url}/embeddings", payload, endpoint.api_key, timeout)
    record_usage("embedding", endpoint.model, reply.get("usage"))
    return [item["embedding"] for item in sorted(reply["data"], key=lambda item: item.get("index", 0))]


def ask_jev(state: str, questions: dict[str, Any], timeout: float) -> dict[str, Any]:
    """把一组选择题发给 Jev，返回 answers：{题目键: {"probabilities": {选项: 概率}}}。走 OpenRouter 时带上零留存。"""
    endpoint = jev_endpoint()
    payload: dict[str, Any] = {"model": endpoint.model, "state": state, "questions": questions}
    if endpoint.is_openrouter:
        payload["provider"] = dict(ZERO_RETENTION)
    reply = _post_json(f"{endpoint.base_url}/decisions", payload, endpoint.api_key, timeout)
    record_usage("decision", endpoint.model, reply.get("usage"))
    return reply["answers"]


def complete_text(prompt: str, *, kind: str, timeout: float = 120) -> str:
    """把提示词发给起名模型，返回回复文字；kind 是记账标签。
    走 OpenRouter 时关推理并带上零留存；走 OpenCode Go 时用 reasoning_effort 关推理（它不认 reasoning 对象，回 400）。
    别的服务只发标准字段，推理开不开由服务默认决定。"""
    endpoint = namer_endpoint()
    payload: dict[str, Any] = {"model": endpoint.model, "messages": [{"role": "user", "content": prompt}]}
    if endpoint.is_openrouter:
        payload["reasoning"] = {"effort": "none"}
        payload["provider"] = dict(ZERO_RETENTION)
    elif endpoint.is_opencode:
        payload["reasoning_effort"] = "none"
    data = _post_json(f"{endpoint.base_url}/chat/completions", payload, endpoint.api_key, timeout)
    record_usage(kind, endpoint.model, data.get("usage"))
    return data["choices"][0]["message"]["content"] or ""

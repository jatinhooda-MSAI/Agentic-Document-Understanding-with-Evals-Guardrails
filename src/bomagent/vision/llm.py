"""Thin Claude client: disk cache, usage/cost accounting, refusal and truncation checks.

Every request is keyed by a hash of its full parameters. Re-running an eval replays
cached responses, so results are reproducible and free; the recorded cost is still
the cost of the original call, so "cost per drawing" stays honest.
"""

from __future__ import annotations

import hashlib
import json
import threading
import time
from dataclasses import asdict, dataclass, field
from pathlib import Path

from ..config import BASE_URL, CACHE_DIR, MODEL, PRICES, USE_FALLBACKS

FALLBACK_BETA = "server-side-fallback-2026-07-01"


class LLMError(RuntimeError):
    pass


class RefusalError(LLMError):
    pass


class CacheMiss(LLMError):
    pass


@dataclass
class Usage:
    calls: int = 0
    cached_calls: int = 0
    input_tokens: int = 0
    output_tokens: int = 0
    cache_write_tokens: int = 0
    cache_read_tokens: int = 0
    cost_usd: float = 0.0
    seconds: float = 0.0
    fallbacks: int = 0

    def add(self, other: "Usage") -> None:
        for k, v in asdict(other).items():
            setattr(self, k, getattr(self, k) + v)

    def to_dict(self) -> dict:
        d = asdict(self)
        d["cost_usd"] = round(d["cost_usd"], 4)
        d["seconds"] = round(d["seconds"], 1)
        return d


def cost_of(model: str, u: dict) -> float:
    p = PRICES.get(model) or PRICES["claude-opus-5-5"]
    prompt = (u.get("input_tokens", 0) or 0) + (u.get("cache_creation_input_tokens", 0) or 0) + (
        u.get("cache_read_input_tokens", 0) or 0)
    if "long" in p and prompt > p["long_threshold"]:
        p = p["long"]
    return (u.get("input_tokens", 0) * p["input"] + u.get("output_tokens", 0) * p["output"]
            + u.get("cache_creation_input_tokens", 0) * p["cache_write"]
            + u.get("cache_read_input_tokens", 0) * p["cache_read"]) / 1e6


def _canonical(params: dict) -> str:
    return json.dumps(params, sort_keys=True, default=str, separators=(",", ":"))


@dataclass
class LLM:
    model: str = MODEL
    cache_dir: Path = CACHE_DIR
    use_cache: bool = True
    offline: bool = False  # replay only; raise CacheMiss instead of calling the API
    usage: Usage = field(default_factory=Usage)
    _client: object = None
    _lock: threading.Lock = field(default_factory=threading.Lock)

    @property
    def client(self):
        if self._client is None:
            import anthropic

            self._client = anthropic.Anthropic(base_url=BASE_URL, max_retries=4, timeout=600)
        return self._client

    def create(self, **params) -> "object":
        """Call messages (beta endpoint, streamed). Returns a BetaMessage."""
        from anthropic.types.beta import BetaMessage

        params.setdefault("model", self.model)
        if USE_FALLBACKS and params["model"].startswith(("claude-opus-5", "claude-sonnet-5-5", "claude-fable")):
            params.setdefault("betas", [FALLBACK_BETA])
            params.setdefault("fallbacks", "default")
        key = hashlib.sha256(_canonical(params).encode()).hexdigest()
        path = self.cache_dir / key[:2] / f"{key}.json"
        u = Usage(calls=1)
        if self.use_cache and path.exists():
            rec = json.loads(path.read_text())
            msg = BetaMessage.model_validate(rec["message"])
            u.cached_calls = 1
            u.seconds = rec.get("seconds", 0.0)
        else:
            if self.offline:
                raise CacheMiss(f"no cached response for request {key[:12]} (offline mode)")
            t0 = time.time()
            with self.client.beta.messages.stream(**params) as stream:
                msg = stream.get_final_message()
            u.seconds = time.time() - t0
            if self.use_cache:
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_text(json.dumps({"message": msg.model_dump(mode="json"), "seconds": u.seconds}))
        ud = msg.usage.model_dump() if msg.usage else {}
        u.input_tokens = ud.get("input_tokens") or 0
        u.output_tokens = ud.get("output_tokens") or 0
        u.cache_write_tokens = ud.get("cache_creation_input_tokens") or 0
        u.cache_read_tokens = ud.get("cache_read_input_tokens") or 0
        u.cost_usd = cost_of(msg.model, ud)
        iters = ud.get("iterations") or []
        u.fallbacks = int(any(isinstance(it, dict) and it.get("type") == "fallback_message" for it in iters))
        with self._lock:
            self.usage.add(u)
        if msg.stop_reason == "refusal":
            raise RefusalError(f"model refused: {getattr(msg, 'stop_details', None)}")
        return msg

    def snapshot(self) -> Usage:
        with self._lock:
            u = Usage()
            u.add(self.usage)
            return u


def text_of(msg) -> str:
    return "".join(b.text for b in msg.content if getattr(b, "type", None) == "text")

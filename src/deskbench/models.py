"""Models under test and the OpenRouter client. The key is read at call time and never logged."""

from __future__ import annotations

import os
import random
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import httpx

from .actions import CoordSpace

URL = "https://openrouter.ai/api/v1/chat/completions"
KEY_FILE = Path.home() / ".config" / "deskbench" / ".env"


@dataclass(frozen=True)
class Model:
    short: str
    id: str
    host: str  # one fixed host per model: the maker's own API unless it trains on prompts
    coords: CoordSpace = "pixels"  # set from `deskbench calibrate`, never by guesswork
    # The screen it works on, where the usual one is more than its API can take in. DeepSeek's shrinks every picture above
    # about 1.7 megapixels, and then one click in five on a full HD drawing lands more than 10 px off.
    screen: tuple[int, int] | None = None


MODELS = {
    m.short: m
    for m in (
        Model("deepseek-flash", "deepseek/deepseek-v4.1-flash-1214", "siliconflow/fp8", screen=(1280, 720)),
        Model("glm-flash", "z-ai/glm-5.3-flash", "z-ai"),
        Model("helium", "google/gemini-helium", "google-ai-studio", "norm1000"),
        Model("neon", "google/gemini-4-neon", "google-ai-studio", "norm1000"),
        Model("sonnet", "anthropic/claude-sonnet-5.6", "anthropic"),
        Model("opus", "anthropic/claude-opus-5.6", "anthropic"),
        Model("terra", "openai/gpt-6.1-terra", "openai"),
        Model("sol", "openai/gpt-6.2-sol", "openai"),
        Model("astra", "openai/gpt-6.3-astra", "openai"),
    )
}


class ProviderError(RuntimeError):
    """The API failed after retries. Not a model failure."""


def api_key() -> str:
    key = os.environ.get("OPENROUTER_API_KEY", "")
    if not key and KEY_FILE.exists():
        for line in KEY_FILE.read_text(encoding="utf-8-sig").splitlines():
            name, _, value = line.partition("=")
            if name.strip() == "OPENROUTER_API_KEY":
                key = value.strip().strip("\"'")
    if not key:
        raise SystemExit(f"No OpenRouter key. Set OPENROUTER_API_KEY or fill in {KEY_FILE}")
    return key


def chat(
    model: Model,
    messages: list[dict[str, Any]],
    tools: list[dict[str, Any]],
    *,
    max_tokens: int = 32000,  # 8000 cut off a slow thinker in the middle of its geometry, again and again
    private: bool = False,
    session: str = "",
    tries: int = 5,
) -> dict[str, Any]:
    """One completion. `private` restricts routing to providers that do not collect data."""
    body: dict[str, Any] = {
        "model": model.id,
        "messages": messages,
        **({"tools": tools} if tools else {}),
        "max_tokens": max_tokens,
        "usage": {"include": True},
        "provider": {
            "only": [model.host],
            "allow_fallbacks": False,
            "require_parameters": True,
            "data_collection": "deny" if private else "allow",
        },
    }
    if session:
        body["session_id"] = session  # keeps a run on one server, so its prompt cache is found again
    if model.host == "anthropic":
        body["cache_control"] = {"type": "ephemeral"}  # the others cache without being asked
    last = ""
    for attempt in range(tries):
        try:
            r = httpx.post(
                URL, json=body, headers={"Authorization": f"Bearer {api_key()}"}, timeout=httpx.Timeout(900, connect=30)
            )
            if r.status_code == 200:
                data: dict[str, Any] = r.json()
                if data.get("choices") and not data["choices"][0].get("error"):
                    return data
                last = str(data.get("error") or data["choices"][0].get("error"))[:400]
            else:
                last = f"HTTP {r.status_code}: {r.text[:400]}"
                if r.status_code in (400, 401, 402, 403, 404):
                    break
        except (httpx.HTTPError, ValueError) as ex:
            last = repr(ex)[:300]
        time.sleep(min(30, 2**attempt) + random.random())
    raise ProviderError(f"{model.id}: {last}")

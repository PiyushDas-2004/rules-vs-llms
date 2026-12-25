"""One Gemini client for the whole repo.

Every response is saved to results/llm_cache/<task>.jsonl with its token counts and latency.
Re-running reads from there, so anyone can reproduce the reported numbers without a key.
A call that is not saved needs GEMINI_API_KEY in .env; without it we raise and never invent.
"""
from __future__ import annotations

import hashlib
import json
import os
import time
from dataclasses import asdict, dataclass
from functools import lru_cache
from pathlib import Path

from dotenv import load_dotenv
from pydantic import ValidationError

ROOT = Path(__file__).resolve().parents[1]
CACHE = ROOT / "results" / "llm_cache"
load_dotenv(ROOT / ".env")

MODEL = os.getenv("GEMINI_MODEL", "gemini-3.5-flash-lite")
STRONGER = "gemini-helium"  # the newest general model on the free tier: for one-off jobs, and to compare
MAX_RPM = float(os.getenv("GEMINI_MAX_RPM", "10"))

# Paid-tier USD per 1M tokens (input, output), read on 25 Dec 2026 from
# https://aistudio.google.com/docs/pricing. The runs use the free tier; the paid price is reported
# because the free tier would not carry 100,000 users.
PRICES = {
    "gemini-helium": (1.50, 7.50),
    "gemini-3.5-flash-lite": (0.30, 2.50),
    "gemini-3.1-flash-lite": (0.25, 1.50),
}


class LiveCallNeeded(RuntimeError):
    """The response is not saved, and it cannot be requested now."""


@dataclass
class Reply:
    text: str
    input_tokens: int
    output_tokens: int  # includes thinking tokens, which are billed as output
    seconds: float
    model: str

    @property
    def usd(self) -> float:
        price_in, price_out = PRICES[self.model]
        return (self.input_tokens * price_in + self.output_tokens * price_out) / 1e6

    def parse(self, schema):
        """The answer as `schema`, or None if the model returned something unreadable."""
        try:
            return schema.model_validate_json(self.text)
        except ValidationError:
            return None


_memory: dict[str, dict[str, Reply]] = {}
_last_call = 0.0


def _load(task: str) -> dict[str, Reply]:
    if task not in _memory:
        path = CACHE / f"{task}.jsonl"
        rows = path.read_text(encoding="utf-8").splitlines() if path.exists() else []
        _memory[task] = {r["key"]: Reply(**r["reply"]) for r in map(json.loads, rows)}
    return _memory[task]


def have_key() -> bool:
    return bool(os.getenv("GEMINI_API_KEY", "").strip())


@lru_cache
def _client():
    from google import genai
    return genai.Client(api_key=os.environ["GEMINI_API_KEY"].strip())


def ask(task: str, prompt: str, schema=None, repeat: int = 0, model: str | None = None) -> Reply:
    """Send one prompt. `repeat` separates repeated runs of the same prompt. No temperature is set:
    Google has deprecated it for these models, so there is no switch that makes answers repeatable."""
    global _last_call
    model = model or MODEL
    schema_text = json.dumps(schema.model_json_schema(), sort_keys=True) if schema else ""
    key = hashlib.sha256("\x1f".join([model, prompt, schema_text, str(repeat)]).encode()).hexdigest()[:24]
    saved = _load(task)
    if key in saved:
        return saved[key]
    if not have_key():
        raise LiveCallNeeded(f"{task}: response not saved and GEMINI_API_KEY is empty in .env")

    from google.genai import errors, types
    from httpx2 import TransportError

    # The small models sometimes never stop writing. A cut-off answer is unreadable, and counted as such.
    small = model != STRONGER
    config = types.GenerateContentConfig(max_output_tokens=8_192 if small else None,
                                         http_options=types.HttpOptions(timeout=60_000 if small else 240_000))
    if schema:
        config.response_mime_type = "application/json"
        config.response_schema = schema
    for attempt in range(6):
        time.sleep(max(0.0, _last_call + 60 / MAX_RPM - time.time()))
        _last_call = start = time.time()
        try:
            r = _client().models.generate_content(model=model, contents=prompt, config=config)
            break
        except (errors.APIError, TransportError) as err:
            code = getattr(err, "code", "no connection")
            if code not in (429, 500, 503, 504, "no connection"):
                raise
            print(f"   {task}: {code} {str(getattr(err, 'message', '') or err)[:160]!r}", flush=True)
            if attempt == 5 or "PerDay" in str(err):  # waiting does not help against a daily limit
                raise LiveCallNeeded(f"{task}: Gemini refused (code {code}). Answers so far are saved, "
                                     "so running the same command later carries on from here.") from err
            time.sleep(min(60, 5 * 2 ** attempt))
    use = r.usage_metadata
    reply = Reply(r.text or "", use.prompt_token_count or 0,
                  (use.candidates_token_count or 0) + (use.thoughts_token_count or 0),
                  round(time.time() - start, 3), model)
    CACHE.mkdir(parents=True, exist_ok=True)
    with (CACHE / f"{task}.jsonl").open("a", encoding="utf-8") as f:
        f.write(json.dumps({"key": key, "reply": asdict(reply)}, ensure_ascii=False) + "\n")
    saved[key] = reply
    return reply

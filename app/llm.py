"""Free-model router, in layers. If one layer fails (quota, timeout, bad JSON), the next one answers:
replay cache -> Gemini 2.5 Flash -> Groq gpt-oss-120b -> Gemini Flash-Lite -> Groq Qwen 3.8 27B -> offline rules.

- Every answer must be JSON and pass a validator; a failed answer is retried once with the error, then the next provider is tried.
- Answers are cached by prompt hash, so the hosted demo replays real model output at zero cost and judges never hit a rate limit.
- Every call is logged to the trace: provider, model, tokens, time, retries, failures.
"""
import hashlib
import json
import os
import time
from functools import partial
from pathlib import Path

import httpx

ROOT = Path(__file__).resolve().parent.parent
try:                                    # keys live in pilotproof/.env on your machine, never in the code
    from dotenv import load_dotenv
    load_dotenv(ROOT / ".env")
except ImportError:
    pass

CACHE = ROOT / "data" / "cache"


def _gemini(prompt, model):
    key = os.getenv("GEMINI_API_KEY")
    r = httpx.post(f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent",
                   headers={"x-goog-api-key": key}, timeout=60,
                   json={"contents": [{"parts": [{"text": prompt}]}],
                         "generationConfig": {"responseMimeType": "application/json", "temperature": 0}})
    r.raise_for_status()
    d = r.json()
    text = d["candidates"][0]["content"]["parts"][0]["text"]
    u = d.get("usageMetadata", {})
    return text, u.get("promptTokenCount", 0), u.get("candidatesTokenCount", 0), model


def _groq(prompt, model):
    key = os.getenv("GROQ_API_KEY")
    r = httpx.post("https://api.groq.com/openai/v1/chat/completions", timeout=60,
                   headers={"Authorization": f"Bearer {key}"},
                   json={"model": model, "temperature": 0, "response_format": {"type": "json_object"},
                         "messages": [{"role": "user", "content": prompt}]})
    r.raise_for_status()
    d = r.json()
    u = d.get("usage", {})
    return d["choices"][0]["message"]["content"], u.get("prompt_tokens", 0), u.get("completion_tokens", 0), model


# (name, key it needs, call). Providers alternate, so an outage or spent quota at one costs a single hop.
# Model names change: Groq retired Llama 3.x and Google closed gemini-2.5-flash-lite to new keys in late 2026.
PROVIDERS = [
    ("gemini", "GEMINI_API_KEY", partial(_gemini, model=os.getenv("GEMINI_MODEL", "gemini-2.5-flash"))),
    ("groq", "GROQ_API_KEY", partial(_groq, model=os.getenv("GROQ_MODEL", "openai/gpt-oss-120b"))),
    ("gemini-lite", "GEMINI_API_KEY", partial(_gemini, model=os.getenv("GEMINI_LITE_MODEL", "gemini-flash-lite-latest"))),
    ("groq-small", "GROQ_API_KEY", partial(_groq, model=os.getenv("GROQ_SMALL_MODEL", "qwen/qwen3.8-27b"))),
]


class LLM:
    def __init__(self, trace, use_cache=True):
        self.trace, self.use_cache = trace, use_cache
        CACHE.mkdir(parents=True, exist_ok=True)

    def json(self, task, prompt, validate):
        """Returns a validated dict, or None when no model could produce one (caller falls back to rules)."""
        key = hashlib.sha256((task + "\n" + prompt).encode()).hexdigest()[:24]
        cached = CACHE / f"{task}-{key}.json"
        if self.use_cache and cached.exists():
            c = json.loads(cached.read_text(encoding="utf-8"))
            if validate(c["answer"]) is None:
                self.trace.event(task, f"Replayed a saved {c['provider']} answer", provider="replay:" + c["provider"],
                                 model=c["model"], tokens=c["tokens"], ms=0)
                return c["answer"]
        available = [p for p in PROVIDERS if os.getenv(p[1])]
        if not available:
            self.trace.event(task, "No model key set, used offline rules instead", provider="offline", warn=True)
            return None
        for name, _, fn in available:
            ask = prompt
            for attempt in (1, 2):
                t0 = time.time()
                try:
                    text, tin, tout, model = fn(ask)
                    ms = int((time.time() - t0) * 1000)
                    obj = json.loads(text)
                    err = validate(obj)
                except httpx.HTTPStatusError as e:  # quota (429), bad key (401/403), outage (5xx): next layer
                    ms = int((time.time() - t0) * 1000)
                    self.trace.event(task, f"{name} unavailable (HTTP {e.response.status_code}), trying the next layer",
                                     provider=name, ms=ms, warn=True)
                    break
                except Exception as e:          # network, malformed JSON
                    ms, err, tin, tout, model, obj = int((time.time() - t0) * 1000), type(e).__name__, 0, 0, name, None
                if err is None:
                    self.trace.event(task, f"Answer from {name}" + (" after one retry" if attempt == 2 else ""),
                                     provider=name, model=model, tokens=tin + tout, ms=ms, retried=attempt == 2)
                    cached.write_text(json.dumps({"provider": name, "model": model, "tokens": tin + tout, "answer": obj},
                                                 ensure_ascii=False, indent=1), encoding="utf-8")
                    return obj
                self.trace.event(task, f"{name} answer rejected: {err}", provider=name, model=model, tokens=tin + tout, ms=ms, warn=True)
                ask = prompt + f"\n\nYour previous answer was rejected: {err}\nReturn corrected JSON only."
        self.trace.event(task, "Every model failed, used offline rules instead", provider="offline", warn=True)
        return None

"""The lab log: every step of a run, in order, with time, tokens and anything that went wrong."""
import time


class Trace:
    def __init__(self):
        self.events, self.t0 = [], time.time()

    def event(self, step, text, provider=None, model=None, tokens=0, ms=None, warn=False, retried=False):
        self.events.append({"step": step, "text": text, "provider": provider, "model": model, "tokens": tokens,
                            "ms": ms, "warn": warn, "retried": retried})

    def timed(self, step, text):
        """Context manager for code steps: records how long they took."""
        trace = self

        class _T:
            def __enter__(self):
                self.t = time.time()
                return self

            def __exit__(self, *a):
                trace.event(step, self.text if hasattr(self, "text") else text, provider="code",
                            ms=int((time.time() - self.t) * 1000))
        return _T()

    def summary(self):
        calls = [e for e in self.events if e["provider"] not in (None, "code", "offline")]
        return {"ms": int((time.time() - self.t0) * 1000), "tokens": sum(e["tokens"] for e in self.events),
                "model_calls": sum(1 for e in calls if not str(e["provider"]).startswith("replay")),
                "replayed": sum(1 for e in calls if str(e["provider"]).startswith("replay")),
                "offline": any(e["provider"] == "offline" for e in self.events), "cost_eur": None if any(not str(e["provider"]).startswith("replay") for e in calls) else 0}

from app import llm
from app.trace import Trace


def test_provider_diagnostic_stays_private(monkeypatch, tmp_path):
    def failing_provider(prompt):
        raise ValueError("private diagnostic details")

    monkeypatch.setenv("SAMPLE_PROVIDER", "enabled")
    monkeypatch.setattr(llm, "CACHE", tmp_path)
    monkeypatch.setattr(llm, "PROVIDERS", [("sample", "SAMPLE_PROVIDER", failing_provider)])
    trace = Trace()
    llm.LLM(trace).json("notes", "sample", lambda _: None)
    assert "private diagnostic details" not in str(trace.events)

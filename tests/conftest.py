"""Tests never call a live model and never write to the real replay cache."""
import pytest

from app import llm


@pytest.fixture(autouse=True)
def offline(tmp_path, monkeypatch):
    monkeypatch.setenv("GEMINI_API_KEY", "")
    monkeypatch.setenv("GROQ_API_KEY", "")
    monkeypatch.setattr(llm, "CACHE", tmp_path / "cache")

import pytest
from app import store


def test_single_signed_slot(tmp_path, monkeypatch):
    monkeypatch.setattr(store, "DB", tmp_path / "review.db")
    store.add_signature("sample", 3, "page", {}, {}, "", "first")
    with pytest.raises(Exception) as error:
        store.add_signature("sample", 3, "page", {}, {}, "", "second")
    assert isinstance(error.value, store.AlreadySigned)
    assert store.signature("sample", 3)["fingerprint"] == "first"

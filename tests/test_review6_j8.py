from test_close import c, add_and_sign, GO


def test_invalid_extension_length_does_not_consume_signature(c):
    add_and_sign(c,6)
    rec={**GO,"decision":"Extend the pilot","extend":2.0}
    from app import close,store
    import pytest
    with pytest.raises(ValueError):
        close.close("tp",rec)
    assert store.latest("tp","close") is None
    assert c.post("/api/pilots/tp/close",json={**rec,"extend":2}).status_code==200

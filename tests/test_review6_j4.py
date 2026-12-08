from app import close,main
from test_close import c,add_and_sign,GO


def test_extension_nav_uses_same_dates_on_all_surfaces(c):
    add_and_sign(c,6)
    s=close.close("tp",{**GO,"decision":"Extend the pilot","extend":2})["summary"]
    assert s["planned"][-2]["start"] == main._row("tp")["planned"][-2]["start"]
    assert s["planned"] == c.get("/api/pilots/tp/setup").json()["planned"]

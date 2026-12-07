import pytest
from app import setup
from test_setup import NOTES, crit


def test_exact_case_and_flag_source():
    assert setup.validator(NOTES)(crit(quote="NINE OF TWELVE"))
    assert setup.validator(NOTES)(crit(flag={"line":1,"quote":"Kickoff","why":"check"}))


def test_lock_rechecks_exact_source(tmp_path, monkeypatch):
    monkeypatch.setattr(setup, "DATA", tmp_path)
    pilot = dict(startup="A",product="X",partner="B",people="users",champ="C",buyer="D",
                 start="2026-10-01",weeks=2,n=12,founder="Test Founder")
    with pytest.raises(ValueError, match="quote"):
        setup.create(dict(pilot=pilot, criteria=crit(quote="All twelve agreed")["criteria"],
                          champion_agreed=True,notes=NOTES))

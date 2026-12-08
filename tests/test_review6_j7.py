import pytest
from app import setup
from test_criterion_meaning import _body


@pytest.mark.parametrize("field",["practice","champion_agreed"])
def test_setup_requires_boolean_flags(tmp_path,monkeypatch,field):
    monkeypatch.setattr(setup,"DATA",tmp_path)
    body=_body(meaning_ok=True)
    body[field]="false"
    with pytest.raises(ValueError):
        setup.create(body)

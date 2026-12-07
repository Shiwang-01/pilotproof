import pytest
from app.close import _recommend


@pytest.mark.parametrize("rows", [
    [("worked","rate","met")],
    [("used","active_weekly","not met")],
    [("used","active_weekly","met"), ("worked","rate","met")],
    [("used","active_weekly","met"), ("worked","rate","met"), ("approved","approval","agreed")],
])
def test_incomplete_rollout_or_stop_proof_extends(rows):
    criteria = [dict(proof=p,kind=k,status=s,claim=None,miss_run=2,weeks=2,short=p,agreed_week=None)
                for p,k,s in rows]
    assert _recommend({"budget_owner":{"name":"Owen Hale"}}, criteria)["value"] == "Extend the pilot"

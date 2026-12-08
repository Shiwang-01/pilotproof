from app import ingest
from test_intake import pilot


def test_unspecified_baseline_direction_is_unmeasured(pilot):
    c=next(c for c in pilot["criteria"] if c["proof"]=="worked")
    c["text"]="Proposed result target: 8%"
    assert next(x for x in ingest.engine_view(pilot)["criteria"] if x["id"]==c["id"])["kind"]=="unmeasured"

import pytest
from app import ingest, intake
from test_intake import pilot, files


@pytest.mark.parametrize("text", [" ", "x"*2_000_001, "other,header\nx,y"], ids=["blank","oversize","missing-header"])
def test_bad_export_writes_nothing(pilot, tmp_path, text):
    fs = files(pilot)
    fs[1]["text"] = text
    with pytest.raises(ValueError):
        intake.add_week("tp", 1, {"files":fs})
    assert not (tmp_path/"tp/sources/usage_w1.csv").exists()


def test_mapping_is_local_to_file(pilot):
    fs = files(pilot)
    old = pilot["columns"]["usage"]["who"]
    fs[0]["text"] = fs[0]["text"].replace(old, "staff")
    intake.add_week("tp",1,{"files":fs,"columns":{"usage":{"who":"staff"}}})
    assert ingest.load_pilot("tp")["usage"]["user"] == old
    assert ingest.load_sources("tp")["usage_w1.csv"]["rows"][0][old] == "m-1"

def test_invalid_talk_date_refused_before_saving_exports(pilot,tmp_path):
    fs=files(pilot)
    fs[-1]["name"]="call_2026-13-40_notes.txt"
    with pytest.raises(ValueError, match="date that doesn't exist"):
        intake.add_week("tp",1,{"files":fs})
    assert not (tmp_path/"tp/sources/usage_w1.csv").exists()

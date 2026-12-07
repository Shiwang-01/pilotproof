from app import metrics


def test_absent_participants_are_unknown_and_header_is_not_a_person():
    pilot = {"usage":{"user":"user","count":"count","date":"date","site":None},"n":3}
    rows = [dict(date="2026-01-01",user="A",count="1",_line=2),dict(date="date",user="user",count="count",_line=3)]
    usage = metrics.usage_rows({"u":{"id":"u","kind":"csv","rows":rows}},pilot)
    assert len(usage) == 1
    result = metrics.active_weekly({"threshold":3},{**pilot,"sites":{metrics.ALL:["A"]}},usage,
                                   {"start":"2026-01-01","end":"2026-01-07"})
    assert (result["status"],result["confirmed"],result["possible"],result["total"]) == ("unclear",1,3,3)

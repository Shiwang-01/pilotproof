from app.metrics import rate


def test_weekly_result_supersedes_overlapping_setup_file():
    day="2026-01-01"
    def source(n):return dict(kind="csv",rows=[dict(day=day,n=n,total=100,_line=2)])
    c=dict(columns=dict(when="day",top="n",bottom="total"),direction="below",threshold=5)
    result=rate(c,{},{"setup.csv":source(0),"results_w1.csv":source(8)},
                {"n":1,"start":day,"end":"2026-01-07"},None)
    assert (result["status"],result["value"],result["rows"]) == ("not met",8,1)

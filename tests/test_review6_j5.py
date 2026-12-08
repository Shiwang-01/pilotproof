from app import metrics


def test_display_distinguishes_both_sides_from_threshold():
    days=["2026-01-01","2026-01-08"]
    weeks=[dict(n=i+1,start=d,end=d) for i,d in enumerate(days)]
    c=dict(text="Keep errors under 5%",columns=dict(when="day",top="n",bottom="d"),direction="below",threshold=5)
    src={"r":{"kind":"csv","rows":[dict(day=day,n=n,d=100000) for day,n in zip(days,[4999,5001])]}}
    r=metrics.rate(c,{},src,weeks[1],weeks[0])
    assert (r["value"],r["previous"],r["comparison"],r["status"]) == (5.001,4.999,"under","not met")

from datetime import date,timedelta
from app import main


def test_actual_week_still_gates_when_plan_omits_it(monkeypatch):
    end=str(date.today()+timedelta(days=1))
    cfg={"weeks":[{"n":1,"end":end}],"planned":[{"n":2,"end":end}]}
    monkeypatch.setattr(main,"load_pilot",lambda pid:cfg)
    assert main.week_open_errors("pilot",1)

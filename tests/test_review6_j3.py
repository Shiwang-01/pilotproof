from app.setup import parts


def test_negated_goal_and_reversed_comparator_need_confirmation():
    info={"people":"stores"}
    result=parts("Worked",["Keep errors under ",{"v":5},"% every week"],"Errors must stay above 5% every week.",info)
    assert result[0]["v"]=="Under 5%" and not result[0]["ok"]
    used=parts("Used",["At least ",{"v":9}," stores submit reports every week"],
               "Nine stores do not submit reports every week.",info)
    assert not used[1]["ok"]


def test_buyer_name_and_number_roles():
    p=parts("Buyer",["Owen Hale agrees rollout terms by week ",{"v":6},""],
            "Owen Park agrees rollout terms for 6 stores.",{"buyer":"Owen Hale"})
    assert not p[0]["ok"] and not p[2]["ok"]

def test_one_historical_week_is_not_a_weekly_commitment():
    p=parts("Used",["At least ",{"v":9}," stores submit reports every week"],
            "Nine stores submit reports in week one.",{"people":"stores"})
    assert not p[2]["ok"]

from app.judge import tidy


def test_quote_full_stop_before_comma():
    assert tidy('said "off sick most of the week.," which') == 'said "off sick most of the week," which'
    assert tidy('said "until that is fixed.", which') == 'said "until that is fixed," which'
    assert tidy("I can only recommend., which") == "I can only recommend, which"


def test_leaves_normal_text_alone():
    s = "Up 1.5 points, from 84% to 88%. Fine."
    assert tidy(s) == s

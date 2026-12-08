from itertools import product

from app.judge import recommend

STATES = ["on track", "unclear", "at risk", "no evidence"]


def test_text_names_the_option_it_picks():
    # "Hold rollout" is its own option, so only that pick may open with those words.
    for u, w, a in product(STATES, repeat=3):
        for complete in (True, False):
            r = recommend({"used": u, "worked": w, "approved": a}, {"name": "Léa Martin"}, {"complete": complete})
            if r["text"].startswith("Hold rollout"):
                assert r["value"].startswith("Hold rollout"), (u, w, a, r)
            if r["value"].startswith("Extend"):
                assert not r["text"].startswith("Hold"), (u, w, a, r)

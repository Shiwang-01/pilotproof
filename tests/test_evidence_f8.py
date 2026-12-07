from app import judge, metrics
from app.ingest import load_pilot, load_sources
from app.pipeline import _display


def test_owner_contact_does_not_prove_agreed_terms():
    pilot = load_pilot("maison-lumiere")
    sources = load_sources("maison-lumiere", ("sources", "late"))
    call = next(s for s in sources.values() if s["kind"] == "call")
    call["lines"][100] = {"speaker": "Marc Dubois", "text": "Marc Dubois: Let's review next month.",
                          "said": "Let's review next month.", "n": 100}
    results = metrics.compute(pilot, sources, 3)
    proofs = metrics.proofs(pilot, results)
    assert proofs["approved"] == "unclear"
    assert judge.recommend(proofs, pilot["champion"])["value"] != "Continue the pilot as planned"
    criterion = next(c for c in pilot["criteria"] if c["id"] == "c4")
    assert "unverified" in _display(criterion, results["c4"]).lower()
    flag = next(f for f in judge.build_flags(pilot, results, [], 3) if f["criterion"] == "c4")
    assert flag["actions"] and flag["confidence"] == "low"

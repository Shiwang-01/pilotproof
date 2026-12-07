from app.trace import Trace


def test_live_cost_requires_provider_billing_evidence():
    trace = Trace()
    trace.event("notes", "sample response", provider="sample", tokens=16)
    assert trace.summary()["cost_eur"] is None

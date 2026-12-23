"""Compare decisions with labelled emails. A wrong handover counts most: it ships the wrong part."""

from __future__ import annotations

from .handover import Handover, process
from .records import Records


def correct(h: Handover, expect: dict) -> bool:
    if h.decision != expect["decision"]:
        return False
    return h.decision != "ready" or (
        h.imo == expect["imo"] and h.port == expect["port"] and h.needed_by == expect["needed_by"]
        and {i["part"]: i["quantity"] for i in h.items} == expect["items"])


def evaluate(emails: list[dict], records: Records) -> dict:
    results = [(e, process({k: v for k, v in e.items() if k != "expect"}, records)) for e in emails]
    ready = [(e, h) for e, h in results if h.decision == "ready"]
    return {
        "emails": len(results), "correct": sum(correct(h, e["expect"]) for e, h in results),
        "ready": len(ready), "should_be_ready": sum(e["expect"]["decision"] == "ready" for e in emails),
        "wrong_handovers": [e["id"] for e, h in ready if not correct(h, e["expect"])],
        "mistakes": [(e["id"], e["expect"]["decision"], h.decision, "; ".join(h.reasons)[:110])
                     for e, h in results if not correct(h, e["expect"])],
    }

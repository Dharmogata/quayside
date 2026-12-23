"""What the pilot is worth. Every assumption is an input, so anyone can challenge it."""

from __future__ import annotations

from collections import Counter

from .handover import Handover


def value(results: list[Handover], emails_per_month: float, minutes_by_hand: float,
          minutes_to_approve: float, minutes_to_send_question: float) -> dict:
    """Emails that go to a person save nothing, and nothing is claimed for them."""
    if not results:
        raise ValueError("no emails")
    counts = Counter(h.decision for h in results)
    per_email = (counts["ready"] * max(0, minutes_by_hand - minutes_to_approve)
                 + counts["ask"] * max(0, minutes_by_hand - minutes_to_send_question)) / len(results)
    return {"emails": len(results), **{d: counts[d] for d in ("ready", "ask", "person")},
            "hours_per_month": per_email * emails_per_month / 60}

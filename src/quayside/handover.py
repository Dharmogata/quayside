"""Decide what happens to an email: ready to hand over, ask the customer, or a person takes it."""

from __future__ import annotations

from dataclasses import asdict, dataclass, field

from .extract import Reading, read
from .records import Records

ASK = {
    "en": {"vessel": "the vessel's name and IMO number", "items": "the part number and quantity for each item",
           "quantity": "the quantity for {}", "port": "the delivery port",
           "needed_by": "the date you need the parts, with the month written out",
           "confirm": "whether you mean {}",
           "open": "Thank you for your enquiry. To prepare it without delay, could you please confirm:",
           "close": "We will continue as soon as we have this."},
    "ko": {"vessel": "선박명과 IMO 번호", "items": "품목별 부품 번호와 수량", "quantity": "{} 수량",
           "port": "납품 항구", "needed_by": "필요하신 날짜(월을 글자로 적어 주세요)", "confirm": "{} 품목이 맞는지 여부",
           "open": "문의해 주셔서 감사합니다. 빠르게 준비할 수 있도록 아래 내용을 확인 부탁드립니다.",
           "close": "확인해 주시면 바로 진행하겠습니다."},
}


@dataclass
class Handover:
    email_id: str
    decision: str                               # ready | ask | person
    reasons: list[str] = field(default_factory=list)
    imo: str | None = None
    vessel: str | None = None
    items: list[dict] = field(default_factory=list)
    port: str | None = None
    needed_by: str | None = None
    draft_reply: str | None = None

    as_dict = asdict


def _vessel(r: Reading, records: Records) -> tuple[str | None, str | None]:
    """IMO from the number or the name. The second value is a conflict a person must settle."""
    by_name = [i for i, v in records.vessels.items() if v["name"] == r.vessel]
    if r.imo and r.vessel and by_name != [r.imo]:
        return None, f"IMO {r.imo} does not belong to {r.vessel}"
    if r.imo and r.imo not in records.vessels:
        return None, f"IMO {r.imo} is not in our installed base"
    return r.imo or (by_name[0] if len(by_name) == 1 and "vessel" not in r.notes else None), None


def process(email: dict, records: Records, reading: Reading | None = None) -> Handover:
    r = reading or read(email, records)
    out = Handover(email["id"], "person", port=r.port, needed_by=r.needed_by)
    imo, conflict = _vessel(r, records)
    problems = list(r.stops) + ([conflict] if conflict else [])
    if imo:
        out.imo, out.vessel = imo, records.vessels[imo]["name"]

    for number, quantity in r.items.items():
        part = records.parts.get(number)
        if part is None:
            problems.append(f"{number} is not in the catalogue")
            continue
        item = {"part": number, "name": part["name"], "quantity": quantity}
        if imo:
            fits = [e for e in records.vessels[imo]["equipment"] if e["model"] in part["fits"]]
            if not fits:
                problems.append(f"{number} does not fit any equipment on {out.vessel}")
            item["equipment"] = [e["serial"] for e in fits]
        out.items.append(item)
    if problems:
        out.reasons = problems
        return out

    words, questions = ASK[r.language], []
    if not imo:
        questions.append(words["vessel"])
    if not r.items:
        names = [f"{records.parts[n]['name']} ({n})" for n in r.named_only]
        if not names and not imo and not r.port:
            out.reasons = ["no part, vessel or port recognised"]
            return out
        questions.append(words["confirm"].format(" / ".join(names)) if names else words["items"])
        if names:
            questions.append(words["quantity"].format(" / ".join(r.named_only)))
    elif "items" in r.notes:
        questions.append(words["items"])
    questions += [words["quantity"].format(i["part"]) for i in out.items if not i["quantity"]]
    if not r.port:
        questions.append(words["port"])
    if not r.needed_by:
        questions.append(words["needed_by"])
    # Never act on an email we only partly understood. A question to the customer is
    # cheaper to get wrong than a shipment, so it tolerates a stray word or two.
    if len(r.unknown) > (2 if questions else 0):
        out.reasons = ["words not understood: " + ", ".join(r.unknown[:8])]
        return out
    if questions:
        out.decision = "ask"
        out.reasons = questions + [f"unclear: {n}" for n in r.notes.values()]
        out.draft_reply = "\n".join([words["open"], *(f"- {q}" for q in questions), "", words["close"]])
        return out
    out.decision = "ready"
    return out


def teams_card(h: Handover) -> dict:
    """The review request as an Adaptive Card, the format Microsoft Teams and Power Automate use."""
    title = {"ready": "Ready to hand over", "ask": "Question for the customer", "person": "Needs a person"}
    facts = [("Vessel", f"{h.vessel} (IMO {h.imo})" if h.imo else "unknown"), ("Port", h.port or "unknown"),
             ("Needed by", h.needed_by or "unknown"),
             *((i["part"], f"{i['quantity'] or '?'} x {i['name']}") for i in h.items)]
    body = [{"type": "TextBlock", "size": "Medium", "weight": "Bolder", "text": title[h.decision]},
            {"type": "FactSet", "facts": [{"title": a, "value": b} for a, b in facts]}]
    if h.decision != "ready":
        body.append({"type": "TextBlock", "wrap": True, "text": h.draft_reply or "; ".join(h.reasons)})
    return {"type": "AdaptiveCard", "$schema": "http://adaptivecards.io/schemas/adaptive-card.json",
            "version": "1.4", "body": body, "actions": [
                {"type": "Action.Submit", "title": t, "data": {"email": h.email_id, "approve": v}}
                for t, v in (("Approve", True), ("I will handle it", False))]}

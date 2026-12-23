"""Read an email. Plain rules first: they are free, instant and explainable.

A language model can fill the gaps (see `llm.py`), but nothing it says is used unless
the same words are in the email.
"""

from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass, field
from datetime import date

from .records import Records, imo_is_valid

PART = re.compile(r"\bNV[\s-]?(\d{4})[\s-]?(\d{2})(?!\d)", re.I)
IMO = re.compile(r"\bIMO\b\D{0,12}(\d{7})(?!\d)", re.I)
UNIT = r"(?:pcs?|pieces?|sets?|ea|units?|nos?|개|세트|장|매|대)"
WORDS = {w: i for i, w in enumerate("one two three four five six seven eight nine ten".split(), 1)}
WORD_QTY = re.compile(rf"\b({'|'.join(WORDS)})\s+{UNIT}\b", re.I)
QTY = [re.compile(rf"(?<![\d.-])(\d{{1,4}})\s*{UNIT}(?![a-z])", re.I),
       re.compile(r"(?:qty|quantity|수량)\W{0,3}(\d{1,4})(?!\d)", re.I),
       re.compile(r"(?<!\w)[x×]\s*(\d{1,4})(?!\d)", re.I),
       re.compile(r"(?<![\d.-])(\d{1,4})\s*[x×](?!\w)", re.I)]
MONTHS = {m: i for i, m in enumerate(
    "jan feb mar apr may jun jul aug sep oct nov dec".split(), 1)}
MONTH_WORDS = {*MONTHS, "sept", *("january february march april june july august september october "
                                  "november december").split()}
HISTORY = re.compile(r"^\s*(?:-{2,}\s*original message|from:.*|on .+ wrote:|-{2,}\s*원본 메일)", re.I)

# Everyday words of a plain parts request. Anything outside this list, the records and
# the fields above is a word we did not understand, and then a person reads the email.
PLAIN = set("""a about above agent all an and any are arrange as asap at b be before below best better by c calls can
captain ce chief confirm could day days dear deliver delivered delivery details dlvry due e earliest eng engineer
enquiry eta etd find following for from g good greetings have hello hi i if imo in indent inquiry is item items
kind kindly latest lead m many morning mv my need needed needs next no of offer on or order our parts please pls po
port possible price prices purchase purchasing qty quantity quotation quote re ref reference regards required
requires request requirement requirements requisition rfq rgds send ship shipping soon spare spares supply team
thank thanks that the these this time to us v vessel vessels we will with would you your also afternoon address
following list per only just new both each department dept technical superintendent manager date fwd fw""".split())
PLAIN_KO = tuple("""안녕 수고 감사 부탁 견적 요청 문의 드립 드리 합니 입니 아래 품목 부품 선박 납품 납기 필요 입항 예정 담당 구매 수량
번호 항구 주세요 주시 바랍 가능 호선 확인 당사 저희 보내 공급""".split())
PARTICLES_KO = set("""에서 으로 이고 이며 그리고 및 까지 일까지 항에 항으로 항까지 해주 해 를 을 은 는 이 가 의 에 로 도 와 과 호 호에 호는
호의""".split())
MONTH_WORDS = {*MONTHS, "sept", *("january february march april june july august september october "
                                  "november december").split()}
HISTORY = re.compile(r"^\s*(?:-{2,}\s*original message|from:.*|on .+ wrote:|-{2,}\s*원본 메일)", re.I)

# Everyday words of a plain parts request. Anything outside this list, the records and
# the fields above is a word we did not understand, and then a person reads the email.
PLAIN = set("""a about above agent all an and any are arrange as asap at b be before below best better by c calls can
captain ce chief confirm could day days dear deliver delivered delivery details dlvry due e earliest eng engineer
enquiry eta etd find following for from g good greetings have hello hi i if imo in indent inquiry is item items
kind kindly latest lead m many morning mv my need needed needs next no of offer on or order our parts please pls po
port possible price prices purchase purchasing qty quantity quotation quote re ref reference regards required
requires request requirement requirements requisition rfq rgds send ship shipping soon spare spares supply team
thank thanks that the these this time to us v vessel vessels we will with would you your also afternoon address
following list per only just new both each department dept technical superintendent manager date fwd fw""".split())
PLAIN_KO = tuple("""안녕 수고 감사 부탁 견적 요청 문의 드립 드리 합니다 입니다 아래 품목 부품 선박 납품 납기 필요 까지 입항 예정
담당 구매 수량 번호 항구 항에 항으로 항까지 주세요 주시 바랍 가능 호선 에서 으로 이고 이며 그리고 및 많으 확인 당사 저희 해주 해 를 을 은 는 이 가 의
에 로 도 와 과""".split())
STOP = {
    "possible safety issue": r"\bleak|\bfire\b|smoke|blackout|explosion|injur|overpressure|누유|누출|화재|연기|폭발|부상",
    "not a parts request": r"\bcancel|complain|warranty|\bclaim\b|refund|wrong part|invoice|취소|클레임|환불|보증|오배송|계산서",
    "customer rules something out": r"\binstead of\b|\bnot nv|\bdo not (?:send|need)\b|replaces?\b|대신|말고|아니라",
}


@dataclass
class Reading:
    language: str = "en"
    imo: str | None = None
    vessel: str | None = None
    items: dict[str, int | None] = field(default_factory=dict)
    named_only: list[str] = field(default_factory=list)   # part mentioned without a number
    port: str | None = None
    needed_by: str | None = None
    stops: list[str] = field(default_factory=list)
    notes: dict[str, str] = field(default_factory=dict)   # field -> why it is unclear
    unknown: list[str] = field(default_factory=list)       # words nobody taught us


def latest_message(text: str) -> str:
    """Drop quoted history, so an old part number is not ordered again."""
    kept = []
    for line in unicodedata.normalize("NFKC", text).splitlines():
        if HISTORY.match(line):
            if not any(k.strip() for k in kept):   # a forwarded email starts with its header
                continue
            break
        if not line.lstrip().startswith(">"):
            kept.append(line)
    return "\n".join(kept)


def _date(y: int, m: int, d: int) -> date | None:
    try:
        return date(y, m, d)
    except ValueError:
        return None


def read_date(text: str, received: date) -> tuple[date | None, str | None]:
    """A date, or the reason there is none. Never guesses between day and month."""
    found: set[date] = set()

    def add(y, m, d):
        value = _date(int(y or received.year), int(m), int(d))
        if value and not y and value < received:     # "12 Jan" written in December
            value = _date(received.year + 1, int(m), int(d))
        if value:
            found.add(value)

    for y, m, d in re.findall(r"\b(20\d\d)[-./](\d{1,2})[-./](\d{1,2})\b", text):
        add(y, m, d)
    for y, m, d in re.findall(r"(?:(20\d\d)\s*년\s*)?(\d{1,2})\s*월\s*(\d{1,2})\s*일", text):
        add(y, m, d)
    for d, m, y in re.findall(r"\b(\d{1,2})(?:st|nd|rd|th)?[\s-]+([a-z]{3})[a-z]*\.?,?(?:[\s-]+(20\d\d))?\b", text, re.I):
        if m.lower() in MONTHS:
            add(y, MONTHS[m.lower()], d)
    for m, d, y in re.findall(r"\b([a-z]{3})[a-z]*\.?\s+(\d{1,2})(?:st|nd|rd|th)?(?!\d)(?:,?\s+(20\d\d))?", text, re.I):
        if m.lower() in MONTHS:
            add(y, MONTHS[m.lower()], d)
    for a, b, y in re.findall(r"(?<!\d)(\d{1,2})[./](\d{1,2})[./](20\d\d)\b", text):
        if int(a) > 12:
            add(y, b, a)
        elif int(b) > 12:
            add(y, a, b)
        elif a == b:
            add(y, a, b)
        else:
            return None, f"{a}/{b}/{y} could be two different dates"
    if len(found) > 1:
        return None, "more than one date: " + ", ".join(str(d) for d in sorted(found))
    if not found:
        return None, None
    value = found.pop()
    return (None, f"{value} is in the past") if value < received else (value, None)


def read_items(text: str) -> tuple[dict[str, int | None], str | None]:
    items: dict[str, int | None] = {}
    problem = None
    lines = text.splitlines()
    for index, line in enumerate(lines):
        numbers = [(m.start(), m.end(), f"NV-{m[1]}-{m[2]}") for m in PART.finditer(line)]
        for i, (start, end, number) in enumerate(numbers):
            after = line[end:numbers[i + 1][0] if i + 1 < len(numbers) else len(line)]
            before = line[numbers[i - 1][1] if i else 0:start]
            quantity = _quantity(after)
            if quantity is None and (i == 0 or items.get(numbers[i - 1][2]) is None):
                quantity = _quantity(before)
            if quantity is None and len(numbers) == 1 and index + 1 < len(lines) \
                    and not PART.search(lines[index + 1]):
                quantity = _quantity(lines[index + 1])
            if number in items and None not in (quantity, items[number]) and items[number] != quantity:
                problem = f"two quantities for {number}"
            items[number] = items.get(number) if quantity is None else quantity
    return items, problem


def _quantity(text: str) -> int | None:
    for pattern in QTY:
        if m := pattern.search(text):
            return int(m[1]) or None
    m = WORD_QTY.search(text)
    return WORDS[m[1].lower()] if m else None


def _mentions(text: str, words: list[str]) -> bool:
    return any(re.search(rf"(?<![a-z]){re.escape(w)}(?![a-z])", text, re.I) for w in words)


def unknown_words(text: str, records: Records) -> list[str]:
    """Words that are neither ordinary request language nor something we recognised."""
    known = [w for p in records.parts.values() for w in (p["name"], *p["aliases"])]
    known += [v["name"] for v in records.vessels.values()]
    known += [w for name, other in records.ports.items() for w in (name, *other)]
    known += [e["model"] for v in records.vessels.values() for e in v["equipment"]]
    for phrase in sorted(known, key=len, reverse=True):
        text = re.sub(re.escape(phrase), " ", text, flags=re.I)
    text = PART.sub(" ", text)
    text = re.sub(rf"\d+\s*{UNIT}(?![a-z])", " ", text, flags=re.I)
    names = {w.lower() for p in records.parts.values() for a in (p["name"], *p["aliases"]) for w in a.split()}
    names |= {w + "s" for w in names}
    unknown = []
    for word in re.findall(r"[^\W\d_]+", text):
        low = word.lower()
        if low in PLAIN or low in names or low in WORDS or low in MONTH_WORDS:
            continue
        if re.fullmatch(UNIT + r"|x|st|nd|rd|th|년|월|일|[가-힣]", low) or low in PARTICLES_KO \
                or low.startswith(PLAIN_KO):
            continue
        unknown.append(word)
    return list(dict.fromkeys(unknown))


def read(email: dict, records: Records) -> Reading:
    body = latest_message(email["body"])
    text = unicodedata.normalize("NFKC", email["subject"]) + "\n" + body
    out = Reading(language="ko" if len(re.findall("[가-힣]", body)) > 10 else "en")
    out.stops = [why for why, pattern in STOP.items() if re.search(pattern, text, re.I)]

    imos = set(IMO.findall(text))
    if len(imos) == 1:
        number = imos.pop()
        if imo_is_valid(number):
            out.imo = number
        else:
            out.notes["vessel"] = f"IMO {number} is not a valid number"
    elif imos:
        out.notes["vessel"] = "more than one IMO number"
    names = [v["name"] for v in records.vessels.values() if _mentions(text, [v["name"]])]
    if len(names) == 1:
        out.vessel = names[0]
    elif names:
        out.notes["vessel"] = "more than one vessel"

    out.items, problem = read_items(text)
    if problem:
        out.notes["items"] = problem
    if not out.items:
        out.named_only = [n for n, p in records.parts.items() if _mentions(text, [p["name"], *p["aliases"]])]

    ports = [p for p, other in records.ports.items() if _mentions(text, [p, *other])]
    if len(ports) == 1:
        out.port = ports[0]
    elif ports:
        out.notes["port"] = "more than one port: " + ", ".join(ports)

    when, why = read_date(text, date.fromisoformat(email["received"]))
    out.needed_by = str(when) if when else None
    if why:
        out.notes["needed_by"] = why
    out.unknown = unknown_words(text, records)
    return out

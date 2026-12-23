import json
import threading
from datetime import date
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path

import pytest

from quayside import cli
from quayside.adoption import adoption
from quayside.evaluate import evaluate
from quayside.extract import latest_message, read, read_date, read_items
from quayside.handover import process, teams_card
from quayside.ideas import Idea, funnel, triage
from quayside.llm import ask, merge
from quayside.records import Records, imo_is_valid
from quayside.value import value

EX = Path(__file__).parent.parent / "examples"
R = Records.load(EX / "records.json")
TODAY = date(2026, 12, 21)


def mail(body, subject="RFQ"):
    return {"id": "t", "subject": subject, "received": "2026-12-21", "body": body}


GOOD = "Please quote NV-7120-04 6 pcs for Evening Tern, Busan, 12 January 2027."


# -- the published numbers -----------------------------------------------------
@pytest.mark.parametrize("name,emails,correct,ready", [("round1", 18, 17, 5), ("round2", 24, 20, 5), ("final", 30, 25, 3)])
def test_readme_numbers(name, emails, correct, ready):
    r = evaluate(json.loads((EX / f"emails_{name}.json").read_text(encoding="utf-8")), R)
    assert (r["emails"], r["correct"], r["ready"], r["wrong_handovers"]) == (emails, correct, ready, [])


# -- decisions -------------------------------------------------------------------
def test_complete_email_is_ready():
    h = process(mail(GOOD), R)
    assert (h.decision, h.vessel, h.port, h.needed_by) == ("ready", "Evening Tern", "Busan", "2027-01-12")
    assert h.items == [{"part": "NV-7120-04", "name": "UV lamp", "quantity": 6, "equipment": ["BW250-0288"]}]


@pytest.mark.parametrize("change,reason", [
    (("Please quote", "Please do not deliver"), "not understood"),
    (("Please quote", "We already returned"), "not understood"),
    (("Evening Tern", "Nordlys Trader"), "does not fit"),
    (("Evening Tern", "Evening Tern IMO 2001137"), "does not belong"),
    (("NV-7120-04", "NV-9999-99"), "not in the catalogue"),
    (("6 pcs", "6 pcs, there is a leak,"), "safety"),
])
def test_anything_odd_goes_to_a_person(change, reason):
    h = process(mail(GOOD.replace(*change)), R)
    assert h.decision == "person" and reason in "; ".join(h.reasons)


@pytest.mark.parametrize("change,question", [
    (("6 pcs", ""), "quantity for NV-7120-04"), (("Busan, ", ""), "port"),
    (("12 January 2027", ""), "month written out"), (("12 January 2027", "03/02/2027"), "month written out"),
    (("for Evening Tern", ""), "IMO number"), (("Busan", "Busan or Ulsan"), "port"),
])
def test_missing_details_become_a_question(change, question):
    h = process(mail(GOOD.replace(*change)), R)
    assert h.decision == "ask" and question in h.draft_reply


def test_korean_email_gets_a_korean_question():
    h = process(mail("안녕하세요. Evening Tern NV-7120-04 견적 부탁드립니다."), R)
    assert h.decision == "ask" and "납품 항구" in h.draft_reply


def test_old_quoted_parts_are_not_ordered_again():
    body = GOOD + "\n\nOn Mon, 7 Dec 2026 Sales wrote:\n> NV-7120-11 99 pcs"
    assert [i["part"] for i in process(mail(body), R).items] == ["NV-7120-04"]
    assert latest_message("From: Chief\nhello\nFrom: old\nbye").strip() == "hello"


# -- reading ----------------------------------------------------------------------
@pytest.mark.parametrize("text,expect", [
    ("2027-01-12", "2027-01-12"), ("12 Jan", "2027-01-12"), ("Jan 12th, 2027", "2027-01-12"),
    ("1월 12일", "2027-01-12"), ("2027년 1월 12일", "2027-01-12"), ("28.01.2027", "2027-01-28"),
    ("01/28/2027", "2027-01-28"), ("03/02/2027", None), ("31 February 2027", None),
    ("1 Dec 2025", None), ("12 Jan or 14 Jan", None), ("soon", None)])
def test_dates_are_never_guessed(text, expect):
    value_, _ = read_date(text, TODAY)
    assert (str(value_) if value_ else None) == expect


@pytest.mark.parametrize("text,expect", [
    ("NV-7120-04 6 pcs", 6), ("6x NV-7120-04", 6), ("nv 7120 04, qty: 6", 6), ("NV-7120-04 x6", 6),
    ("six pcs NV-7120-04", 6), ("NV-7120-04 6개", 6), ("NV-7120-04", None), ("NV-7120-04 0 pcs", None),
    ("NV-7120-04 PO 4471", None)])
def test_quantities(text, expect):
    assert read_items(text)[0] == {"NV-7120-04": expect}


def test_imo_checksum():
    assert imo_is_valid("9074729") and not imo_is_valid("9074728") and not imo_is_valid("90747")


# -- the language model may help, but not invent -----------------------------------
def test_model_answers_must_be_in_the_email():
    email = mail("Please quote NV-7120-04 for Evening Tern, 12 January 2027.")
    reading = read(email, R)
    refused = merge(reading, {"port": "Busan", "needed_by": None, "vessel": None, "items": [
        {"part": "NV-7120-04", "quantity": 6, "quote": "Please quote NV-7120-04 for Evening Tern"}]}, email, R)
    assert reading.port is None and reading.items == {"NV-7120-04": None} and len(refused) == 2


def test_model_call_and_malformed_items():
    class Handler(BaseHTTPRequestHandler):
        def log_message(self, *a):
            pass

        def do_POST(self):
            self.rfile.read(int(self.headers["Content-Length"]))
            raw = json.dumps({"choices": [{"message": {"content": json.dumps(
                {"port": "PUSAN", "items": ["x", {"part": 1, "quote": None}]})}}]}).encode()
            self.send_response(200)
            self.send_header("Content-Length", str(len(raw)))
            self.end_headers()
            self.wfile.write(raw)

    server = HTTPServer(("127.0.0.1", 0), Handler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    email = mail("NV-7120-04 pusan")
    reading = read(email, R)
    reading.port = None
    merge(reading, ask(email, "m", f"http://127.0.0.1:{server.server_port}", "k"), email, R)
    server.shutdown()
    assert reading.port == "Busan"


# -- ideas, adoption, value ----------------------------------------------------------
def test_ideas_are_routed():
    routes = {t["idea"]: t["route"] for t in funnel(json.loads((EX / "ideas.json").read_text()))}
    assert list(routes.values()) == ["build now", "build now", "use the global one",
                                     "escalate to corporate", "legal first", "park", "stop"]
    base = dict(name="a", owner="b", minutes_saved=60, tasks_per_month=100, build_days=1)
    assert triage(Idea(**base, global_template="x", flags=["reads_emotions_at_work"]))["route"] == "stop"
    with pytest.raises(ValueError):
        Idea(**base, flags=["typo"])


def test_adoption_hides_small_teams_and_names_nobody():
    rows = [{"team": "A", "user": f"u{i}", "week": w, "uses": 1} for i in range(8) for w in range(1, 5)]
    rows += [{"team": "B", "user": "kim", "week": 4, "uses": 9}]
    a, b, c = adoption(rows, {"A": 10, "B": 3, "C": 20})
    assert (a["tried"], a["regular"]) == (0.8, 0.8) and b == {"team": "B", "people": 3, "hidden": True}
    assert c["tried"] == 0 and "sit with" in c["next_step"] and "kim" not in str((a, b, c))


def test_value_claims_nothing_for_emails_a_person_handles():
    person = process(mail("Hello"), R)
    assert value([person], 600, 12, 2, 3)["hours_per_month"] == 0
    assert value([process(mail(GOOD), R), person], 600, 12, 2, 3)["hours_per_month"] == 50


def test_teams_card_and_report(tmp_path, capsys, monkeypatch):
    card = teams_card(process(mail(GOOD), R))
    assert card["type"] == "AdaptiveCard" and card["actions"][0]["data"] == {"email": "t", "approve": True}
    monkeypatch.chdir(EX.parent)
    assert cli.main(["report", "--out", str(tmp_path / "r.html")]) == 0
    assert "0 of 30" in (tmp_path / "r.html").read_text()
    assert cli.main(["evaluate", "examples/emails_final.json"]) == 0


@pytest.mark.parametrize("extra", ["이상합니다.", "이거 가짜예요."])
def test_a_worrying_korean_word_is_not_passed_on(extra):
    email = mail("Dongbaek Star NV-3305-19 구동 벨트 3개 부탁드립니다.\n부산 2월 5일까지 납품 가능할까요?")
    assert process(email, R).decision == "ready"
    email["body"] += "\n" + extra
    assert process(email, R).decision == "person"

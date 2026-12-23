from __future__ import annotations

import argparse
import csv
import json
import os
import sys
from pathlib import Path

from .adoption import adoption
from .evaluate import evaluate
from .extract import read
from .handover import process, teams_card
from .ideas import funnel
from .llm import ask, merge
from .records import Records
from .report import page
from .value import value

ASSUME = {"emails_per_month": 600, "minutes_by_hand": 12, "minutes_to_approve": 2, "minutes_to_send_question": 3}


def _json(path):
    return json.loads(Path(path).read_text(encoding="utf-8"))


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="quayside")
    parser.add_argument("--records", default="examples/records.json")
    sub = parser.add_subparsers(dest="command", required=True)
    p = sub.add_parser("process", help="read emails and decide what happens to each")
    p.add_argument("emails")
    p.add_argument("--format", choices=["text", "json", "teams"], default="text")
    p.add_argument("--model", help="also ask this model for missing details (QUAYSIDE_API_KEY)")
    p.add_argument("--base-url", default="https://api.openai.com/v1")
    p = sub.add_parser("evaluate", help="score against labelled emails")
    p.add_argument("emails")
    p = sub.add_parser("ideas", help="sort AI ideas")
    p.add_argument("file")
    p = sub.add_parser("report", help="write the monthly page")
    p.add_argument("--emails", default="examples/emails_final.json")
    p.add_argument("--ideas", default="examples/ideas.json")
    p.add_argument("--usage", default="examples/usage.csv")
    p.add_argument("--teams", default="examples/teams.json")
    p.add_argument("--out", default="report.html")
    for name, default in ASSUME.items():
        p.add_argument("--" + name.replace("_", "-"), type=float, default=default)
    args = parser.parse_args(argv)
    records = Records.load(args.records)

    if args.command == "process":
        for email in _json(args.emails):
            reading = read(email, records)
            if args.model:
                answer = ask(email, args.model, args.base_url, os.environ.get("QUAYSIDE_API_KEY", ""))
                for refusal in merge(reading, answer, email, records):
                    print(f"{email['id']}: model answer refused, {refusal}", file=sys.stderr)
            h = process(email, records, reading)
            if args.format == "text":
                items = ", ".join(f"{i['quantity'] or '?'} x {i['part']}" for i in h.items)
                print(f"{h.email_id}  {h.decision:<7}" + (f"{h.vessel}: {items}, {h.port}, {h.needed_by}"
                      if h.decision == "ready" else "; ".join(h.reasons)))
            else:
                print(json.dumps(teams_card(h) if args.format == "teams" else h.as_dict(), ensure_ascii=False))
    elif args.command == "evaluate":
        r = evaluate(_json(args.emails), records)
        print(f"correct {r['correct']} of {r['emails']}; handed over {r['ready']} "
              f"(should be {r['should_be_ready']}); wrong handovers {len(r['wrong_handovers'])}")
        for id_, want, got, why in r["mistakes"]:
            print(f"  {id_}: expected {want}, got {got}" + (f" ({why})" if why else ""))
        return 1 if r["wrong_handovers"] else 0
    elif args.command == "ideas":
        for t in funnel(_json(args.file)):
            print(f"{t['route']:<22}{t['hours_per_year']:>6} h/year  {t['idea']}: {t['why']}")
            for line in t["ai_act"]:
                print(f"{'':<36}EU AI Act: {line}")
    elif args.command == "report":
        emails = _json(args.emails)
        assumptions = {k: getattr(args, k) for k in ASSUME}
        with open(args.usage, encoding="utf-8", newline="") as f:
            teams = adoption(list(csv.DictReader(f)), _json(args.teams))
        html = page(evaluate(emails, records), value([process(e, records) for e in emails], **assumptions),
                    funnel(_json(args.ideas)), teams, assumptions)
        Path(args.out).write_text(html, encoding="utf-8")
        print(f"written to {args.out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())

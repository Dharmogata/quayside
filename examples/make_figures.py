"""Draw the README figures from the example data. Standard library only, deterministic.

    python examples/make_figures.py          # writes docs/figures/*.svg and stats.json
"""

from __future__ import annotations

import csv
import json
import sys
from html import escape
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))

from quayside import extract  # noqa: E402
from quayside.adoption import adoption  # noqa: E402
from quayside.evaluate import correct  # noqa: E402
from quayside.handover import process  # noqa: E402
from quayside.records import Records  # noqa: E402
from quayside.value import value  # noqa: E402

OUT = ROOT / "docs" / "figures"
EX = ROOT / "examples"
SURFACE, INK, INK_2, GRID, AXIS = "#ffffff", "#191919", "#666666", "#e7e7e7", "#c2c2c2"
BLUE, ORANGE, CRITICAL = "#257de0", "#f47230", "#dc3c3d"
RAMP = ["#f4f8fd", "#d7e6f9", "#a9cbf2", "#6fa6e9", "#257de0", "#1a5bb0"]   # light to dark blue
FONT = 'system-ui, -apple-system, "Segoe UI", Roboto, sans-serif'
STEP = {"sit with the team": "sit with them, automate one disliked task",
        "people tried it and stopped": "ask why they stopped, before more training",
        "give them builder access": "give them builder access"}
DECISIONS = ["ready", "ask", "person"]
ASSUME = {"emails_per_month": 600, "minutes_by_hand": 12, "minutes_to_approve": 2, "minutes_to_send_question": 3}


def _f(x: float) -> str:
    return f"{x:.1f}".rstrip("0").rstrip(".")


def _text(x, y, s, size=12, fill=INK, anchor="start", weight=None) -> str:
    w = f' font-weight="{weight}"' if weight else ""
    return (f'<text x="{_f(x)}" y="{_f(y)}" font-size="{size}" fill="{fill}" '
            f'text-anchor="{anchor}"{w}>{escape(str(s))}</text>')


def _svg(width: int, height: int, label: str, body: list[str]) -> str:
    return "\n".join([
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" '
        f'viewBox="0 0 {width} {height}" role="img" aria-label="{escape(label)}" font-family=\'{FONT}\'>',
        f"<title>{escape(label)}</title>",
        f'<rect width="{width}" height="{height}" rx="8" fill="{SURFACE}"/>', *body, "</svg>", ""])


def _tip(title: str, mark: str) -> str:
    return f"<g><title>{escape(title)}</title>{mark}</g>"


# ---- data ------------------------------------------------------------------------------

def outcomes(emails: list[dict], records: Records, rule: bool = True) -> list[tuple[dict, object]]:
    """Each email with its handover. rule=False switches off 'unknown words go to a person'."""
    def run():
        return [(e, process({k: v for k, v in e.items() if k != "expect"}, records)) for e in emails]
    if rule:
        return run()
    with patch.object(extract, "unknown_words", lambda text, rec: []):
        return run()


def matrix(results) -> dict:
    cells = {(w, g): [] for w in DECISIONS for g in DECISIONS}
    wrong_details = []
    for e, h in results:
        cells[e["expect"]["decision"], h.decision].append(e["id"])
        if h.decision == "ready" == e["expect"]["decision"] and not correct(h, e["expect"]):
            wrong_details.append(e["id"])
    return {"cells": cells, "wrong_details": wrong_details,
            "correct": sum(correct(h, e["expect"]) for e, h in results), "emails": len(results)}


# ---- figure 1: the rule on and off ---------------------------------------------------------

def fig_decisions(on: dict, off: dict) -> str:
    cell, gap = 62, 2
    width, height = 820, 410
    body = [_text(24, 32, "Without the unknown-word rule, 10 of 30 new emails would ship as orders", 16,
                  weight="600"),
            _text(24, 52, "30 emails written after the rules were frozen. Rows: what a person said should "
                          "happen. Columns: what quayside decided.", 12, INK_2),
            _text(24, 68, "Red outline: passed on as a ready order when it was not one, the mistake that "
                          "ships a wrong part.", 12, INK_2)]
    peak = max(len(v) for m in (on, off) for v in m["cells"].values())
    for k, (title, m) in enumerate((("Final version", on), ("Same version, rule switched off", off))):
        x0, y0 = 150 + k * 340, 136
        wrong = sum(len(m["cells"][w, "ready"]) for w in ("ask", "person")) + len(m["wrong_details"])
        body.append(_text(x0, 96, title, 13, weight="600"))
        body.append(_text(x0, 114, f"{m['correct']} of {m['emails']} correct · {wrong} wrongly passed on",
                          12, CRITICAL if wrong else INK_2))
        for j, g in enumerate(DECISIONS):
            body.append(_text(x0 + j * (cell + gap) + cell / 2, y0 - 6, g, 12, INK_2, "middle"))
        for i, w in enumerate(DECISIONS):
            if k == 0:
                body.append(_text(x0 - 12, y0 + i * (cell + gap) + cell / 2 + 4, f"should be {w}", 12,
                                  INK_2, "end"))
            for j, g in enumerate(DECISIONS):
                ids = m["cells"][w, g]
                n = len(ids)
                x, y = x0 + j * (cell + gap), y0 + i * (cell + gap)
                shade = RAMP[0] if n == 0 else RAMP[min(len(RAMP) - 1, 1 + round(n / peak * (len(RAMP) - 2)))]
                bad = g == "ready" and (w != "ready" or set(ids) & set(m["wrong_details"])) and n
                stroke = f' stroke="{CRITICAL}" stroke-width="2.5"' if bad else ""
                tip = f"should be {w}, decided {g}: {n} email{'s' if n != 1 else ''}" + \
                      (f" ({', '.join(ids)})" if ids else "")
                rect = (f'<rect x="{x}" y="{y}" width="{cell}" height="{cell}" rx="4" fill="{shade}"{stroke}/>')
                ink = SURFACE if shade in RAMP[4:] else INK
                body.append(_tip(tip, rect + _text(x + cell / 2, y + cell / 2 + 6, n, 17, ink, "middle", "600")))
    body.append(_text(24, height - 34, "The rule's price: 5 of the 8 complete orders also go to a person "
                                        "(first matrix, top row), because of words such as \"Sirs\" or "
                                        "\"collect\".", 12, INK_2))
    body.append(_text(24, height - 16, "Each is listed with its decision, so the team can see what to "
                                        "teach it next.", 12, INK_2))
    return _svg(width, height, "Decision matrices for the final emails with and without the unknown-word rule",
                body)


# ---- figure 2: hours saved and the assumption behind them ----------------------------------------

def fig_value(results) -> tuple[str, dict]:
    handovers = [h for _, h in results]

    class Perfect:          # what a tool that always matched the labels would save
        def __init__(self, decision):
            self.decision = decision
    perfect = [Perfect(e["expect"]["decision"]) for e, _ in results]
    xs = list(range(4, 21))
    rest = {k: v for k, v in ASSUME.items() if k != "minutes_by_hand"}
    now = [value(handovers, minutes_by_hand=x, **rest)["hours_per_month"] for x in xs]
    best = [value(perfect, minutes_by_hand=x, **rest)["hours_per_month"] for x in xs]

    width, height = 820, 380
    x0, x1, y0, y1 = 70, 620, 112, 320
    top = 120
    X = lambda v: x0 + (v - xs[0]) / (xs[-1] - xs[0]) * (x1 - x0)
    Y = lambda v: y1 - v / top * (y1 - y0)
    body = [_text(24, 32, "Hours saved depend most on how long an email takes by hand, which was assumed, "
                          "not measured", 16, weight="600"),
            _text(24, 52, f"{ASSUME['emails_per_month']:g} emails a month; approving a ready one takes "
                          f"{ASSUME['minutes_to_approve']:g} min, sending a drafted question "
                          f"{ASSUME['minutes_to_send_question']:g} min; emails for a person save nothing.",
                  12, INK_2)]
    for v in range(0, top + 1, 20):
        body.append(f'<line x1="{x0}" y1="{_f(Y(v))}" x2="{x1}" y2="{_f(Y(v))}" stroke="{GRID}"/>')
        body.append(_text(x0 - 8, Y(v) + 4, v, 11, INK_2, "end"))
    body.append(_text(x0 - 8, y0 - 12, "hours a month", 11, INK_2, "start"))
    for v in (4, 8, 12, 16, 20):
        body.append(_text(X(v), y1 + 18, v, 11, INK_2, "middle"))
    body.append(_text((x0 + x1) / 2, y1 + 36, "minutes to handle one email by hand (assumed)", 11, INK_2,
                      "middle"))
    body.append(f'<line x1="{_f(X(12))}" y1="{y0}" x2="{_f(X(12))}" y2="{y1}" stroke="{AXIS}" '
                f'stroke-width="1.5" stroke-dasharray="4 4"/>')
    body.append(_text(X(12) + 6, y0 + 4, "README default: 12 min", 11, INK_2))
    for series, color, name in ((best, ORANGE, "if every email were decided as labelled"),
                                (now, BLUE, "final version, as it decides today")):
        pts = " ".join(f"{_f(X(x))},{_f(Y(v))}" for x, v in zip(xs, series))
        body.append(f'<polyline points="{pts}" fill="none" stroke="{color}" stroke-width="2" '
                    f'stroke-linejoin="round"/>')
        for x, v in zip(xs, series):
            body.append(_tip(f"{x} min by hand: {v:.0f} hours a month ({name})",
                             f'<circle cx="{_f(X(x))}" cy="{_f(Y(v))}" r="6" fill="transparent"/>'))
        i = xs.index(12)
        body.append(f'<circle cx="{_f(X(12))}" cy="{_f(Y(series[i]))}" r="4.5" fill="{color}" '
                    f'stroke="{SURFACE}" stroke-width="2"/>')
        body.append(_text(x1 + 10, Y(series[-1]) + 4, f"{series[-1]:.0f} h", 12, INK, weight="600"))
        body.append(_text(X(12) - 8, Y(series[i]) - 9, f"{series[i]:.0f} h", 12, INK, "end"))
    ly = 80
    for k, (color, name) in enumerate(((BLUE, "final version, as it decides today"),
                                       (ORANGE, "if every email were decided as labelled"))):
        lx = 70 + k * 300
        body.append(f'<line x1="{lx}" y1="{ly}" x2="{lx + 18}" y2="{ly}" stroke="{color}" stroke-width="2.5"/>')
        body.append(_text(lx + 24, ly + 4, name, 12, INK_2))
    i = xs.index(12)
    stats = {"hours_per_month_at_12_min": round(now[i], 1), "ceiling_at_12_min": round(best[i], 1),
             "range_4_to_20_min": [round(now[0], 1), round(now[-1], 1)]}
    return _svg(width, height, "Hours saved per month against the assumed manual handling time", body), stats


# ---- figure 3: adoption by team ------------------------------------------------------------------

def fig_adoption(teams: list[dict]) -> str:
    width = 820
    row, top = 46, 104
    height = top + len(teams) * row + 46
    x0, x1 = 170, 530
    X = lambda v: x0 + v * (x1 - x0)
    body = [_text(24, 32, "Adoption by team, last four weeks: one team tried it and stopped", 16, weight="600"),
            _text(24, 52, "Share of the team's headcount. Shown by team only; teams under five people are "
                          "hidden so nobody can be singled out.", 12, INK_2)]
    for k, (color, name) in enumerate(((BLUE, "tried it at least once"), (ORANGE, "used it in 3 of 4 weeks"))):
        lx = x0 + k * 200
        body.append(f'<rect x="{lx}" y="68" width="12" height="12" rx="2" fill="{color}"/>')
        body.append(_text(lx + 18, 78, name, 12, INK_2))
    for v in (0, 0.2, 0.4, 0.6, 0.8, 1):
        body.append(_text(X(v), top + len(teams) * row + 16, f"{v:.0%}", 11, INK_2, "middle"))
    body.append(_text(x1 + 40, top - 12, "Next step", 12, INK, weight="600"))
    body.append(_text(X(0.4) + 4, top + len(teams) * row + 32, "40%: below this, the next step changes",
                      11, INK_2))
    for i, t in enumerate(teams):
        y = top + i * row
        body.append(_text(x0 - 12, y + 16, t["team"], 12, INK, "end"))
        body.append(_text(x0 - 12, y + 31, f"{t['people']} people", 11, INK_2, "end"))
        if t["hidden"]:
            body.append(_text(x0 + 4, y + 22, "hidden: fewer than five people", 12, INK_2))
            continue
        for v in (0, 0.2, 0.4, 0.6, 0.8, 1):
            body.append(f'<line x1="{_f(X(v))}" y1="{y}" x2="{_f(X(v))}" y2="{y + row}" stroke="{GRID}"/>')
        body.append(f'<line x1="{_f(X(0.4))}" y1="{y}" x2="{_f(X(0.4))}" y2="{y + row}" '
                    f'stroke="{INK_2}" stroke-width="1.5" stroke-dasharray="4 4"/>')
        for k, (key, color) in enumerate((("tried", BLUE), ("regular", ORANGE))):
            v, by = t[key], y + 4 + k * 16
            w = max(X(v) - x0, 1)
            path = (f"M{x0},{by} h{_f(w - 4)} a4,4 0 0 1 4,4 v6 a4,4 0 0 1 -4,4 h{_f(-(w - 4))} Z"
                    if w > 4 else f"M{x0},{by} h{_f(w)} v14 h{_f(-w)} Z")
            body.append(_tip(f"{t['team']}: {key} {v:.0%}", f'<path d="{path}" fill="{color}"/>'))
            body.append(_text(X(v) + 6, by + 11, f"{v:.0%}", 11, INK))
        body.append(_text(x1 + 40, y + 22, next(v for k, v in STEP.items() if t["next_step"].startswith(k)), 12, INK))
    return _svg(width, height, "Adoption by team", body)


def main() -> int:
    records = Records.load(EX / "records.json")
    final = json.loads((EX / "emails_final.json").read_text(encoding="utf-8"))
    on, off = outcomes(final, records), outcomes(final, records, rule=False)
    m_on, m_off = matrix(on), matrix(off)
    value_svg, value_stats = fig_value(on)
    with (EX / "usage.csv").open(encoding="utf-8", newline="") as fh:
        teams = adoption(list(csv.DictReader(fh)), json.loads((EX / "teams.json").read_text(encoding="utf-8")))
    OUT.mkdir(parents=True, exist_ok=True)
    files = {"decisions.svg": fig_decisions(m_on, m_off), "value.svg": value_svg,
             "adoption.svg": fig_adoption(teams)}
    stats = {"final": {"correct": m_on["correct"], "cells": {f"{w}->{g}": len(v) for (w, g), v in m_on["cells"].items()}},
             "rule_off": {"correct": m_off["correct"],
                          "cells": {f"{w}->{g}": len(v) for (w, g), v in m_off["cells"].items()}},
             "value": value_stats,
             "adoption": [{k: (round(v, 3) if isinstance(v, float) else v) for k, v in t.items()} for t in teams]}
    files["stats.json"] = json.dumps(stats, indent=1, ensure_ascii=False) + "\n"
    for name, text in files.items():
        (OUT / name).write_text(text, encoding="utf-8", newline="\n")
        print(OUT / name)
    return 0


if __name__ == "__main__":
    sys.exit(main())

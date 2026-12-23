"""One page a manager can read in a minute."""

from __future__ import annotations

from html import escape

CSS = """body{font:16px/1.5 system-ui,sans-serif;color:#16242e;max-width:860px;margin:40px auto;padding:0 20px}
h1{font-size:28px;margin:0 0 4px}h2{font-size:19px;margin:36px 0 8px}p{margin:0 0 12px}.note{color:#52636f;font-size:14px}
.nums{display:grid;grid-template-columns:repeat(auto-fit,minmax(170px,1fr));gap:20px;margin:24px 0}
.nums b{display:block;font-size:32px;line-height:1.2;color:#0b4f6c}table{border-collapse:collapse;width:100%}
th,td{text-align:left;padding:8px 10px 8px 0;border-bottom:1px solid #d5dde2;vertical-align:top}
th{font-size:13px;color:#52636f;font-weight:600}td.n{text-align:right;font-variant-numeric:tabular-nums}.wrap{overflow-x:auto}"""


def _table(head: list[str], rows: list[list]) -> str:
    cells = "".join("<tr>" + "".join(f"<td>{escape(str(c))}</td>" for c in r) + "</tr>" for r in rows)
    return f"<div class=wrap><table><tr>{''.join(f'<th>{escape(h)}</th>' for h in head)}</tr>{cells}</table></div>"


def page(quality: dict, worth: dict, ideas: list[dict], teams: list[dict], assumptions: dict) -> str:
    wrong = len(quality["wrong_handovers"])
    figures = [(f"{worth['hours_per_month']:.0f} h", "saved per month, on the assumptions below"),
               (f"{wrong} of {quality['emails']}", "test emails wrongly passed on"),
               (f"{worth['ready'] + worth['ask']} of {worth['emails']}", "prepared for one-click approval")]
    said = ", ".join(f"{k.replace('_', ' ')} {v:g}" for k, v in assumptions.items())
    return f"""<!DOCTYPE html><html lang=en><meta charset=utf-8><meta name=viewport content="width=device-width">
<title>Business AI: monthly page</title><style>{CSS}</style>
<h1>Business AI: monthly page</h1><p class=note>Demonstration with fictional data.</p>
<div class=nums>{''.join(f'<div><b>{escape(a)}</b>{escape(b)}</div>' for a, b in figures)}</div>
<h2>Parts enquiries</h2><p>{worth['ready']} emails were ready to hand over, {worth['ask']} got a drafted question to the
customer, and {worth['person']} went to a person with the reason. Nothing is sent without approval.</p>
<p class=note>Assumptions: {escape(said)}. Emails that go to a person count as zero saving.</p>
<h2>Ideas</h2>{_table(['Idea', 'Next', 'Why', 'Hours a year', 'EU AI Act'],
    [[i['idea'], i['route'], i['why'], f"{i['hours_per_year']:,}", '; '.join(i['ai_act']) or 'No specific duty flagged'] for i in ideas])}
<h2>Adoption by team, last four weeks</h2>{_table(['Team', 'Tried it', 'Use it weekly', 'Next step'],
    [[t['team'], 'too small to show', '', ''] if t['hidden'] else
     [t['team'], f"{t['tried']:.0%}", f"{t['regular']:.0%}", t['next_step']] for t in teams])}
</html>"""

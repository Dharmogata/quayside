"""Who needs help and who should be given room, by team. Never by person."""

from __future__ import annotations

from collections import defaultdict

SMALLEST_TEAM = 5   # below this, a team figure would point at individuals


def adoption(rows: list[dict], headcount: dict[str, int], weeks: int = 4) -> list[dict]:
    """rows: {team, user, week, uses}. Looks at the last `weeks` weeks in the data."""
    last = max((int(r["week"]) for r in rows), default=0)
    active: dict[str, dict[str, set[int]]] = defaultdict(lambda: defaultdict(set))
    for r in rows:
        if int(r["uses"]) > 0 and last - weeks < int(r["week"]) <= last:
            active[r["team"]][r["user"]].add(int(r["week"]))
    out = []
    for team, people in sorted(headcount.items()):
        if people < SMALLEST_TEAM:
            out.append({"team": team, "people": people, "hidden": True})
            continue
        used = [len(w) for w in active[team].values()]
        regular = sum(n >= max(1, weeks * 3 // 4) for n in used) / people
        any_use = len(used) / people
        if any_use < 0.4:
            step = "sit with the team and automate one task they dislike"
        elif regular < 0.4:
            step = "people tried it and stopped: find out why before training more"
        else:
            step = "give them builder access and share what they make"
        out.append({"team": team, "people": people, "hidden": False,
                    "tried": any_use, "regular": regular, "next_step": step})
    return out

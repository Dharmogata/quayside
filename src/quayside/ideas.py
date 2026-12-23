"""The idea funnel: what to build now, what needs corporate, what to stop, and what legal must see."""

from __future__ import annotations

from dataclasses import dataclass, field

# Dates as amended by Regulation (EU) 2026/1744, in force since 27 July 2026.
# This sorts ideas for a conversation with legal. It is not legal advice.
AI_ACT = [
    ("reads_emotions_at_work", "prohibited",
     "Emotion recognition at work is banned except for medical or safety reasons (Art. 5)"),
    ("decides_about_staff", "high-risk",
     "Hiring, evaluating, monitoring or allocating work by personal traits (Annex III, point 4): "
     "duties from 2 December 2027"),
    ("safety_part_of_product", "high-risk",
     "Safety component of a regulated product (Annex I): duties from 2 August 2028"),
    ("talks_to_outsiders", "transparency",
     "People must be told they are dealing with AI (Art. 50), since 2 August 2026"),
]


@dataclass
class Idea:
    name: str
    owner: str
    minutes_saved: float                 # per task
    tasks_per_month: float
    build_days: float
    global_template: str = ""            # an approved group solution that already does this
    needs_erp_write: bool = False
    personal_data: bool = False
    flags: list[str] = field(default_factory=list)   # keys of AI_ACT

    def __post_init__(self):
        unknown = set(self.flags) - {f for f, _, _ in AI_ACT}
        if unknown:
            raise ValueError(f"{self.name}: unknown flags {sorted(unknown)}")
        if min(self.minutes_saved, self.tasks_per_month) < 0 or self.build_days <= 0:
            raise ValueError(f"{self.name}: savings cannot be negative and build_days must be positive")

    @property
    def hours_per_year(self) -> float:
        return self.minutes_saved * self.tasks_per_month * 12 / 60

    @property
    def payback_weeks(self) -> float | None:
        weekly = self.hours_per_year / 52
        return self.build_days * 8 / weekly if weekly else None


def triage(idea: Idea) -> dict:
    act = [(level, why) for flag, level, why in AI_ACT if flag in idea.flags]
    levels = {level for level, _ in act}
    if "prohibited" in levels:
        route, why = "stop", "looks prohibited under the EU AI Act"
    elif "high-risk" in levels:
        route, why = "legal first", "may be a high-risk use: no prototype on real data before review"
    elif idea.global_template:
        route, why = "use the global one", f"{idea.global_template} already does this"
    elif idea.needs_erp_write or idea.personal_data:
        needs = [n for n, on in (("writes to ERP", idea.needs_erp_write),
                                 ("uses personal data", idea.personal_data)) if on]
        route, why = "escalate to corporate", " and ".join(needs)
    elif idea.payback_weeks is None or idea.payback_weeks > 52:
        route, why = "park", "takes more than a year to pay back"
    else:
        route, why = "build now", f"pays back in {idea.payback_weeks:.0f} weeks"
    return {"idea": idea.name, "owner": idea.owner, "route": route, "why": why,
            "hours_per_year": round(idea.hours_per_year), "ai_act": [w for _, w in act]}


ORDER = ["build now", "use the global one", "escalate to corporate", "legal first", "park", "stop"]


def funnel(rows: list[dict]) -> list[dict]:
    return sorted((triage(Idea(**r)) for r in rows),
                  key=lambda t: (ORDER.index(t["route"]), -t["hours_per_year"]))

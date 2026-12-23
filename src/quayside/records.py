"""What the company already knows: parts, vessels and ports."""

from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path


def imo_is_valid(number: str) -> bool:
    """An IMO number's last digit is a checksum of the first six."""
    return (len(number) == 7 and number.isdigit()
            and sum(int(d) * w for d, w in zip(number, range(7, 1, -1))) % 10 == int(number[6]))


@dataclass(frozen=True)
class Records:
    parts: dict[str, dict]        # number -> {name, aliases, fits: [model]}
    vessels: dict[str, dict]      # imo -> {name, equipment: [{model, serial}]}
    ports: dict[str, list[str]]   # name -> other spellings

    @classmethod
    def load(cls, path: str | Path) -> "Records":
        return cls(**json.loads(Path(path).read_text(encoding="utf-8")))

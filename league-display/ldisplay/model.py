"""Plain data classes passed from the data sources to the renderer."""
from __future__ import annotations

from dataclasses import dataclass, field


@dataclass
class Column:
    header: str
    weight: float                 # relative width
    align: str = "right"          # "left" or "right"
    bold: bool = False


@dataclass
class Row:
    cells: list[str]
    name: str = ""                # used to match favourite teams
    pos: int | None = None        # 1-based position, used for zone bars
    extra: dict = field(default_factory=dict)   # e.g. goals scored, for tie-breaks


@dataclass
class Zone:
    start: int                    # first position in the zone (inclusive)
    end: int                      # last position in the zone (inclusive)
    label: str
    shade: int                    # 0 (black) .. 255 (white) bar colour


@dataclass
class Block:
    """One table. A page is made of one or more blocks."""
    columns: list[Column]
    rows: list[Row]
    title: str | None = None
    zones: list[Zone] = field(default_factory=list)
    note: str = ""               # shown instead of rows when there is nothing to list


@dataclass
class Page:
    id: str
    title: str
    layout: str                   # "single" | "grid" | "pair"
    blocks: list[Block]
    subtitle: str = ""
    updated: str = ""             # human readable timestamp for the footer
    live: list[str] = field(default_factory=list)   # e.g. "Fulham 1\u20130 Brentford"


@dataclass
class LiveMatch:
    """A match currently in play, as reported by a live-score feed."""
    home: str
    away: str
    hs: int | None
    as_: int | None
    clock: str = ""
    home_names: tuple = ()        # alternative spellings used for matching
    away_names: tuple = ()

    def label(self) -> str:
        score = f"{self.hs}\u2013{self.as_}" if self.hs is not None and self.as_ is not None else "v"
        base = f"{self.home} {score} {self.away}"
        return f"{base} {self.clock}".strip()

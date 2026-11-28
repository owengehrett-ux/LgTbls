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


@dataclass
class Page:
    id: str
    title: str
    layout: str                   # "single" | "grid" | "pair"
    blocks: list[Block]
    subtitle: str = ""
    updated: str = ""             # human readable timestamp for the footer

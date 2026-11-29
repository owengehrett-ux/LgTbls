"""Apply in-play scores to an official league table to get a provisional table.

Safety rules (a wrong table is worse than a stale one):
  * both teams must be matched to a table row, else that match is skipped;
  * if the official table already seems to include the live matches (the live teams
    have played more games than everyone else), nothing is applied, which avoids
    counting a match twice.
"""
from __future__ import annotations

import difflib
import re
import statistics
from dataclasses import dataclass, field

from .model import Block, Column, LiveMatch, Row

_DROP = {"fc", "afc", "cf", "the"}
# ESPN spelling -> football-data.org spelling (after normalising)
ALIASES = {
    "manchester city": "man city",
    "manchester united": "man united",
    "tottenham hotspur": "spurs",
    "tottenham": "spurs",
    "wolves": "wolverhampton",
    "brighton and hove albion": "brighton hove",
}


def norm(name: str) -> str:
    s = re.sub(r"[^a-z0-9 ]", " ", name.lower().replace("&", " and "))
    return " ".join(t for t in s.split() if t not in _DROP)


def canon(name: str) -> str:
    n = norm(name)
    return ALIASES.get(n, n)


def find_row(candidates: tuple | list, rows: list[Row]) -> int | None:
    cands = [canon(c) for c in candidates if c]
    names = [canon(r.name) for r in rows]
    for c in cands:                                   # 1. exact
        if c in names:
            return names.index(c)
    for c in cands:                                   # 2. one name's words contain the other's
        ct = set(c.split())
        for i, n in enumerate(names):
            nt = set(n.split())
            if ct and nt and (ct <= nt or nt <= ct) and min(len(c), len(n)) >= 4:
                return i
    for c in cands:                                   # 3. close spelling
        m = difflib.get_close_matches(c, names, n=1, cutoff=0.85)
        if m:
            return names.index(m[0])
    return None


@dataclass
class Result:
    block: Block
    applied: int = 0
    notes: list[str] = field(default_factory=list)


def _int(s: str) -> int:
    return int(s.replace("+", "").replace("\u2212", "-"))


def apply(block: Block, matches: list[LiveMatch]) -> Result:
    rows = block.rows
    res = Result(block)
    located = []
    for m in matches:
        hi = find_row((m.home, *m.home_names), rows)
        ai = find_row((m.away, *m.away_names), rows)
        if hi is None or ai is None or hi == ai:
            res.notes.append(f"could not match teams for: {m.label()}")
            continue
        if m.hs is None or m.as_ is None:
            res.notes.append(f"no score yet for: {m.label()}")
            continue
        located.append((m, hi, ai))
    if not located:
        return res

    live_idx = {i for _, hi, ai in located for i in (hi, ai)}
    others = [_int(r.cells[2]) for i, r in enumerate(rows) if i not in live_idx]
    if others:
        modal = statistics.multimode(others)[0]
        if all(_int(rows[i].cells[2]) > modal for i in live_idx):
            res.notes.append("official table already seems to include the live matches; "
                             "provisional table skipped")
            return res

    t = [dict(name=r.name, orig=r.pos or i + 1, p=_int(r.cells[2]), w=_int(r.cells[3]),
              d=_int(r.cells[4]), l=_int(r.cells[5]), gd=_int(r.cells[6]),
              pts=_int(r.cells[7]), gf=int(r.extra.get("gf", 0)), playing=False)
         for i, r in enumerate(rows)]
    for m, hi, ai in located:
        for idx, gf, ga in ((hi, m.hs, m.as_), (ai, m.as_, m.hs)):
            x = t[idx]
            x["p"] += 1
            x["gf"] += gf
            x["gd"] += gf - ga
            x["playing"] = True
            if gf > ga:
                x["w"] += 1
                x["pts"] += 3
            elif gf == ga:
                x["d"] += 1
                x["pts"] += 1
            else:
                x["l"] += 1
        res.applied += 1

    t.sort(key=lambda x: (-x["pts"], -x["gd"], -x["gf"], x["orig"]))
    new_rows = []
    for pos, x in enumerate(t, 1):
        delta = x["orig"] - pos
        move = f"\u25b2{delta}" if delta > 0 else (f"\u25bc{-delta}" if delta < 0 else "")
        gd = f"{x['gd']:+d}" if x["gd"] else "0"
        label = x["name"] + (" \u25cf" if x["playing"] else "")
        new_rows.append(Row(
            cells=[str(pos), label, move, str(x["p"]), str(x["w"]), str(x["d"]), str(x["l"]),
                   gd, str(x["pts"])],
            name=x["name"], pos=pos, extra={"gf": x["gf"]}))
    cols = block.columns[:2] + [Column("", 0.10)] + block.columns[2:]
    res.block = Block(columns=cols, rows=new_rows, title=block.title, zones=block.zones)
    return res


def mark_playing(block: Block, matches: list[LiveMatch]) -> int:
    """Put a dot after the teams that are in a live match. Numbers are NOT changed: the
    official feed already counts matches in play, so adding them again would double-count."""
    n = 0
    for m in matches:
        for names in ((m.home, *m.home_names), (m.away, *m.away_names)):
            i = find_row(names, block.rows)
            if i is not None and not block.rows[i].cells[1].endswith("\u25cf"):
                block.rows[i].cells[1] += " \u25cf"
                n += 1
    return n

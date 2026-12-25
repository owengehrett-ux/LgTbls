"""Fetch standings from free APIs and turn them into Blocks.

Each source is split into fetch_*() (network) and parse_*() (pure function on the
JSON) so the parsers can be tested without network access.

football-data.org  - official, needs a free API key (env FOOTBALL_DATA_TOKEN)
ESPN               - unofficial, no key, can change without notice
Jolpica            - community Ergast successor for Formula 1, no key
"""
from __future__ import annotations

import datetime as dt
import re
import time
from typing import Any

import requests

from .model import Block, Column, LiveMatch, Row, Zone

TIMEOUT = 20
UA = {"User-Agent": "league-table-display/1.0 (personal e-ink display)"}


class SourceError(RuntimeError):
    pass


def _get_json(url: str, headers: dict | None = None, params: dict | None = None,
              retries: int = 2) -> Any:
    last: Exception | None = None
    for attempt in range(retries + 1):
        try:
            r = requests.get(url, headers={**UA, **(headers or {})}, params=params,
                             timeout=TIMEOUT)
            if r.status_code == 404:
                raise SourceError(f"{url}: 404 not found")
            if r.status_code == 429:               # rate limited: back off and retry
                time.sleep(8 * (attempt + 1))
                continue
            r.raise_for_status()
            return r.json()
        except (requests.RequestException, ValueError) as exc:
            last = exc
            time.sleep(2 * (attempt + 1))
    raise SourceError(f"{url}: {last}")


def _num(x: Any) -> str:
    """Format a number without a trailing .0 (F1 has half points)."""
    try:
        f = float(x)
    except (TypeError, ValueError):
        return str(x)
    return str(int(f)) if f == int(f) else str(f)


# --------------------------------------------------------------------------
# Football (football-data.org v4)
# --------------------------------------------------------------------------
FOOTBALL_COLUMNS = [
    Column("#", 0.07), Column("Team", 0.37, "left"),
    Column("P", 0.08), Column("W", 0.08), Column("D", 0.08), Column("L", 0.08),
    Column("GD", 0.10), Column("Pts", 0.12, bold=True),
]


def fetch_football(code: str, token: str) -> tuple[Block, str]:
    if not token:
        raise SourceError("FOOTBALL_DATA_TOKEN is not set")
    data = _get_json(f"https://api.football-data.org/v4/competitions/{code}/standings",
                     headers={"X-Auth-Token": token})
    return parse_football(data)


def parse_football(data: dict, zones: list[Zone] | None = None) -> tuple[Block, str]:
    standings = data.get("standings") or []
    total = next((s for s in standings if s.get("type") == "TOTAL"),
                 standings[0] if standings else None)
    if not total or not total.get("table"):
        raise SourceError("football-data: no standings table in response")
    rows = []
    for e in total["table"]:
        team = e.get("team", {})
        name = team.get("shortName") or team.get("name") or "?"
        gd = e.get("goalDifference", 0)
        rows.append(Row(
            cells=[str(e["position"]), name, str(e.get("playedGames", 0)),
                   str(e.get("won", 0)), str(e.get("draw", 0)), str(e.get("lost", 0)),
                   f"{gd:+d}" if gd else "0", str(e.get("points", 0))],
            name=name, pos=e["position"], extra={"gf": e.get("goalsFor", 0)}))
    season = data.get("season") or {}
    sub = ""
    try:
        y0 = season["startDate"][:4]
        y1 = season["endDate"][2:4]
        sub = f"{y0}/{y1}"
    except (KeyError, TypeError):
        pass
    if season.get("currentMatchday"):
        sub += f"  \u00b7  Matchday {season['currentMatchday']}"
    return Block(columns=FOOTBALL_COLUMNS, rows=rows, zones=zones or []), sub.strip()


# --------------------------------------------------------------------------
# ESPN (unofficial) - NBA / MLB divisions and college basketball AP poll
# --------------------------------------------------------------------------
ESPN_STANDINGS = "https://site.web.api.espn.com/apis/v2/sports/{sport}/standings"
ESPN_RANKINGS = "https://site.api.espn.com/apis/site/v2/sports/{sport}/rankings"

DIVISION_COLUMNS = [
    Column("Team", 0.42, "left"), Column("W", 0.14), Column("L", 0.14),
    Column("Pct", 0.16), Column("GB", 0.14),
]


NFL_COLUMNS = [
    Column("Team", 0.36, "left"), Column("W", 0.12), Column("L", 0.12),
    Column("T", 0.10), Column("Pct", 0.16), Column("Diff", 0.14),
]


def fetch_espn_divisions(sport: str) -> tuple[list[Block], str]:
    data = _get_json(ESPN_STANDINGS.format(sport=sport),
                     params={"level": 3, "sort": "winpercent:desc"})
    return parse_espn_divisions(data, nfl=sport.startswith("football/"))


def _stat(entry: dict, name: str, default: str = "-") -> str:
    for s in entry.get("stats", []):
        if s.get("name") == name:
            return str(s.get("displayValue", s.get("value", default)))
    return default


def _stat_value(entry: dict, name: str) -> float:
    for s in entry.get("stats", []):
        if s.get("name") == name:
            try:
                return float(s.get("value", 0))
            except (TypeError, ValueError):
                return 0.0
    return 0.0


def _walk(node: dict, parents: tuple[str, ...] = ()):
    """Yield (names_of_ancestors, node) for every node holding standings entries."""
    if (node.get("standings") or {}).get("entries"):
        yield parents, node
    for child in node.get("children", []) or []:
        yield from _walk(child, parents + (node.get("name", ""),))


def _division_title(parents: tuple[str, ...], name: str) -> str:
    short = name.replace(" Division", "").strip()
    conf = ""
    for p in parents:
        if "Eastern" in p:
            conf = "East"
        elif "Western" in p:
            conf = "West"
    return f"{conf} \u00b7 {short}" if conf else short


def _first_stat(entry: dict, names: tuple[str, ...], default: str = "-") -> str:
    for n in names:
        v = _stat(entry, n, "")
        if v not in ("", None):
            return v
    return default


def _diff_value(entry: dict) -> float:
    return max((_stat_value(entry, n) for n in ("pointDifferential", "differential")), key=abs,
               default=0.0)


def parse_espn_divisions(data: dict, nfl: bool = False) -> tuple[list[Block], str]:
    blocks: list[Block] = []
    for parents, node in _walk(data):
        entries = node["standings"]["entries"]
        if nfl:                                   # ties count half; points difference breaks ties
            entries = sorted(entries, key=lambda e: (-_stat_value(e, "winPercent"),
                                                     -_diff_value(e)))
        else:
            entries = sorted(entries, key=lambda e: (-_stat_value(e, "winPercent"),
                                                     -_stat_value(e, "wins")))
        rows = []
        for i, e in enumerate(entries, 1):
            t = e.get("team", {})
            name = t.get("shortDisplayName") or t.get("displayName") or "?"
            if nfl:
                cells = [name, _stat(e, "wins", "0"), _stat(e, "losses", "0"),
                         _stat(e, "ties", "0"), _stat(e, "winPercent"),
                         _first_stat(e, ("pointDifferential", "differential"))]
            else:
                cells = [name, _stat(e, "wins", "0"), _stat(e, "losses", "0"),
                         _stat(e, "winPercent"), _stat(e, "gamesBehind")]
            rows.append(Row(cells=cells, name=name, pos=i))
        blocks.append(Block(columns=NFL_COLUMNS if nfl else DIVISION_COLUMNS, rows=rows,
                            title=_division_title(parents, node.get("name", ""))))
    if not blocks:
        raise SourceError("ESPN: no division standings found (API shape may have changed)")
    return blocks, ""


RANK_COLUMNS = [
    Column("#", 0.08), Column("Team", 0.52, "left"),
    Column("Record", 0.22), Column("Move", 0.18),
]


def fetch_espn_rankings(sport: str) -> tuple[Block, str]:
    return parse_espn_rankings(_get_json(ESPN_RANKINGS.format(sport=sport)))


def parse_espn_rankings(data: dict) -> tuple[Block, str]:
    polls = data.get("rankings") or []
    poll = next((p for p in polls if "AP" in (p.get("name", "") + p.get("shortName", ""))),
                polls[0] if polls else None)
    if not poll or not poll.get("ranks"):
        raise SourceError("ESPN: no poll found (API shape may have changed)")
    rows = []
    for r in poll["ranks"][:25]:
        t = r.get("team", {})
        name = t.get("location") or t.get("nickname") or t.get("name") or "?"
        cur, prev = r.get("current"), r.get("previous")
        if not prev:
            move = "NEW" if prev == 0 else "-"
        elif prev > cur:
            move = f"\u25b2 {prev - cur}"
        elif prev < cur:
            move = f"\u25bc {cur - prev}"
        else:
            move = "-"
        rows.append(Row(
            cells=[str(cur), name, (r.get("recordSummary") or
                                    (r.get("record") or {}).get("summary", "")), move],
            name=name, pos=cur))
    label = poll.get("headline") or poll.get("name") or ""
    m = re.search(r"(Week \d+|Preseason|Final)", label)
    sub = m.group(1) if m else "AP Poll"
    return Block(columns=RANK_COLUMNS, rows=rows), sub


# --------------------------------------------------------------------------
# Formula 1 (Jolpica, Ergast-compatible)
# --------------------------------------------------------------------------
JOLPICA = "https://api.jolpi.ca/ergast/f1"

DRIVER_COLUMNS = [Column("#", 0.10), Column("Driver", 0.62, "left"), Column("Pts", 0.28, bold=True)]
TEAM_COLUMNS = [Column("#", 0.10), Column("Team", 0.62, "left"), Column("Pts", 0.28, bold=True)]


def fetch_f1(year: int | None = None) -> tuple[list[Block], str]:
    for season in ([year] if year else ["current"]):
        d = _get_json(f"{JOLPICA}/{season}/driverStandings.json")
        c = _get_json(f"{JOLPICA}/{season}/constructorStandings.json")
        lists = d["MRData"]["StandingsTable"]["StandingsLists"]
        if lists:
            return parse_f1(d, c)
    # Early in a new season "current" can be empty: fall back to last year
    import datetime as _dt
    prev = _dt.date.today().year - 1
    d = _get_json(f"{JOLPICA}/{prev}/driverStandings.json")
    c = _get_json(f"{JOLPICA}/{prev}/constructorStandings.json")
    return parse_f1(d, c)


def parse_f1(drivers: dict, constructors: dict) -> tuple[list[Block], str]:
    dl = drivers["MRData"]["StandingsTable"]["StandingsLists"]
    cl = constructors["MRData"]["StandingsTable"]["StandingsLists"]
    if not dl or not cl:
        raise SourceError("Jolpica: empty standings")
    d_rows = []
    for e in dl[0]["DriverStandings"]:
        drv = e["Driver"]
        full = f"{drv.get('givenName', '')[:1]}. {drv.get('familyName', '')}".strip()
        d_rows.append(Row(cells=[str(e.get("position", e.get("positionText", ""))), full,
                                 _num(e["points"])], name=full, pos=int(e.get("position", 0) or 0)))
    c_rows = []
    for e in cl[0]["ConstructorStandings"]:
        name = e["Constructor"]["name"]
        c_rows.append(Row(cells=[str(e.get("position", "")), name,
                                 _num(e["points"])], name=name, pos=int(e.get("position", 0) or 0)))
    sub = f"{dl[0].get('season', '')} season  \u00b7  after round {dl[0].get('round', '?')}"
    return [Block(columns=DRIVER_COLUMNS, rows=d_rows, title="Drivers"),
            Block(columns=TEAM_COLUMNS, rows=c_rows, title="Constructors")], sub


# --------------------------------------------------------------------------
# Live football matches (best effort: the free tier's scores are delayed)
# --------------------------------------------------------------------------
IN_PLAY = ("IN_PLAY", "PAUSED", "LIVE")


def fetch_live_football(code: str, token: str) -> list[str]:
    if not token:
        return []
    today = dt.date.today()
    data = _get_json(
        f"https://api.football-data.org/v4/competitions/{code}/matches",
        headers={"X-Auth-Token": token},
        params={"dateFrom": (today - dt.timedelta(days=1)).isoformat(),
                "dateTo": (today + dt.timedelta(days=1)).isoformat()})
    return parse_live_football(data)


def parse_live_football(data: dict) -> list[str]:
    """Return labels like 'Fulham 1\u20130 Brentford' for matches in play."""
    out = []
    for m in data.get("matches", []):
        if m.get("status") not in IN_PLAY:
            continue
        home = (m.get("homeTeam") or {}).get("shortName") or (m.get("homeTeam") or {}).get("name") or "?"
        away = (m.get("awayTeam") or {}).get("shortName") or (m.get("awayTeam") or {}).get("name") or "?"
        ft = (m.get("score") or {}).get("fullTime") or {}
        if ft.get("home") is not None and ft.get("away") is not None:
            out.append(f"{home} {ft['home']}\u2013{ft['away']} {away}")
        else:
            out.append(f"{home} v {away}")
    return out


# --------------------------------------------------------------------------
# ESPN live football scoreboard (unofficial) - used for live scores
# --------------------------------------------------------------------------
ESPN_SOCCER_SCOREBOARD = "https://site.api.espn.com/apis/site/v2/sports/soccer/{league}/scoreboard"


def fetch_espn_live_football(league: str = "eng.1") -> list[LiveMatch]:
    return parse_espn_live_football(_get_json(ESPN_SOCCER_SCOREBOARD.format(league=league)))


def parse_espn_live_football(data: dict) -> list[LiveMatch]:
    out: list[LiveMatch] = []
    for ev in data.get("events", []) or []:
        comps = ev.get("competitions") or []
        if not comps:
            continue
        comp = comps[0]
        status = comp.get("status") or ev.get("status") or {}
        stype = status.get("type") or {}
        if stype.get("state") != "in":               # "pre" = not started, "post" = finished
            continue
        home = next((c for c in comp.get("competitors", []) if c.get("homeAway") == "home"), None)
        away = next((c for c in comp.get("competitors", []) if c.get("homeAway") == "away"), None)
        if not home or not away:
            continue

        def score(c: dict) -> int | None:
            try:
                return int(c.get("score"))
            except (TypeError, ValueError):
                return None

        def names(c: dict) -> tuple:
            t = c.get("team") or {}
            return tuple(n for n in (t.get("displayName"), t.get("shortDisplayName"),
                                     t.get("location")) if n)

        clock = "HT" if stype.get("name") == "STATUS_HALFTIME" else (status.get("displayClock") or "")
        hn, an = names(home), names(away)
        sh = (home.get("team") or {}).get("shortDisplayName") or (hn[0] if hn else "?")
        sa = (away.get("team") or {}).get("shortDisplayName") or (an[0] if an else "?")
        out.append(LiveMatch(sh, sa, score(home), score(away), clock, hn, an))
    return out

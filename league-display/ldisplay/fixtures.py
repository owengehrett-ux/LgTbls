"""Recent results and upcoming fixtures for your teams, plus the F1 calendar.

Football  - ESPN scoreboard, one request per competition (league + cups + Europe),
            then filtered to your teams. football-data.org's free tier has no cups.
US teams  - ESPN team schedule (NBA / college basketball / MLB). Teams are found by
            name, so no ESPN ids are needed in the config.
F1        - Jolpica (Ergast-compatible): last race result and the next races.

As elsewhere: fetch_*() does network, parse/select helpers are pure and tested offline.
All ESPN endpoints are unofficial and can change without notice.
"""
from __future__ import annotations

import datetime as dt
from dataclasses import dataclass
from typing import Callable

from . import sources
from .model import Block, Column, Row
from .provisional import canon
from .sources import JOLPICA, SourceError, _get_json

ESPN_SITE = "https://site.api.espn.com/apis/site/v2/sports"
UTC = dt.timezone.utc
DASH = "–"

FIXTURE_COLUMNS = [
    Column("Date", 0.24, "left"), Column("Comp", 0.14, "left"),
    Column("Opponent", 0.38, "left", bold=True), Column("Result", 0.24, bold=True),
]
RACE_COLUMNS = [Column("#", 0.09), Column("Driver", 0.44, "left"),
                Column("Team", 0.33, "left"), Column("Pts", 0.14, bold=True)]
CALENDAR_COLUMNS = [Column("Date", 0.26, "left"), Column("Grand Prix", 0.52, "left", bold=True),
                    Column("Time", 0.22)]

_OFF = ("STATUS_POSTPONED", "STATUS_CANCELED", "STATUS_CANCELLED", "STATUS_SUSPENDED",
        "STATUS_ABANDONED")


@dataclass
class Match:
    when: dt.datetime                 # timezone-aware
    comp: str
    opp: str
    venue: str                        # "H", "A" or "N" (neutral)
    state: str                        # "pre" | "in" | "post"
    completed: bool
    mine: int | None
    theirs: int | None
    shootout_win: bool | None = None  # level after extra time: who won on penalties
    clock: str = ""
    off: bool = False                 # postponed / cancelled


# --------------------------------------------------------------------------
# ESPN event parsing (shared by the football scoreboard and team schedules)
# --------------------------------------------------------------------------
def _score(side: dict) -> int | None:
    v = side.get("score")
    if isinstance(v, dict):                      # team-schedule shape: {"value": 2.0, ...}
        v = v.get("value", v.get("displayValue"))
    try:
        return int(float(v))
    except (TypeError, ValueError):
        return None


def _team_label(team: dict) -> str:
    return (team.get("shortDisplayName") or team.get("displayName")
            or team.get("location") or team.get("name") or "?")


def parse_event(ev: dict, is_mine: Callable[[dict], bool], comp: str) -> Match | None:
    comps = ev.get("competitions") or []
    if not comps:
        return None
    c = comps[0]
    sides = c.get("competitors") or []
    me = next((s for s in sides if is_mine(s)), None)
    opp = next((s for s in sides if s is not me), None)
    if me is None or opp is None:
        return None
    raw = ev.get("date") or c.get("date")
    try:
        when = dt.datetime.fromisoformat(str(raw).replace("Z", "+00:00"))
    except ValueError:
        return None
    if when.tzinfo is None:
        when = when.replace(tzinfo=UTC)
    status = c.get("status") or ev.get("status") or {}
    st = status.get("type") or {}
    state = st.get("state") or "pre"
    completed = bool(st.get("completed")) or state == "post"
    venue = "N" if c.get("neutralSite") else ("H" if me.get("homeAway") == "home" else "A")
    clock = "HT" if st.get("name") == "STATUS_HALFTIME" else (
        status.get("displayClock") or "" if state == "in" else "")
    mine, theirs = _score(me), _score(opp)
    shootout = None
    if completed and mine is not None and mine == theirs:
        if me.get("winner") is True:
            shootout = True
        elif opp.get("winner") is True:
            shootout = False
    off = st.get("name") in _OFF or str(st.get("description", "")).lower() in ("postponed", "canceled")
    return Match(when, comp, _team_label(opp.get("team") or {}), venue, state, completed,
                 mine, theirs, shootout, clock, off)


def team_matcher(name: str) -> Callable[[dict], bool]:
    """Match a favourite like 'Man City' / 'Spurs' against ESPN's team names."""
    want = set(canon(name).split())

    def is_mine(side: dict) -> bool:
        t = side.get("team") or {}
        for n in (t.get("displayName"), t.get("shortDisplayName"), t.get("location"), t.get("name")):
            if n and want and want <= set(canon(n).split()):
                return True
        return False
    return is_mine


# --------------------------------------------------------------------------
# Selecting and formatting rows
# --------------------------------------------------------------------------
def select(matches: list[Match], now: dt.datetime, n_recent: int, n_up: int) -> list[Match]:
    seen, uniq = set(), []
    for m in matches:                                   # same match can arrive from two feeds
        key = (m.when, m.opp, m.comp)
        if key not in seen:
            seen.add(key)
            uniq.append(m)
    done = sorted((m for m in uniq if m.completed and not m.off), key=lambda m: m.when)[-n_recent:]
    live = sorted((m for m in uniq if m.state == "in" and not m.completed), key=lambda m: m.when)
    grace = dt.timedelta(hours=3)
    up = sorted((m for m in uniq if m.state == "pre" and not m.completed
                 and m.when >= now - grace and not (m.off and m.when < now)),
                key=lambda m: m.when)[:n_up]
    return done + live + up


def match_row(m: Match, tz: dt.tzinfo) -> Row:
    local = m.when.astimezone(tz)
    date = f"{local:%a} {local.day} {local:%b}"
    opp = f"{m.opp} ({m.venue})"
    if m.off:
        res = "PPD"
    elif m.state == "in" and not m.completed:
        score = f"{m.mine}{DASH}{m.theirs}" if m.mine is not None and m.theirs is not None else ""
        res = " ".join(x for x in ("LIVE", score, m.clock) if x)
    elif m.completed:
        if m.mine is None or m.theirs is None:
            res = "FT"
        else:
            if m.mine > m.theirs:
                letter = "W"
            elif m.mine < m.theirs:
                letter = "L"
            else:
                letter = "D" if m.shootout_win is None else ("W" if m.shootout_win else "L")
            res = f"{letter} {m.mine}{DASH}{m.theirs}" + (" p" if m.shootout_win is not None else "")
    else:
        res = f"{local:%H:%M}"
    return Row([date, m.comp, opp, res], name=m.opp)


def team_block(title: str, matches: list[Match], now: dt.datetime, tz: dt.tzinfo,
               n_recent: int = 3, n_up: int = 3) -> Block:
    chosen = select(matches, now, n_recent, n_up)
    if not chosen:
        return Block(FIXTURE_COLUMNS, [], title=title,
                     note="No matches found. Check the team name in config.py.")
    rows = [match_row(m, tz) for m in chosen]
    first_future = next((i for i, m in enumerate(chosen) if not m.completed), None)
    if first_future:
        rows[first_future].extra["rule"] = True
    if not any(not m.completed for m in chosen):
        rows.append(Row(["", "", "No upcoming fixtures yet", ""]))
    return Block(FIXTURE_COLUMNS, rows, title=title)


# --------------------------------------------------------------------------
# Football: one ESPN scoreboard request per competition
# --------------------------------------------------------------------------
def fetch_football_events(competitions: list[tuple[str, str]], now: dt.datetime,
                          past_days: int = 50, future_days: int = 75, chunk_days: int = 21
                          ) -> list[tuple[str, dict]]:
    """One small date-window request at a time (ESPN answers 400 to wide ranges / limit=)."""
    start = (now - dt.timedelta(days=past_days)).date()
    end = (now + dt.timedelta(days=future_days)).date()
    windows, d = [], start
    while d <= end:
        e = min(d + dt.timedelta(days=chunk_days - 1), end)
        windows.append(f"{d:%Y%m%d}-{e:%Y%m%d}")
        d = e + dt.timedelta(days=1)
    out, ok, errors = [], 0, []
    for slug, label in competitions:
        seen, good = set(), 0
        for w in windows:
            try:
                data = _get_json(f"{ESPN_SITE}/soccer/{slug}/scoreboard", params={"dates": w})
            except SourceError as exc:
                errors.append(f"{slug} {w}: {exc}")
                continue
            good += 1
            for ev in data.get("events") or []:
                if ev.get("id") in seen and ev.get("id") is not None:
                    continue
                seen.add(ev.get("id"))
                out.append((label, ev))
        ok += bool(good)
    for e in errors[:12]:
        print(f"warn   fixtures: {e}")
    if not ok:
        raise SourceError("ESPN: no competition feed could be fetched")
    return out


def football_blocks(teams: list[str], competitions: list[tuple[str, str]], now: dt.datetime,
                    tz: dt.tzinfo, n_recent: int = 3, n_up: int = 3) -> list[Block]:
    """ESPN's soccer scoreboard rejects date ranges (HTTP 400), so use each team's schedule
    feed, asked once per competition. A team that isn't in a competition just yields an error
    for it, which is skipped."""
    # a club may be in the Premier League or (after relegation/promotion) the Championship
    home_slugs = [slug for slug, _ in competitions if slug in ("eng.1", "eng.2")] or [competitions[0][0]]
    blocks, errors, ok = [], [], 0
    for name in teams:
        team, last_exc = None, None
        for home_slug in home_slugs:
            try:
                team = resolve_team(f"soccer/{home_slug}", name)
                break
            except SourceError as exc:
                last_exc = exc
        if team is None:
            print(f"warn   fixtures: {last_exc}")
            blocks.append(Block(FIXTURE_COLUMNS, [], title=name, note=str(last_exc)))
            continue
        ms, got = [], 0
        for slug, label in competitions:
            # default feed = results so far; fixture=true = matches still to play
            for extra in (None, {"fixture": "true"}):
                try:
                    data = _get_json(f"{ESPN_SITE}/soccer/{slug}/teams/{team['id']}/schedule",
                                     params=extra)
                except SourceError as exc:
                    errors.append(f"{name} {slug}{' fixtures' if extra else ''}: {exc}")
                    continue
                got += 1
                ms += parse_schedule(data, str(team["id"]), label)
        ok += bool(got)
        shown = team.get("shortDisplayName") or team.get("displayName") or name
        blocks.append(team_block(name, ms, now, tz, n_recent, n_up))
    for e in errors[:12]:
        print(f"warn   fixtures: {e}")
    if not ok:
        raise SourceError("ESPN: no football team schedule could be fetched")
    return blocks


def build_football_blocks(teams, events, now, tz, n_recent=3, n_up=3) -> list[Block]:
    blocks = []
    for team in teams:
        is_mine = team_matcher(team)
        ms = [m for label, ev in events if (m := parse_event(ev, is_mine, label))]
        blocks.append(team_block(team, ms, now, tz, n_recent, n_up))
    return blocks


# --------------------------------------------------------------------------
# US teams: ESPN team schedule, team found by name
# --------------------------------------------------------------------------
def resolve_team(sport: str, name: str, team_id: str | None = None) -> dict:
    """Return ESPN's team dict (id, displayName, ...) for a team name."""
    if team_id:
        return {"id": str(team_id), "displayName": name}
    params = {"limit": 1000}
    if "college" in sport:
        params["groups"] = 50                          # NCAA Division I
    try:
        data = _get_json(f"{ESPN_SITE}/{sport}/teams", params=params)
    except SourceError:                               # some feeds reject limit=
        params.pop("limit")
        data = _get_json(f"{ESPN_SITE}/{sport}/teams", params=params)
    teams = [t.get("team", t) for sp in data.get("sports", []) for lg in sp.get("leagues", [])
             for t in lg.get("teams", [])]
    want = set(canon(name).split())
    exact = [t for t in teams if canon(t.get("displayName", "")) == canon(name)]
    loose = [t for t in teams if want and want <= set(canon(t.get("displayName", "")).split())]
    pick = exact or loose
    if not pick:
        raise SourceError(f"ESPN: team {name!r} not found in {sport}")
    if len(pick) > 1:
        raise SourceError(f"ESPN: {name!r} is ambiguous in {sport}: "
                          + ", ".join(t.get("displayName", "?") for t in pick[:4]))
    return pick[0]


def fetch_team_matches(sport: str, name: str, label: str,
                       team_id: str | None = None) -> tuple[str, list[Match]]:
    team = resolve_team(sport, name, team_id)
    data = _get_json(f"{ESPN_SITE}/{sport}/teams/{team['id']}/schedule")
    my_id = str((data.get("team") or team).get("id", team["id"]))
    shown = (data.get("team") or {}).get("displayName") or team.get("displayName") or name
    return shown, parse_schedule(data, my_id, label)


def parse_schedule(data: dict, my_id: str, label: str) -> list[Match]:
    def is_mine(side: dict) -> bool:
        return str((side.get("team") or {}).get("id")) == my_id
    return [m for ev in data.get("events") or [] if (m := parse_event(ev, is_mine, label))]


def espn_team_blocks(teams: list[dict], now: dt.datetime, tz: dt.tzinfo,
                     n_recent: int = 3, n_up: int = 3) -> list[Block]:
    blocks, ok = [], 0
    for t in teams:
        try:
            shown, ms = fetch_team_matches(t["sport"], t["name"], t.get("label", ""), t.get("id"))
        except SourceError as exc:
            print(f"warn   fixtures: {exc}")
            blocks.append(Block(FIXTURE_COLUMNS, [], title=t["name"], note=str(exc)))
            continue
        ok += 1
        blocks.append(team_block(shown, ms, now, tz, n_recent, n_up))
    if not ok:
        raise SourceError("ESPN: none of the US teams could be fetched")
    return blocks


# --------------------------------------------------------------------------
# Formula 1 (Jolpica)
# --------------------------------------------------------------------------
def _race_when(race: dict) -> dt.datetime | None:
    d, t = race.get("date"), race.get("time")
    try:
        if t:
            return dt.datetime.fromisoformat(f"{d}T{t}".replace("Z", "+00:00")).astimezone(UTC)
        return dt.datetime.fromisoformat(f"{d}T12:00:00+00:00")
    except (TypeError, ValueError):
        return None


def _short_gp(name: str) -> str:
    return name.replace("Grand Prix", "GP")


def parse_f1_last(data: dict, top: int = 10) -> tuple[Block, str]:
    races = data["MRData"]["RaceTable"]["Races"]
    if not races:
        raise SourceError("Jolpica: no race results")
    r = races[0]
    rows = []
    for e in (r.get("Results") or [])[:top]:
        drv = e["Driver"]
        name = f"{drv.get('givenName', '')[:1]}. {drv.get('familyName', '')}".strip()
        rows.append(Row([str(e.get("position", "")), name, (e.get("Constructor") or {}).get("name", ""),
                         sources._num(e.get("points", 0))], name=name, pos=int(e.get("position", 0) or 0)))
    return (Block(RACE_COLUMNS, rows, title=f"Last race · {_short_gp(r.get('raceName', ''))}"),
            f"{r.get('season', '')} · round {r.get('round', '?')}")


def upcoming_races(race_lists: list[list[dict]], now: dt.datetime, n: int = 3) -> list[dict]:
    allr = [r for lst in race_lists for r in lst]
    fut = [(w, r) for r in allr if (w := _race_when(r)) and w >= now - dt.timedelta(hours=4)]
    fut.sort(key=lambda x: x[0])
    return [r for _, r in fut[:n]]


def calendar_block(races: list[dict], tz: dt.tzinfo) -> Block:
    if not races:
        return Block(CALENDAR_COLUMNS, [], title="Next races (UK time)",
                     note="Season over. Next year's calendar isn't published yet.")
    rows = []
    for r in races:
        w = _race_when(r)
        local = w.astimezone(tz)
        rows.append(Row([f"{local:%a} {local.day} {local:%b}", _short_gp(r.get("raceName", "")),
                         f"{local:%H:%M}" if r.get("time") else "TBC"], name=r.get("raceName", "")))
    return Block(CALENDAR_COLUMNS, rows, title="Next races (UK time)")


def f1_blocks(now: dt.datetime, tz: dt.tzinfo) -> tuple[list[Block], str]:
    year = now.year
    last = _get_json(f"{JOLPICA}/current/last/results.json")
    if not last["MRData"]["RaceTable"]["Races"]:       # new season, no race yet: use last year's
        last = _get_json(f"{JOLPICA}/{year - 1}/last/results.json")
    results, sub = parse_f1_last(last)
    lists = []
    for y in (year, year + 1):
        try:
            d = _get_json(f"{JOLPICA}/{y}/races.json", params={"limit": 100})
            lists.append(d["MRData"]["RaceTable"]["Races"])
        except (SourceError, KeyError):
            continue
    return [results, calendar_block(upcoming_races(lists, now), tz)], sub

"""Offline tests. The fixtures are hand-written from my understanding of each API's
documented response shape, NOT captured from the live services: they prove the code is
self-consistent, not that the live APIs still look like this. Run `--dry-run` with real
network access to check that."""
import datetime as dt
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import pytest

import config
from ldisplay import sources
from ldisplay.demo import demo_page
from ldisplay.render import render_page, quantise_16
from PIL import Image


def test_football_parser():
    data = {
        "season": {"startDate": "2026-08-15", "endDate": "2027-05-30", "currentMatchday": 14},
        "standings": [{"type": "TOTAL", "table": [
            {"position": 1, "team": {"name": "Arsenal FC", "shortName": "Arsenal"},
             "playedGames": 14, "won": 10, "draw": 3, "lost": 1, "points": 33,
             "goalDifference": 17},
            {"position": 2, "team": {"name": "Manchester City FC", "shortName": "Man City"},
             "playedGames": 14, "won": 9, "draw": 3, "lost": 2, "points": 30,
             "goalDifference": 0}]}]}
    block, sub = sources.parse_football(data)
    assert sub == "2026/27  \u00b7  Matchday 14"
    assert block.rows[0].cells == ["1", "Arsenal", "14", "10", "3", "1", "+17", "33"]
    assert block.rows[1].cells[6] == "0"          # zero GD has no sign


def test_football_empty_raises():
    with pytest.raises(sources.SourceError):
        sources.parse_football({"standings": []})


def test_live_parser_only_in_play():
    data = {"matches": [
        {"status": "IN_PLAY", "homeTeam": {"shortName": "Fulham"}, "awayTeam": {"shortName": "Brentford"},
         "score": {"fullTime": {"home": 1, "away": 0}}},
        {"status": "PAUSED", "homeTeam": {"name": "Arsenal FC"}, "awayTeam": {"shortName": "Spurs"},
         "score": {"fullTime": {"home": None, "away": None}}},
        {"status": "FINISHED", "homeTeam": {"shortName": "A"}, "awayTeam": {"shortName": "B"},
         "score": {"fullTime": {"home": 2, "away": 2}}},
        {"status": "TIMED", "homeTeam": {"shortName": "C"}, "awayTeam": {"shortName": "D"}, "score": {}}]}
    assert sources.parse_live_football(data) == ["Fulham 1\u20130 Brentford", "Arsenal FC v Spurs"]


def test_espn_divisions_nested_and_sorted():
    def team(n, w, l, pct, gb):
        return {"team": {"shortDisplayName": n}, "stats": [
            {"name": "wins", "value": w, "displayValue": str(w)},
            {"name": "losses", "value": l, "displayValue": str(l)},
            {"name": "winPercent", "value": pct, "displayValue": f"{pct:.3f}".lstrip("0")},
            {"name": "gamesBehind", "value": gb, "displayValue": "-" if gb == 0 else str(gb)}]}
    data = {"name": "NBA", "children": [
        {"name": "Eastern Conference", "children": [
            {"name": "Atlantic Division", "standings": {"entries": [
                team("Knicks", 10, 8, 0.555, 3), team("Celtics", 13, 5, 0.722, 0)]}}]},
        {"name": "Western Conference", "children": [
            {"name": "Pacific Division", "standings": {"entries": [
                team("Lakers", 10, 8, 0.555, 5)]}}]}]}
    blocks, _ = sources.parse_espn_divisions(data)
    assert [b.title for b in blocks] == ["East \u00b7 Atlantic", "West \u00b7 Pacific"]
    assert [r.name for r in blocks[0].rows] == ["Celtics", "Knicks"]      # sorted by win %
    assert blocks[0].rows[0].cells == ["Celtics", "13", "5", ".722", "-"]


def test_espn_rankings_movement():
    data = {"rankings": [{"name": "AP Top 25", "ranks": [
        {"current": 1, "previous": 3, "recordSummary": "5-0", "team": {"location": "Duke"}},
        {"current": 2, "previous": 1, "recordSummary": "4-1", "team": {"location": "Kansas"}},
        {"current": 3, "previous": 3, "recordSummary": "4-0", "team": {"location": "Purdue"}},
        {"current": 4, "previous": 0, "recordSummary": "3-0", "team": {"location": "Houston"}}]}]}
    block, sub = sources.parse_espn_rankings(data)
    assert [r.cells[3] for r in block.rows] == ["\u25b2 2", "\u25bc 1", "-", "NEW"]
    assert sub == "AP Poll"
    d2 = {"rankings": [{"headline": "2027 NCAA Basketball Rankings - AP Top 25 Week 4", "ranks": data["rankings"][0]["ranks"]}]}
    assert sources.parse_espn_rankings(d2)[1] == "Week 4"


def test_f1_parser():
    drivers = {"MRData": {"StandingsTable": {"StandingsLists": [{
        "season": "2026", "round": "24", "DriverStandings": [
            {"position": "1", "points": "437", "Driver": {"givenName": "Lando", "familyName": "Norris"}},
            {"position": "2", "points": "12.5", "Driver": {"givenName": "Max", "familyName": "Verstappen"}}]}]}}}
    teams = {"MRData": {"StandingsTable": {"StandingsLists": [{
        "ConstructorStandings": [{"position": "1", "points": "800", "wins": "6",
                                  "Constructor": {"name": "McLaren"}}]}]}}}
    blocks, sub = sources.parse_f1(drivers, teams)
    assert blocks[0].rows[0].cells == ["1", "L. Norris", "437"]
    assert blocks[0].rows[1].cells[2] == "12.5"
    assert blocks[1].rows[0].cells == ["1", "McLaren", "800"]
    assert "after round 24" in sub


@pytest.mark.parametrize("size", [(1404, 1872), (1872, 1404)])
@pytest.mark.parametrize("cfg", config.PAGES, ids=lambda c: c["id"])
def test_every_page_renders_in_both_orientations(cfg, size):
    page = demo_page(cfg, dt.datetime(2026, 11, 28, 15, 0))
    img = render_page(page, size)
    assert img.size == size
    assert set(quantise_16(img).tobytes()) <= {v * 17 for v in range(16)}


# ---------------- provisional table ----------------
from ldisplay import provisional
from ldisplay.model import Block, LiveMatch, Row


def _table(played=(14, 14, 14, 14)):
    def row(pos, name, p, w, d, l, gd, pts, gf):
        return Row([str(pos), name, str(p), str(w), str(d), str(l), f"{gd:+d}" if gd else "0", str(pts)],
                   name, pos, {"gf": gf})
    return Block(sources.FOOTBALL_COLUMNS, [
        row(1, "Man City", played[0], 10, 2, 2, 15, 32, 30),
        row(2, "Arsenal", played[1], 10, 3, 1, 14, 33, 29),
        row(3, "Spurs", played[2], 9, 1, 4, 5, 28, 25),
        row(4, "Wolverhampton", played[3], 3, 2, 9, -12, 11, 12)])


def test_team_name_matching_espn_to_football_data():
    rows = _table().rows
    assert provisional.find_row(("Manchester City", "Man City"), rows) == 0
    assert provisional.find_row(("Tottenham Hotspur",), rows) == 2
    assert provisional.find_row(("Wolverhampton Wanderers",), rows) == 3
    assert provisional.find_row(("Wolves",), rows) == 3
    assert provisional.find_row(("Brighton & Hove Albion",), rows) is None


def test_provisional_applies_scores_and_resorts():
    live = [LiveMatch("Man City", "Wolves", 0, 1, "70'", ("Manchester City",), ("Wolves",)),
            LiveMatch("Arsenal", "Spurs", 2, 0, "55'", ("Arsenal",), ("Tottenham Hotspur",))]
    res = provisional.apply(_table(), live)
    assert res.applied == 2
    names = [r.name for r in res.block.rows]
    assert names == ["Arsenal", "Man City", "Spurs", "Wolverhampton"]  # Arsenal 36, City 32
    top = res.block.rows[0].cells          # [#, team, move, P, W, D, L, GD, Pts]
    assert top[1].startswith("Arsenal") and top[2] == "\u25b21" and top[3] == "15" and top[8] == "36"
    wolves = res.block.rows[3].cells
    assert wolves[8] == "14" and wolves[7] == "-11"                      # +3 pts, GD -12 -> -11


def test_provisional_skips_if_table_already_counts_live_matches():
    live = [LiveMatch("Arsenal", "Spurs", 2, 0, "55'", ("Arsenal",), ("Tottenham Hotspur",))]
    already = _table(played=(14, 15, 15, 14))       # live teams already played one more
    res = provisional.apply(already, live)
    assert res.applied == 0 and res.block is already
    assert any("already" in n for n in res.notes)


def test_provisional_skips_unmatched_teams():
    live = [LiveMatch("Arsenal", "Mystery Town", 1, 0, "10'", ("Arsenal",), ("Mystery Town",))]
    res = provisional.apply(_table(), live)
    assert res.applied == 0 and res.notes


def test_espn_live_parser():
    def comp(state, name, clock, hs, as_):
        return {"competitions": [{"status": {"displayClock": clock, "type": {"state": state, "name": name}},
                "competitors": [
                    {"homeAway": "home", "score": str(hs), "team": {"displayName": "Manchester City", "shortDisplayName": "Man City"}},
                    {"homeAway": "away", "score": str(as_), "team": {"displayName": "Wolverhampton Wanderers", "shortDisplayName": "Wolves"}}]}]}
    data = {"events": [comp("in", "STATUS_IN_PROGRESS", "67'", 2, 1), comp("post", "STATUS_FULL_TIME", "90'", 1, 1),
                       comp("pre", "STATUS_SCHEDULED", "0'", 0, 0), comp("in", "STATUS_HALFTIME", "45'", 0, 0)]}
    live = sources.parse_espn_live_football(data)
    assert [m.label() for m in live] == ["Man City 2\u20131 Wolves 67'", "Man City 0\u20130 Wolves HT"]


# ---------------------------------------------------------------- fixtures pages
from zoneinfo import ZoneInfo
from ldisplay import fixtures as fx

LON = ZoneInfo("Europe/London")
UTC_ = dt.timezone.utc


def _ev(date, home, away, hs, as_, state="post", completed=True, name="STATUS_FULL_TIME",
        hw=None, aw=None, neutral=False):
    return {"date": date, "competitions": [{
        "neutralSite": neutral,
        "status": {"type": {"state": state, "completed": completed, "name": name}},
        "competitors": [
            {"homeAway": "home", "score": hs, "winner": hw, "team": {"displayName": home}},
            {"homeAway": "away", "score": as_, "winner": aw, "team": {"displayName": away}}]}]}


def test_parse_event_string_and_dict_scores_and_venue():
    mine = fx.team_matcher("Fulham")
    m = fx.parse_event(_ev("2026-11-25T19:45Z", "Fulham", "Brentford", "1", "0"), mine, "PL")
    assert (m.mine, m.theirs, m.venue, m.opp) == (1, 0, "H", "Brentford")
    ev = _ev("2026-11-25T19:45Z", "Fulham", "Brentford", {"value": 2.0}, {"value": 1.0})
    m = fx.parse_event(ev, mine, "PL")
    assert (m.mine, m.theirs) == (2, 1)
    m = fx.parse_event(_ev("2026-11-25T19:45Z", "Fulham", "Brentford", "1", "0", neutral=True), mine, "PL")
    assert m.venue == "N"


def test_parse_event_ignores_other_teams_and_garbage():
    mine = fx.team_matcher("Fulham")
    assert fx.parse_event(_ev("2026-11-25T19:45Z", "Leeds", "Brentford", "1", "0"), mine, "PL") is None
    assert fx.parse_event({"date": "x"}, mine, "PL") is None


def test_shootout_and_postponed_rows():
    mine = fx.team_matcher("Arsenal")
    ev = _ev("2026-11-25T19:45Z", "Arsenal", "Chelsea", "1", "1", hw=True, aw=False)
    row = fx.match_row(fx.parse_event(ev, mine, "EFL Cup"), LON)
    assert row.cells[3] == "W 1–1 p"
    ev = _ev("2026-11-25T19:45Z", "Arsenal", "Chelsea", None, None, state="pre", completed=False,
             name="STATUS_POSTPONED")
    assert fx.match_row(fx.parse_event(ev, mine, "PL"), LON).cells[3] == "PPD"


def test_match_row_bst_conversion_and_live():
    mine = fx.team_matcher("Arsenal")
    ev = _ev("2026-06-13T15:00Z", "Arsenal", "Chelsea", None, None, state="pre", completed=False,
             name="STATUS_SCHEDULED")
    row = fx.match_row(fx.parse_event(ev, mine, "PL"), LON)
    assert row.cells[3] == "16:00" and row.cells[0] == "Sat 13 Jun"
    ev = _ev("2026-11-29T14:00Z", "Arsenal", "Chelsea", "1", "0", state="in", completed=False,
             name="STATUS_IN_PROGRESS")
    ev["competitions"][0]["status"]["displayClock"] = "58'"
    assert fx.match_row(fx.parse_event(ev, mine, "PL"), LON).cells[3] == "LIVE 1–0 58'"


def _mk(day, state="post", comp="PL", opp="X", mine=1, theirs=0):
    when = dt.datetime(2026, 11, day, 15, tzinfo=UTC_)
    done = state == "post"
    return fx.Match(when, comp, opp, "H", state, done, mine if state != "pre" else None,
                    theirs if state != "pre" else None)


def test_select_order_limits_dedupe_and_divider():
    now = dt.datetime(2026, 11, 20, 12, tzinfo=UTC_)
    ms = [_mk(d) for d in (1, 5, 9, 13, 17)] + [_mk(d, "pre") for d in (22, 25, 28, 30)]
    ms.append(_mk(22, "pre"))                              # duplicate feed entry
    chosen = fx.select(ms, now, 3, 3)
    assert [m.when.day for m in chosen] == [9, 13, 17, 22, 25, 28]
    block = fx.team_block("Fulham", ms, now, LON)
    assert [bool(r.extra.get("rule")) for r in block.rows] == [False] * 3 + [True] + [False] * 2


def test_team_block_no_upcoming_and_no_matches():
    now = dt.datetime(2026, 11, 20, 12, tzinfo=UTC_)
    block = fx.team_block("Mariners", [_mk(d) for d in (1, 5, 9)], now, LON)
    assert block.rows[-1].cells[2] == "No upcoming fixtures yet"
    empty = fx.team_block("Nobody", [], now, LON)
    assert empty.note and not empty.rows


def test_f1_last_and_calendar():
    data = {"MRData": {"RaceTable": {"Races": [{
        "season": "2026", "round": "22", "raceName": "Abu Dhabi Grand Prix",
        "Results": [{"position": str(i), "points": "25", "Driver": {"givenName": "Max", "familyName": f"D{i}"},
                     "Constructor": {"name": "Team"}} for i in range(1, 21)]}]}}}
    block, sub = fx.parse_f1_last(data)
    assert len(block.rows) == 10 and sub == "2026 · round 22"
    assert block.title.endswith("Abu Dhabi GP")
    now = dt.datetime(2027, 3, 1, tzinfo=UTC_)
    races = [{"raceName": "Australian Grand Prix", "date": "2027-03-14", "time": "05:00:00Z"},
             {"raceName": "Chinese Grand Prix", "date": "2027-03-21", "time": "07:00:00Z"},
             {"raceName": "Old Grand Prix", "date": "2026-12-06", "time": "13:00:00Z"}]
    up = fx.upcoming_races([races], now)
    assert [r["raceName"] for r in up] == ["Australian Grand Prix", "Chinese Grand Prix"]
    blk = fx.calendar_block(up, LON)
    assert blk.rows[0].cells[2] == "05:00" and blk.rows[0].cells[0] == "Sun 14 Mar"
    off = fx.calendar_block([], LON)
    assert "Season over" in off.note



# ---------------- avatars
def test_avatar_placement_is_repeatable_and_spaced():
    from ldisplay import render as r
    cands = [{"cy": 200 + i * 60.0, "blk": 1, "h": 160} for i in range(20)]
    a = r.place_avatars(cands, 3, "2026-11-29/premier-league")
    assert a == r.place_avatars(cands, 3, "2026-11-29/premier-league")
    ys = sorted(c["cy"] for c in a)
    assert len(ys) == 3 and all(b - x >= 160 * 0.95 for x, b in zip(ys, ys[1:]))
    days = {tuple(c["cy"] for c in r.place_avatars(cands, 3, f"2026-12-{d:02d}/x")) for d in range(1, 8)}
    assert len(days) > 1                                   # reshuffles on other days

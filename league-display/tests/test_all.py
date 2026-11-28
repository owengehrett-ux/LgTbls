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
    assert sub == "AP Top 25"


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

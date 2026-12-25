"""Fake data for previewing layouts offline. Numbers are made up."""
from __future__ import annotations

import datetime as dt
import random

from . import fixtures, sources
from .model import Block, Column, Page, Row, Zone

PL = ["Arsenal", "Man City", "Liverpool", "Aston Villa", "Spurs", "Chelsea", "Newcastle",
      "Man United", "West Ham", "Brighton", "Bournemouth", "Fulham", "Wolverhampton",
      "Everton", "Brentford", "Crystal Palace", "Nottingham", "Leeds", "Sunderland", "Burnley"]
ELC = ["Leicester", "Ipswich", "Southampton", "Leeds", "West Brom", "Norwich", "Hull City",
       "Coventry", "Middlesbrough", "Sunderland", "Watford", "Millwall", "Bristol City",
       "Preston", "Stoke City", "Swansea", "Blackburn", "Sheffield Utd", "QPR", "Plymouth",
       "Cardiff", "Oxford Utd", "Derby", "Portsmouth"]
CL = ["Arsenal", "Bayern", "Liverpool", "Inter", "Real Madrid", "Barcelona", "PSG", "Man City",
      "Atletico", "Dortmund", "Leverkusen", "Juventus", "Aston Villa", "Napoli", "Benfica",
      "Sporting CP", "Atalanta", "PSV", "Celtic", "Club Brugge", "Feyenoord", "Milan",
      "Monaco", "Lille", "Brest", "Girona", "Stuttgart", "Bologna", "Shakhtar", "Salzburg",
      "Young Boys", "Sparta Praha", "Zagreb", "Crvena Zvezda", "Slovan", "Sturm Graz"]
NBA = {
    "East \u00b7 Atlantic": ["Celtics", "Knicks", "76ers", "Raptors", "Nets"],
    "East \u00b7 Central": ["Cavaliers", "Bucks", "Pacers", "Bulls", "Pistons"],
    "East \u00b7 Southeast": ["Heat", "Magic", "Hawks", "Hornets", "Wizards"],
    "West \u00b7 Northwest": ["Thunder", "Nuggets", "Timberwolves", "Trail Blazers", "Jazz"],
    "West \u00b7 Pacific": ["Warriors", "Lakers", "Clippers", "Kings", "Suns"],
    "West \u00b7 Southwest": ["Rockets", "Mavericks", "Grizzlies", "Spurs", "Pelicans"],
}
TOP25 = ["Duke", "Kansas", "Purdue", "Houston", "UConn", "Arizona", "Gonzaga", "Michigan State",
         "Kentucky", "Tennessee", "Auburn", "Alabama", "North Carolina", "Baylor", "Creighton",
         "Marquette", "Illinois", "Texas", "Iowa State", "Florida", "Villanova", "UCLA",
         "St. John's", "Louisville", "Wisconsin"]
DRIVERS = [("M. Verstappen", "Red Bull"), ("L. Norris", "McLaren"), ("O. Piastri", "McLaren"),
           ("C. Leclerc", "Ferrari"), ("L. Hamilton", "Ferrari"), ("G. Russell", "Mercedes"),
           ("K. Antonelli", "Mercedes"), ("F. Alonso", "Aston Martin"), ("A. Albon", "Williams"),
           ("C. Sainz", "Williams"), ("I. Hadjar", "Racing Bulls"), ("L. Lawson", "Racing Bulls"),
           ("L. Stroll", "Aston Martin"), ("E. Ocon", "Haas"), ("O. Bearman", "Haas"),
           ("N. Hulkenberg", "Audi"), ("G. Bortoleto", "Audi"), ("P. Gasly", "Alpine"),
           ("F. Colapinto", "Alpine"), ("S. Perez", "Cadillac"), ("V. Bottas", "Cadillac"),
           ("Y. Tsunoda", "Red Bull")]
TEAMS = ["McLaren", "Ferrari", "Mercedes", "Red Bull", "Williams", "Aston Martin", "Haas",
         "Racing Bulls", "Audi", "Alpine", "Cadillac"]


def demo_page(cfg: dict, now: dt.datetime) -> Page:
    rnd = random.Random(cfg["id"])
    stamp = now.strftime("%a %-d %b, %H:%M")
    sub = "DEMO DATA"
    zones = [Zone(*z) for z in cfg.get("zones", [])]
    k = cfg["kind"]

    if k == "football":
        names = {"PL": PL, "ELC": ELC, "CL": CL}[cfg["code"]]
        n = len(names)
        pts = sorted((rnd.randint(8, 34) for _ in names), reverse=True)
        rows = []
        for i, (nm, p) in enumerate(zip(names, pts), 1):
            played = 14 if cfg["code"] != "CL" else 5
            w = min(played, p // 3)
            d = min(played - w, p - 3 * w)
            l = played - w - d
            gd = (n // 2 - i) * 2 + rnd.randint(-2, 2)
            rows.append(Row([str(i), nm, str(played), str(w), str(d), str(l),
                             f"{gd:+d}" if gd else "0", str(3 * w + d)], nm, i))
        pg = Page(cfg["id"], cfg["title"], "single",
                  [Block(sources.FOOTBALL_COLUMNS, rows, zones=zones)], sub, stamp)
        if cfg.get("live"):
            from . import provisional
            from .model import LiveMatch
            lm = [LiveMatch("Fulham", "Brentford", 1, 0, "67'", ("Fulham",), ("Brentford",)),
                  LiveMatch("Arsenal", "Spurs", 2, 2, "HT", ("Arsenal",), ("Tottenham Hotspur", "Spurs")),
                  LiveMatch("Everton", "Leeds", 0, 0, "31'", ("Everton",), ("Leeds United",)),
                  LiveMatch("Man City", "Wolves", 3, 1, "80'", ("Manchester City",), ("Wolverhampton Wanderers",))]
            res = provisional.apply(pg.blocks[0], lm)
            if res.applied:
                pg.blocks = [res.block]
                pg.subtitle = "Provisional \u00b7 live scores applied"
            pg.live = [m.label() for m in lm]
        return pg

    if k == "espn_divisions":
        if cfg["sport"].startswith("football/"):
            return _demo_nfl(cfg, rnd, sub, stamp)
        blocks = []
        for title, teams in NBA.items():
            wins = sorted((rnd.randint(4, 16) for _ in teams), reverse=True)
            rows = [Row([t, str(w), str(18 - w), f".{int(w / 18 * 1000):03d}",
                         "-" if i == 0 else f"{(wins[0] - w):.1f}"], t, i + 1)
                    for i, (t, w) in enumerate(zip(teams, wins))]
            blocks.append(Block(sources.DIVISION_COLUMNS, rows, title=title))
        return Page(cfg["id"], cfg["title"], "grid", blocks, sub, stamp)

    if k == "espn_rankings":
        rows = []
        for i, t in enumerate(TOP25, 1):
            mv = rnd.choice(["-", "\u25b2 1", "\u25bc 2", "\u25b2 3", "NEW"])
            rows.append(Row([str(i), t, f"{rnd.randint(5, 9)}-{rnd.randint(0, 2)}", mv], t, i))
        return Page(cfg["id"], cfg["title"], "single",
                    [Block(sources.RANK_COLUMNS, rows)], sub, stamp)

    if k == "f1":
        pts = sorted((rnd.randint(0, 420) for _ in DRIVERS), reverse=True)
        d_rows = [Row([str(i), n, str(p)], n, i)
                  for i, ((n, t), p) in enumerate(zip(DRIVERS, pts), 1)]
        tp = sorted((rnd.randint(10, 700) for _ in TEAMS), reverse=True)
        t_rows = [Row([str(i), t, str(p)], t, i)
                  for i, (t, p) in enumerate(zip(TEAMS, tp), 1)]
        return Page(cfg["id"], cfg["title"], "pair",
                    [Block(sources.DRIVER_COLUMNS, d_rows, title="Drivers"),
                     Block(sources.TEAM_COLUMNS, t_rows, title="Constructors")], sub, stamp)
    if k in ("fixtures_football", "fixtures_espn", "f1_calendar"):
        return _demo_fixtures(cfg, now, stamp)
    raise ValueError(k)


def _m(now, days, comp, opp, venue, ms=None, ts=None, hour=15, state=None, clock=""):
    when = (now + dt.timedelta(days=days)).replace(hour=hour, minute=0, second=0, microsecond=0)
    past = ms is not None
    return fixtures.Match(when, comp, opp, venue, state or ("post" if past else "pre"),
                          past and state is None, ms, ts, None, clock)


def _demo_fixtures(cfg, now, stamp):
    import config
    from zoneinfo import ZoneInfo
    tz = ZoneInfo(config.TIMEZONE)
    now = now.astimezone(tz)
    if cfg["kind"] == "fixtures_football":
        data = {
            "Fulham": [_m(now, -18, "PL", "Everton", "A", 1, 1), _m(now, -11, "EFL Cup", "Wolves", "H", 2, 0),
                       _m(now, -4, "PL", "Brentford", "H", 1, 0), _m(now, 3, "PL", "Spurs", "A", hour=17),
                       _m(now, 8, "PL", "Leeds", "H"), _m(now, 15, "FA Cup", "Brighton", "A", hour=12)],
            "Arsenal": [_m(now, -14, "UCL", "Inter", "H", 3, 1, hour=20), _m(now, -7, "PL", "Man City", "A", 1, 2),
                        _m(now, -1, "PL", "Chelsea", "H", 2, 2), _m(now, 4, "UCL", "PSG", "A", hour=20),
                        _m(now, 9, "PL", "Aston Villa", "H"), _m(now, 13, "EFL Cup", "Newcastle", "H", hour=20)],
            "Liverpool": [_m(now, -16, "PL", "West Ham", "A", 3, 0), _m(now, -9, "UCL", "Real Madrid", "H", 1, 1, hour=20),
                          _m(now, -2, "PL", "Man United", "H", 2, 1),
                          _m(now, 0, "FA Cup", "Burnley", "H", 1, 0, hour=11, state="in", clock="58'"),
                          _m(now, 6, "PL", "Everton", "A", hour=12), _m(now, 12, "UCL", "Benfica", "A", hour=20)],
        }
        if cfg.get("teams"):
            data = {"Wolverhampton": [_m(now, -10, "PL", "Burnley", "H", 1, 2), _m(now, -6, "EFL Cup", "Brentford", "A", 0, 0),
                                      _m(now, -2, "PL", "Everton", "A", 0, 1), _m(now, 2, "PL", "Spurs", "H", hour=20),
                                      _m(now, 7, "PL", "Leeds", "A"), _m(now, 12, "FA Cup", "Villa", "H", hour=12)],
                    "Nottingham Forest": [_m(now, -9, "PL", "Fulham", "A", 1, 1), _m(now, -5, "PL", "Chelsea", "H", 2, 0),
                                          _m(now, -1, "UEL", "Roma", "A", 1, 1, hour=20), _m(now, 3, "PL", "Palace", "H"),
                                          _m(now, 8, "PL", "Newcastle", "A", hour=17), _m(now, 11, "UEL", "Ajax", "H", hour=20)]}
        blocks = [fixtures.team_block(t, ms, now, tz) for t, ms in data.items()]
        return Page(cfg["id"], cfg["title"], "stack", blocks, "Last 3 and next 3 \u00b7 UK time", stamp)
    if cfg["kind"] == "fixtures_espn":
        data = {
            "San Antonio Spurs": [_m(now, -5, "NBA", "Rockets", "A", 112, 104, hour=1),
                                  _m(now, -3, "NBA", "Mavericks", "H", 98, 105, hour=2),
                                  _m(now, -1, "NBA", "Suns", "H", 121, 110, hour=1),
                                  _m(now, 1, "NBA", "Lakers", "A", hour=3), _m(now, 3, "NBA", "Nuggets", "H", hour=1),
                                  _m(now, 5, "NBA", "Jazz", "A", hour=2)],
            "Duke Blue Devils": [_m(now, -9, "NCAAM", "Kentucky", "N", 78, 75, hour=2),
                                 _m(now, -6, "NCAAM", "Michigan State", "H", 81, 70, hour=0),
                                 _m(now, -2, "NCAAM", "Arkansas", "H", 66, 72, hour=1),
                                 _m(now, 2, "NCAAM", "Wake Forest", "A", hour=0), _m(now, 6, "NCAAM", "Virginia", "H", hour=2),
                                 _m(now, 10, "NCAAM", "Louisville", "A", hour=19)],
            "Seattle Seahawks": [_m(now, -15, "NFL", "49ers", "A", 20, 17, hour=21),
                                 _m(now, -8, "NFL", "Rams", "H", 27, 24, hour=21),
                                 _m(now, -1, "NFL", "Cardinals", "H", 13, 20, hour=1),
                                 _m(now, 6, "NFL", "Packers", "A", hour=18), _m(now, 13, "NFL", "Jets", "H", hour=21),
                                 _m(now, 20, "NFL", "Panthers", "A", hour=18)],
            "Seattle Mariners": [_m(now, -60, "MLB", "Astros", "A", 5, 3, hour=1),
                                 _m(now, -59, "MLB", "Astros", "A", 2, 4, hour=1),
                                 _m(now, -58, "MLB", "Astros", "A", 7, 1, hour=1)],
        }
        blocks = [fixtures.team_block(t, ms, now, tz) for t, ms in data.items()]
        return Page(cfg["id"], cfg["title"], "stack", blocks, "Last 3 and next 3 \u00b7 UK time", stamp)
    # F1
    res = [("M. Verstappen", "Red Bull", 25), ("L. Norris", "McLaren", 18), ("O. Piastri", "McLaren", 15),
           ("C. Leclerc", "Ferrari", 12), ("G. Russell", "Mercedes", 10), ("L. Hamilton", "Ferrari", 8),
           ("K. Antonelli", "Mercedes", 6), ("F. Alonso", "Aston Martin", 4), ("A. Albon", "Williams", 2),
           ("C. Sainz", "Williams", 1)]
    rows = [fixtures.Row([str(i), n, t, str(p)], n, i) for i, (n, t, p) in enumerate(res, 1)]
    last = fixtures.Block(fixtures.RACE_COLUMNS, rows, title="Last race \u00b7 Abu Dhabi GP")
    cal = fixtures.calendar_block([], tz)
    return Page(cfg["id"], cfg["title"], "stack", [last, cal], "2026 \u00b7 round 24", stamp)


NFL_DIVS = {
    "AFC \u00b7 East": ["Bills", "Dolphins", "Patriots", "Jets"],
    "AFC \u00b7 North": ["Ravens", "Steelers", "Bengals", "Browns"],
    "AFC \u00b7 South": ["Texans", "Colts", "Jaguars", "Titans"],
    "AFC \u00b7 West": ["Chiefs", "Chargers", "Broncos", "Raiders"],
    "NFC \u00b7 East": ["Eagles", "Cowboys", "Commanders", "Giants"],
    "NFC \u00b7 North": ["Lions", "Packers", "Vikings", "Bears"],
    "NFC \u00b7 South": ["Buccaneers", "Falcons", "Saints", "Panthers"],
    "NFC \u00b7 West": ["Seahawks", "Rams", "49ers", "Cardinals"],
}


def _demo_nfl(cfg, rnd, sub, stamp):
    blocks = []
    for title, teams in NFL_DIVS.items():
        wins = sorted((rnd.randint(2, 13) for _ in teams), reverse=True)
        rows = []
        for i, (t, w) in enumerate(zip(teams, wins)):
            l = 15 - w
            rows.append(Row([t, str(w), str(l), "0", f".{int(w / 15 * 1000):03d}", f"{(w - l) * 12:+d}"], t, i + 1))
        blocks.append(Block(sources.NFL_COLUMNS, rows, title=title))
    return Page(cfg["id"], cfg["title"], "grid", blocks, sub, stamp)

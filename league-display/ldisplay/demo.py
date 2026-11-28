"""Fake data for previewing layouts offline. Numbers are made up."""
from __future__ import annotations

import datetime as dt
import random

from . import sources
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
    raise ValueError(k)

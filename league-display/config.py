"""Edit this file to change what the display shows. No other file needs touching.

TRMNL X native panel is 1872x1404 (landscape). Set ORIENTATION to "portrait" to
render 1404x1872 instead (better for 20-24 row football tables). Use whichever
matches how the frame will actually sit.
"""

ORIENTATION = "portrait"          # "portrait" or "landscape"
NATIVE_SIZE = (1872, 1404)        # (long edge, short edge) of the panel

TIMEZONE = "Europe/London"

# Teams to highlight (inverted row). Case-insensitive substring match against the
# team name as displayed. Keys are page ids below. Example: {"premier-league": ["Arsenal"]}
FAVOURITES: dict[str, list[str]] = {
    "premier-league": ["Fulham", "Arsenal", "Liverpool", "Wolverhampton", "Nottingham"],
    "championship": ["Wolverhampton"],
    "champions-league": ["Arsenal", "Liverpool"],
    "nba": ["Spurs"],
    "mlb": ["Mariners"],
    "college-basketball": ["Duke"],
    "nfl": ["Seahawks"],
}

# Months (1-12) in which each page is shown. None = always. Pages outside their
# season are skipped automatically; run the builder with --all-seasons to force.
FOOTBALL_MONTHS = (8, 9, 10, 11, 12, 1, 2, 3, 4, 5)

# --- "Your teams" pages -----------------------------------------------------
# Football teams to follow. Names are matched against ESPN's team names, e.g.
# "Man City", "Spurs", "Fulham". Add or remove names freely.
FOOTBALL_TEAMS = ["Fulham", "Arsenal", "Liverpool"]
# (ESPN competition code, tag shown on the page). Cups and Europe included.
# If you add a Championship club, add ("eng.2", "Champ") as well.
FOOTBALL_COMPETITIONS = [
    ("eng.1", "PL"), ("eng.2", "Champ"), ("eng.fa", "FA Cup"), ("eng.league_cup", "EFL Cup"),
    ("uefa.champions", "UCL"), ("uefa.europa", "UEL"), ("uefa.europa.conf", "UECL"),
]
# US teams: ESPN sport path + team name (found automatically).
US_TEAMS = [
    dict(name="San Antonio Spurs", sport="basketball/nba", label="NBA"),
    dict(name="Duke Blue Devils", sport="basketball/mens-college-basketball", label="NCAAM"),
    dict(name="Seattle Mariners", sport="baseball/mlb", label="MLB"),
    dict(name="Seattle Seahawks", sport="football/nfl", label="NFL"),
]
RECENT_MATCHES = 3
UPCOMING_MATCHES = 3

PAGES = [
    dict(
        id="premier-league", kind="football", code="PL", title="Premier League", live=True,
        espn_league="eng.1", provisional=False, mark_live=True,   # the official feed already counts live matches
        months=FOOTBALL_MONTHS,
        # (start, end, label, shade). Edit if the number of European places changes
        # (e.g. add a 5th Champions League place).
        zones=[(1, 4, "Champions League", 0), (18, 20, "Relegation", 150)],
    ),
    dict(
        id="championship", kind="football", code="ELC", title="Championship",
        months=FOOTBALL_MONTHS,
        zones=[(1, 2, "Promotion", 0), (3, 6, "Play-offs", 110), (22, 24, "Relegation", 170)],
    ),
    dict(
        id="champions-league", kind="football", code="CL", title="Champions League",
        months=(9, 10, 11, 12, 1, 2, 3, 4, 5),
        zones=[(1, 8, "Last 16", 0), (9, 24, "Knockout play-off", 130)],
    ),
    dict(
        id="nba", kind="espn_divisions", sport="basketball/nba", title="NBA",
        months=(10, 11, 12, 1, 2, 3, 4, 5, 6),
    ),
    dict(
        id="nfl", kind="espn_divisions", sport="football/nfl", title="NFL",
        months=(9, 10, 11, 12, 1, 2),
    ),
    dict(
        id="college-basketball", kind="espn_rankings", sport="basketball/mens-college-basketball",
        title="College Basketball Top 25", months=(11, 12, 1, 2, 3),
    ),
    dict(
        id="f1", kind="f1", title="Formula 1",
        months=(3, 4, 5, 6, 7, 8, 9, 10, 11, 12),
    ),
    dict(
        id="mlb", kind="espn_divisions", sport="baseball/mlb", title="MLB",
        months=(3, 4, 5, 6, 7, 8, 9, 10),
    ),
    # --- results & fixtures pages (always shown) ---
    dict(id="my-football", kind="fixtures_football", title="Your Football Teams"),
    dict(id="my-football-2", kind="fixtures_football", title="More Football Teams",
         teams=["Wolverhampton", "Nottingham Forest"]),
    dict(id="my-us-teams", kind="fixtures_espn", title="Your US Teams"),
    dict(id="f1-calendar", kind="f1_calendar", title="F1 Results & Calendar"),
]


# Little avatars of the kids, placed beside a random row on the standings pages.
# The placement is reshuffled once a day (same all day, so it doesn't jump on every refresh).
AVATARS = ["ethan", "grace", "asher"]                 # files in ldisplay/assets/avatars/
AVATAR_PAGES = ["premier-league", "championship", "champions-league", "nba", "nfl",
                "college-basketball", "f1", "mlb"]
# "middle" = sits on the row, just left of the last column (covers the middle number columns);
# "side" = in a strip down the left edge (used where the tables are too narrow to cover).
AVATAR_MODE = {"nba": "side", "nfl": "side", "mlb": "side"}                         # any page not listed uses "middle"

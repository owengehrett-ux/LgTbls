# League table e-ink display

Renders Premier League, Championship, Champions League, NBA (by division),
college basketball Top 25, Formula 1 and MLB (by division) as 16-grey PNGs for a
TRMNL X (1872x1404). Pages outside their season are skipped automatically.

## Try it now (no accounts, no network)
    pip install -r requirements.txt
    python -m ldisplay.build --demo --all-seasons --out preview
    python -m pytest tests

## Use real data
1. Get a free key at https://www.football-data.org/client/register
2. Check the live APIs parse correctly (prints a few rows per page, no images):
       export FOOTBALL_DATA_TOKEN=your_key
       python -m ldisplay.build --dry-run --all-seasons
   The ESPN endpoints are unofficial and the parsers have only been tested against
   fixtures, so run this first and tell me about any "FAILED" lines.
3. Build images: `python -m ldisplay.build --out site`

## Settings (config.py)
- ORIENTATION: "portrait" (default) or "landscape"
- FAVOURITES: highlight your kids' teams, e.g. {"premier-league": ["Arsenal"]}
- PAGES: zones (Champions League / relegation bars), season months, order
- `--png-bits 4` writes 4-bit greyscale PNGs if the device needs them

## Hosting (free, GitHub Pages)
1. Create a public GitHub repo and push this folder.
2. Settings > Pages > Source: **GitHub Actions**.
3. Settings > Secrets and variables > Actions: add secret `FOOTBALL_DATA_TOKEN`;
   add variable `PAGES_BASE_URL` = `https://<you>.github.io/<repo>` (keeps the last
   good image if a source is down).
4. Actions tab > "Update league tables" > Run workflow.
Images appear at `<PAGES_BASE_URL>/premier-league.png`, `nba.png`, etc., plus
`index.json` listing every available page. The repo and images are public; that's
fine for standings, but use an unguessable repo name if you'd rather not advertise it.

## TRMNL X setup (once the device arrives)
One private plugin (Developer Edition) per page, each showing one image URL, then add
them to the playlist. Exact plugin settings still to be confirmed on the real device.

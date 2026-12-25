"""Build every page: fetch data, render PNGs, write a manifest.

    python -m ldisplay.build --out site                 # real data
    python -m ldisplay.build --out site --demo          # fake data, no network
    python -m ldisplay.build --dry-run                  # fetch + print, no images
    python -m ldisplay.build --out site --all-seasons   # ignore the season windows
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import os
import sys
from pathlib import Path
from zoneinfo import ZoneInfo

import requests

import config
from . import fixtures, provisional, sources
from .model import Block, Page, Zone
from .render import render_page, save_png


def page_size() -> tuple[int, int]:
    long_edge, short_edge = config.NATIVE_SIZE
    return (short_edge, long_edge) if config.ORIENTATION == "portrait" else (long_edge, short_edge)


def build_page(cfg: dict, now: dt.datetime) -> Page:
    kind = cfg["kind"]
    stamp = now.strftime("%a %-d %b, %H:%M")
    zones = [Zone(*z) for z in cfg.get("zones", [])]
    if kind == "football":
        block, sub = sources.fetch_football(cfg["code"], os.environ.get("FOOTBALL_DATA_TOKEN", ""))
        block.zones = zones
        page = Page(cfg["id"], cfg["title"], "single", [block], sub, stamp)
        favs = [f.lower() for f in config.FAVOURITES.get(cfg["id"], [])]

        def favourites_first(labels):
            return sorted(labels, key=lambda lbl: not any(f in lbl.lower() for f in favs))

        espn_live = []
        if cfg.get("espn_league"):
            try:
                espn_live = sources.fetch_espn_live_football(cfg["espn_league"])
            except Exception as exc:                  # live data is a bonus, never fatal
                print(f"warn   ESPN live feed for {cfg['id']}: {exc}", file=sys.stderr)
        if espn_live:
            page.live = favourites_first([m.label() for m in espn_live])
            if cfg.get("mark_live"):
                provisional.mark_playing(block, espn_live)
            if cfg.get("provisional"):
                res = provisional.apply(block, espn_live)
                for note in res.notes:
                    print(f"warn   {cfg['id']}: {note}", file=sys.stderr)
                if res.applied:
                    page.blocks = [res.block]
                    page.subtitle = "Provisional \u00b7 live scores applied"
        elif cfg.get("live"):                         # fallback: football-data.org (delayed)
            try:
                live = sources.fetch_live_football(cfg["code"], os.environ.get("FOOTBALL_DATA_TOKEN", ""))
                page.live = favourites_first(live)
            except Exception as exc:
                print(f"warn   live matches for {cfg['id']}: {exc}", file=sys.stderr)
        return page
    if kind == "espn_divisions":
        blocks, sub = sources.fetch_espn_divisions(cfg["sport"])
        return Page(cfg["id"], cfg["title"], "grid", blocks, sub, stamp)
    if kind == "espn_rankings":
        block, sub = sources.fetch_espn_rankings(cfg["sport"])
        return Page(cfg["id"], cfg["title"], "single", [block], sub, stamp)
    if kind == "f1":
        blocks, sub = sources.fetch_f1()
        return Page(cfg["id"], cfg["title"], "pair", blocks, sub, stamp)
    n_recent = getattr(config, "RECENT_MATCHES", 3)
    n_up = getattr(config, "UPCOMING_MATCHES", 3)
    sub = f"Last {n_recent} and next {n_up} \u00b7 UK time"
    if kind == "fixtures_football":
        blocks = fixtures.football_blocks(cfg.get("teams") or config.FOOTBALL_TEAMS, config.FOOTBALL_COMPETITIONS,
                                          now, now.tzinfo, n_recent, n_up)
        return Page(cfg["id"], cfg["title"], "stack", blocks, sub, stamp)
    if kind == "fixtures_espn":
        blocks = fixtures.espn_team_blocks(config.US_TEAMS, now, now.tzinfo, n_recent, n_up)
        return Page(cfg["id"], cfg["title"], "stack", blocks, sub, stamp)
    if kind == "f1_calendar":
        blocks, f1_sub = fixtures.f1_blocks(now, now.tzinfo)
        return Page(cfg["id"], cfg["title"], "stack", blocks, f1_sub, stamp)
    raise ValueError(f"unknown page kind {kind!r}")


def in_season(cfg: dict, now: dt.datetime) -> bool:
    months = cfg.get("months")
    return months is None or now.month in months


def keep_previous(page_id: str, out: Path) -> bool:
    """If a fetch fails, try to keep the last published image (needs PAGES_BASE_URL)."""
    base = os.environ.get("PAGES_BASE_URL", "").rstrip("/")
    if not base:
        return False
    try:
        r = requests.get(f"{base}/{page_id}.png", timeout=20)
        r.raise_for_status()
        (out / f"{page_id}.png").write_bytes(r.content)
        return True
    except requests.RequestException:
        return False


def print_page(page: Page) -> None:
    print(f"\n=== {page.title}  [{page.subtitle}] ===")
    for b in page.blocks:
        if b.title:
            print(f"-- {b.title}")
        print("   " + " | ".join(c.header for c in b.columns))
        for r in b.rows[:4]:
            print("   " + " | ".join(r.cells))
        if len(b.rows) > 4:
            print(f"   ... {len(b.rows)} rows total")


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default="site")
    ap.add_argument("--demo", action="store_true", help="use fake data, no network")
    ap.add_argument("--dry-run", action="store_true", help="fetch and print, no images")
    ap.add_argument("--all-seasons", action="store_true")
    ap.add_argument("--only", nargs="*", help="page ids to build")
    ap.add_argument("--png-bits", type=int, choices=(4, 8), default=8)
    ap.add_argument("--carry-over", action="store_true",
                    help="with --only: copy the other pages' last published images "
                         "from PAGES_BASE_URL so the site stays complete")
    args = ap.parse_args(argv)

    now = dt.datetime.now(ZoneInfo(config.TIMEZONE))
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    size = page_size()
    manifest, failures = [], 0

    for cfg in config.PAGES:
        if args.only and cfg["id"] not in args.only:
            continue
        if not (args.all_seasons or args.demo) and not in_season(cfg, now):
            print(f"skip   {cfg['id']} (out of season)")
            continue
        try:
            if args.demo:
                from .demo import demo_page
                page = demo_page(cfg, now)
            else:
                page = build_page(cfg, now)
        except Exception as exc:                      # keep going; one bad source != no display
            failures += 1
            print(f"FAILED {cfg['id']}: {exc}", file=sys.stderr)
            if not args.dry_run and keep_previous(cfg["id"], out):
                print(f"       kept previously published {cfg['id']}.png")
                manifest.append({"id": cfg["id"], "title": cfg["title"], "image": f"{cfg['id']}.png",
                                 "stale": True})
            continue
        if args.dry_run:
            print_page(page)
            continue
        av = config.AVATARS if cfg["id"] in config.AVATAR_PAGES else None
        img = render_page(page, size, config.FAVOURITES.get(cfg["id"], []),
                          avatars=av, seed=f"{now:%Y-%m-%d}/{cfg['id']}",
                          avatar_mode=config.AVATAR_MODE.get(cfg["id"], "middle"))
        save_png(img, out / f"{cfg['id']}.png", bits=args.png_bits)
        manifest.append({"id": cfg["id"], "title": cfg["title"], "image": f"{cfg['id']}.png",
                         "stale": False})
        print(f"ok     {cfg['id']} -> {out / (cfg['id'] + '.png')}")

    if args.carry_over and args.only and not args.dry_run:
        if not os.environ.get("PAGES_BASE_URL"):
            print("FAILED --carry-over needs PAGES_BASE_URL", file=sys.stderr)
            return 1
        for cfg in config.PAGES:
            if cfg["id"] in args.only:
                continue
            if not (args.all_seasons or args.demo) and not in_season(cfg, now):
                continue
            if keep_previous(cfg["id"], out):
                manifest.append({"id": cfg["id"], "title": cfg["title"],
                                 "image": f"{cfg['id']}.png", "stale": False, "carried": True})
                print(f"carry  {cfg['id']} (unchanged)")
            else:
                print(f"warn   could not carry over {cfg['id']}", file=sys.stderr)

    if not args.dry_run:
        (out / "index.json").write_text(json.dumps(
            {"updated": now.isoformat(timespec="minutes"), "size": list(size), "pages": manifest},
            indent=2))
        links = "".join(f'<li><a href="{m["image"]}">{m["title"]}</a></li>' for m in manifest)
        (out / "index.html").write_text(
            f"<!doctype html><meta charset=utf-8><title>League tables</title><ul>{links}</ul>")
    return 1 if failures and not manifest else 0


if __name__ == "__main__":
    raise SystemExit(main())

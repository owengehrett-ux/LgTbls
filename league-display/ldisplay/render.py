"""Render a Page to a 16-grey PNG sized for the e-ink panel."""
from __future__ import annotations

import math
import random
from functools import lru_cache
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

from .model import Block, Page

FONT_DIR = Path(__file__).resolve().parent.parent / "fonts"
BLACK, DARK, MID, LIGHT, WHITE = 0, 60, 120, 205, 255
MARGIN = 56
GUTTER_X, GUTTER_Y = 56, 40
AV_W, AV_H = 132, 165                      # side-mode avatar size
AV_DIR = Path(__file__).resolve().parent / "assets" / "avatars"


@lru_cache(maxsize=64)
def load_avatar(name: str, w: int, h: int) -> Image.Image:
    return Image.open(AV_DIR / f"{name}.png").convert("LA").resize((w, h), Image.LANCZOS)


def place_avatars(cands: list[dict], n: int, seed: str) -> list[dict]:
    """Choose up to n candidate rows at random (repeatable for a given seed). Avatars in the
    same table must not overlap vertically."""
    rng = random.Random(seed)
    pool = list(cands)
    rng.shuffle(pool)
    chosen: list[dict] = []
    for c in pool:
        if all(k["blk"] != c["blk"] or abs(k["cy"] - c["cy"]) >= max(k["h"], c["h"]) * 0.95
               for k in chosen):
            chosen.append(c)
            if len(chosen) == n:
                break
    return chosen


def font(weight: str, size: int) -> ImageFont.FreeTypeFont:
    return ImageFont.truetype(str(FONT_DIR / f"Inter-{weight}.otf"), size)


def fit(text: str, f: ImageFont.FreeTypeFont, max_w: float) -> str:
    if f.getlength(text) <= max_w:
        return text
    while text and f.getlength(text + "\u2026") > max_w:
        text = text[:-1]
    return text.rstrip() + "\u2026"


def _is_fav(name: str, favs: list[str]) -> bool:
    n = name.lower()
    return any(f.lower() in n for f in favs)


def column_needs(block: Block, size: int) -> list[float]:
    """Width each column needs at this font size so no text is truncated."""
    f_reg, f_semi, f_bold = font("Regular", size), font("SemiBold", size), font("Bold", size)
    f_head = font("Regular", max(14, int(size * 0.62)))
    pad = size * 0.35
    out = []
    for ci, c in enumerate(block.columns):
        f = f_bold if c.bold else (f_semi if c.align == "left" else f_reg)
        w = max([f.getlength(r.cells[ci]) for r in block.rows if ci < len(r.cells)]
                + [f_head.getlength(c.header)])
        out.append(w + pad * 2)
    return out


def draw_block(d: ImageDraw.ImageDraw, box: tuple[float, float, float, float],
               block: Block, favs: list[str], max_font: int = 60,
               row_h: float | None = None, col_floor: list[float] | None = None,
               marks: list | None = None) -> None:
    x0, y0, x1, y1 = box
    y = y0
    if block.title:
        d.text((x0, y), block.title, font=font("SemiBold", 42), fill=BLACK, anchor="la")
        y += 42 + 16
        d.rectangle((x0, y, x1, y + 3), fill=BLACK)
        y += 14

    n = len(block.rows)
    head_k = 0.85
    if row_h is None:
        row_h = (y1 - y) / (n + head_k)
    fs = int(min(row_h * 0.56, max_font))

    if block.note and not block.rows:                  # nothing to list: say why
        f_note = font("Regular", max(20, int(min(fs, 40))))
        d.text((x0, y + row_h * 0.7), fit(block.note, f_note, x1 - x0), font=f_note,
               fill=MID, anchor="lm")
        return

    zone_w = 16 if block.zones else 0
    ix0 = x0 + (zone_w + 12 if zone_w else 0)
    avail = x1 - ix0

    def fonts_at(size):
        return (font("Regular", size), font("SemiBold", size), font("Bold", size),
                font("Regular", max(14, int(size * 0.62))))

    def needs_at(size):
        return column_needs(block, size)

    fs0 = fs
    # shrink the font until every column's widest text fits without truncation
    while fs > 14 and sum(needs_at(fs)) > avail:
        fs -= 1
    f_reg, f_semi, f_bold, f_head = fonts_at(fs)
    pad = fs * 0.35
    needs = needs_at(fs)
    if col_floor and fs == fs0 and len(col_floor) == len(needs):
        floored = [max(a, b) for a, b in zip(needs, col_floor)]
        if sum(floored) <= avail:                 # line columns up with the other stacked tables
            needs = floored
    spare = max(0.0, avail - sum(needs))
    total_w = sum(c.weight for c in block.columns)
    edges, cx = [], ix0
    for c, nd in zip(block.columns, needs):
        w = nd + spare * c.weight / total_w
        edges.append((cx, cx + w))
        cx += w

    # header row
    head_cy = y + row_h * head_k / 2
    for c, (a, b) in zip(block.columns, edges):
        if c.align == "left":
            d.text((a + pad, head_cy), c.header, font=f_head, fill=MID, anchor="lm")
        else:
            d.text((b - pad, head_cy), c.header, font=f_head, fill=MID, anchor="rm")
    top0 = y + row_h * head_k
    d.line((x0, top0, x1, top0), fill=DARK, width=2)

    for i, row in enumerate(block.rows):
        top = top0 + i * row_h
        cy = top + row_h / 2
        if marks is not None:
            name_end = x0
            for c, (ea, eb), text in zip(block.columns, edges, row.cells):
                if c.align == "left":
                    name_end = ea + pad + f_semi.getlength(text)
                    break
            marks.append({"cy": cy, "blk": (x0, y0), "x0": x0, "rh": row_h,
                          "name_end": name_end, "right": edges[-1][0], "fav": _is_fav(row.name, favs),
                          "tail": [(ea, c.align) for c, (ea, eb) in zip(block.columns[-4:], edges[-4:])]})
        fav = _is_fav(row.name, favs)
        if fav:
            d.rectangle((x0, top + 1, x1, top + row_h - 1), fill=BLACK)
        for z in block.zones:
            if row.pos is not None and z.start <= row.pos <= z.end:
                d.rectangle((x0, top + 3, x0 + zone_w - 4, top + row_h - 3), fill=z.shade)
        if row.extra.get("rule") and i > 0:             # divider: results above, fixtures below
            d.line((x0, top, x1, top), fill=BLACK, width=4)
        ink = WHITE if fav else BLACK
        for c, (a, b), text in zip(block.columns, edges, row.cells):
            f = f_bold if c.bold else (f_semi if c.align == "left" else f_reg)
            if c.align == "left":
                d.text((a + pad, cy), fit(text, f, (b - a) - pad * 1.5), font=f,
                       fill=ink, anchor="lm")
            else:
                d.text((b - pad, cy), fit(text, f, (b - a) - pad), font=f,
                       fill=ink, anchor="rm")
        if not fav and i < n - 1:
            d.line((ix0, top + row_h, x1, top + row_h), fill=LIGHT, width=1)


def _split_halves(block: Block) -> list[Block]:
    half = math.ceil(len(block.rows) / 2)
    return [Block(block.columns, block.rows[:half], block.title, block.zones),
            Block(block.columns, block.rows[half:], block.title, block.zones)]


def _cells(content: tuple[float, float, float, float], cols: int, rows: int,
           heights: list[float] | None = None) -> list[tuple[float, float, float, float]]:
    """Cell boxes in row-major order. `heights` optionally weights the row heights."""
    x0, y0, x1, y1 = content
    cw = (x1 - x0 - GUTTER_X * (cols - 1)) / cols
    weights = heights or [1.0] * rows
    avail = y1 - y0 - GUTTER_Y * (rows - 1)
    out, y = [], y0
    for r in range(rows):
        h = avail * weights[r] / sum(weights)
        for c in range(cols):
            x = x0 + c * (cw + GUTTER_X)
            out.append((x, y, x + cw, y + h))
        y += h + GUTTER_Y
    return out


def _draw_live(d: ImageDraw.ImageDraw, items: list[str], x0: float, x1: float, cy: float) -> None:
    """Black LIVE pill followed by as many in-play matches as fit on one line."""
    d.rounded_rectangle((x0, cy - 20, x0 + 104, cy + 20), radius=20, fill=BLACK)
    d.text((x0 + 52, cy), "LIVE", font=font("Bold", 26), fill=WHITE, anchor="mm")
    f = font("SemiBold", 32)
    avail = x1 - (x0 + 104 + 24)
    text = ""
    for k in range(len(items), 0, -1):
        more = f"  \u00b7  +{len(items) - k} more" if k < len(items) else ""
        text = "  \u00b7  ".join(items[:k]) + more
        if f.getlength(text) <= avail:
            break
    d.text((x0 + 104 + 24, cy), fit(text, f, avail), font=f, fill=BLACK, anchor="lm")


def render_page(page: Page, size: tuple[int, int], favs: list[str] | None = None,
                avatars: list[str] | None = None, seed: str = "",
                avatar_mode: str = "middle") -> Image.Image:
    W, H = size
    landscape = W > H
    favs = favs or []
    img = Image.new("L", size, WHITE)
    d = ImageDraw.Draw(img)

    # Header
    d.text((MARGIN, MARGIN - 6), page.title, font=font("Bold", 78), fill=BLACK, anchor="la")
    if page.subtitle:
        d.text((W - MARGIN, MARGIN + 52), page.subtitle, font=font("Regular", 32),
               fill=MID, anchor="rm")
    head_bottom = MARGIN + 96
    d.rectangle((MARGIN, head_bottom, W - MARGIN, head_bottom + 6), fill=BLACK)

    # Footer: zone legend (left) + timestamp (right)
    foot_h = 64
    fy = H - MARGIN - foot_h / 2 + 10
    live_h = 60 if page.live else 0
    if page.live:
        _draw_live(d, page.live, MARGIN, W - MARGIN, fy - 62)
    zones = page.blocks[0].zones if page.blocks else []
    lx = MARGIN
    f_leg = font("Regular", 28)
    for z in zones:
        d.rectangle((lx, fy - 12, lx + 24, fy + 12), fill=z.shade)
        d.text((lx + 36, fy), z.label, font=f_leg, fill=DARK, anchor="lm")
        lx += 36 + f_leg.getlength(z.label) + 44
    if page.updated:
        d.text((W - MARGIN, fy), f"Updated {page.updated}", font=f_leg, fill=MID, anchor="rm")

    shift = AV_W + 14 if avatars and avatar_mode == "side" else 0
    content = (MARGIN + shift, head_bottom + 34, W - MARGIN, H - MARGIN - foot_h - live_h)
    marks: list[dict] = []

    if page.layout == "single":
        block = page.blocks[0]
        if landscape and len(block.rows) > 12:
            blocks = _split_halves(block)
            for b, box in zip(blocks, _cells(content, 2, 1)):
                draw_block(d, box, b, favs, max_font=56, marks=marks)
        else:
            draw_block(d, content, block, favs, max_font=64, marks=marks)

    elif page.layout == "pair":
        # side by side, same row height so the two tables look consistent
        boxes = _cells(content, len(page.blocks), 1)
        title_h = 72 if page.blocks[0].title else 0
        most = max(len(b.rows) for b in page.blocks)
        rh = (boxes[0][3] - boxes[0][1] - title_h) / (most + 0.85)
        for b, box in zip(page.blocks, boxes):
            draw_block(d, box, b, favs, max_font=60, row_h=rh, marks=marks)

    elif page.layout == "grid":
        n = len(page.blocks)
        if landscape:                       # 3 across, first row = first conference
            cols = 3
            rows = math.ceil(n / cols)
            boxes = _cells(content, cols, rows)
            order = list(range(n))
        else:                               # 2 across, first half down the left column
            cols = 2
            rows = math.ceil(n / cols)
            boxes = _cells(content, cols, rows)
            order = [(i % rows) * cols + i // rows for i in range(n)]
        for b, idx in zip(page.blocks, order):
            draw_block(d, boxes[idx], b, favs, max_font=46, marks=marks)

    elif page.layout == "stack":
        # several small tables sharing one common row height so the text size is consistent
        TH, MAX_RH = 72, 82
        n = len(page.blocks)
        rows_eff = [max(len(b.rows), 2 if b.note else 1) for b in page.blocks]
        titled = [TH if b.title else 0 for b in page.blocks]
        cx0, cy0, cx1, cy1 = content
        if landscape:
            boxes = _cells(content, n, 1)
            rh = min((cy1 - cy0 - max(titled)) / (max(rows_eff) + 0.85), MAX_RH)
        else:
            avail = cy1 - cy0 - GUTTER_Y * (n - 1) - sum(titled)
            rh = min(avail / sum(r + 0.85 for r in rows_eff), MAX_RH)
            boxes, y = [], cy0
            for r, t in zip(rows_eff, titled):
                h = t + (r + 0.85) * rh
                boxes.append((cx0, y, cx1, y + h))
                y += h + GUTTER_Y
        fs0 = int(min(rh * 0.56, 44))
        shared = [b for b in page.blocks if b.rows]
        floor = None
        if shared and all(len(b.columns) == len(shared[0].columns) for b in shared):
            floor = [max(col) for col in zip(*(column_needs(b, fs0) for b in shared))]
        for b, box in zip(page.blocks, boxes):
            draw_block(d, box, b, favs, max_font=44, row_h=rh, col_floor=floor)

    else:
        raise ValueError(f"unknown layout {page.layout}")

    if avatars:
        cands = []
        if avatar_mode == "side":                     # strip down the left edge
            for m in marks:
                if abs(m["x0"] - content[0]) < 1 and head_bottom < m["cy"] - AV_H * 0.42 \
                        and m["cy"] + AV_H * 0.58 < content[3] + 10:
                    cands.append({**m, "h": AV_H, "w": AV_W, "left": MARGIN - 6})
        else:                                         # on the row, just left of the last column
            for m in marks:
                rh = m["rh"]
                nrows = max(3, round(190 / rh))        # card covers whole rows: no half-cut digits
                card_h = nrows * rh
                top = m["cy"] - rh / 2 - ((nrows - 1) // 2) * rh
                if top < head_bottom + 14 or top + card_h > content[3] + 10:
                    continue
                inside = [k for k in marks if k["blk"] == m["blk"] and top <= k["cy"] <= top + card_h]
                if len(inside) != nrows or any(k["fav"] for k in inside):   # past the last row / hides a favourite
                    continue
                ah = int(card_h - 10)
                aw = int(ah * 0.8)
                right, tail = m["right"], m["tail"][:-1]
                left, cover = right - aw - 8, aw + 8   # default: float over the blank gap
                for k in (3, 2, 1):                    # prefer snapping to whole number columns
                    if len(tail) >= k and all(al == "right" for _, al in tail[-k:]) \
                            and right - tail[-k][0] >= aw + 12:
                        left, cover = tail[-k][0], right - tail[-k][0]
                        break
                if max(k["name_end"] for k in inside) + 12 > left:   # would cover a team name
                    continue
                cands.append({**m, "h": card_h, "w": cover, "aw": aw, "ah": ah, "left": left,
                              "top": top})
        order = list(avatars)
        random.Random(seed + "/who").shuffle(order)
        for name, c in zip(order, place_avatars(cands, len(avatars), seed)):
            aw, ah = c.get("aw", c["w"]), c.get("ah", c["h"])
            av = load_avatar(name, aw, ah)
            left = int(c["left"])
            top = int(c["top"]) if "top" in c else int(c["cy"] - c["h"] * 0.42)
            if avatar_mode == "side":
                d.line((left + c["w"] - 8, c["cy"], content[0] - 4, c["cy"]), fill=MID, width=3)
            else:                                     # a white "sticker" so the numbers behind don't show through
                d.rectangle((left, top + 1, left + c["w"], top + c["h"] - 1), fill=WHITE)   # blank patch, no border
            img.paste(av.getchannel(0), (left + int((c["w"] - aw) / 2), top + int((c["h"] - ah) / 2)),
                      av.getchannel(1))
    return img


def quantise_16(img: Image.Image) -> Image.Image:
    """Snap every pixel to one of the panel's 16 grey levels (multiples of 17)."""
    return img.point([round(v / 17) * 17 for v in range(256)])


def save_png(img: Image.Image, path: Path, bits: int = 8) -> None:
    q = quantise_16(img)
    if bits == 4:
        p = Image.new("P", q.size)
        p.putpalette([g * 17 for g in range(16) for _ in range(3)])
        p.frombytes(bytes(v // 17 for v in q.tobytes()))
        p.save(path, bits=4, optimize=True)
    else:
        q.save(path, optimize=True)

from PIL import Image, ImageDraw, ImageFont
import glob
S = 4; W, H = 240, 300
FONT = (glob.glob("/home/claude/work/league-display/fonts/*Bold*.ttf") or glob.glob("/usr/share/fonts/**/*Bold*.ttf", recursive=True))[0]
SKINS, LINE = {"ethan": 190, "asher": 208, "grace": 208}, 25

def avatar(name, kind):
    im = Image.new("LA", (W*S, H*S), (0, 0)); d = ImageDraw.Draw(im)
    E = lambda b, f, o=None, w=0: d.ellipse([c*S for c in b], fill=(f, 255), outline=(o, 255) if o is not None else None, width=w*S)
    R = lambda b, f, r=0: d.rounded_rectangle([c*S for c in b], radius=r*S, fill=(f, 255))
    SKIN = SKINS[kind]
    top = {"ethan": 105, "asher": 205, "grace": 170}[kind]
    hair = {"ethan": 30, "asher": 45, "grace": 62}[kind]
    # back hair (Grace: shoulder-length, slightly wavy)
    if kind == "grace":
        R((46, 60, 194, 232), hair, 55)
        for y in (185, 215):
            E((38, y-14, 64, y+14), hair); E((176, y-14, 202, y+14), hair)
    # body
    R((36, 205, 204, 335), top, 62)
    if kind == "ethan":                                   # hoodie hood + pocket line
        E((70, 178, 170, 232), top-35, 20, 3)
        R((92, 250, 148, 262), top-30, 6)
    if kind == "asher":                                   # sweatshirt ribbed collar
        E((88, 190, 152, 228), 225, 150, 3)
    if kind == "grace":                                   # dress straps / sparkle sleeves
        E((34, 196, 84, 232), 215, LINE, 2); E((156, 196, 206, 232), 215, LINE, 2)
    R((102, 168, 138, 214), SKIN-22)                       # neck
    if kind == "ethan": E((84, 190, 156, 232), top-35, 20, 3)
    if kind == "asher": E((88, 190, 152, 228), 225, 150, 3)
    # ears
    E((50, 118, 66, 148), SKIN-10, LINE, 2); E((174, 118, 190, 148), SKIN-10, LINE, 2)
    # head
    E((55, 55, 185, 195), SKIN, LINE, 3)
    # front hair
    P = lambda pts: [(x*S, y*S) for x, y in pts]
    if kind == "ethan":                                   # short, natural, side-swept with texture
        d.polygon(P([(55,128),(52,96),(60,70),(80,50),(108,40),(140,42),(166,54),(184,80),(188,126),
                     (180,106),(166,92),(150,98),(132,86),(112,94),(92,84),(72,96),(62,112)]), fill=(hair, 255))
        for pts in ([(100,46),(108,38),(118,48)], [(130,46),(142,38),(150,52)]):
            d.polygon(P(pts), fill=(hair, 255))
    if kind == "asher":                                   # short with a soft, uneven fringe
        d.polygon(P([(55,128),(52,96),(62,68),(84,48),(120,40),(156,48),(180,70),(188,96),(186,128),
                     (176,110),(164,104),(150,110),(134,98),(118,106),(102,96),(86,108),(70,102),(62,114)]), fill=(hair, 255))
    if kind == "grace":                                   # side part, swept across
        d.pieslice([52*S, 42*S, 188*S, 176*S], 180, 360, fill=(hair, 255))
        d.polygon([(70*S, 120*S), (62*S, 100*S), (110*S, 62*S), (176*S, 108*S), (170*S, 124*S), (120*S, 84*S)], fill=(hair, 255))
        d.line([(112*S, 62*S), (122*S, 84*S)], fill=(205, 255), width=3*S)   # parting
    if kind == "grace":                                   # tiara
        d.polygon(P([(84,70),(92,40),(104,58),(120,30),(136,58),(148,40),(156,70)]), fill=(235, 255), outline=(LINE, 255), width=3*S)
        for x, y in ((92,40),(120,30),(148,40)):
            E((x-5, y-5, x+5, y+5), 120, LINE, 2)
        E((115, 54, 125, 64), 120, LINE, 2)
        def star(cx, cy, r):                              # four-point sparkle
            d.polygon(P([(cx,cy-r),(cx+r*.28,cy-r*.28),(cx+r,cy),(cx+r*.28,cy+r*.28),(cx,cy+r),
                         (cx-r*.28,cy+r*.28),(cx-r,cy),(cx-r*.28,cy-r*.28)]), fill=(235, 255), outline=(LINE, 255), width=2*S)
        star(26, 62, 16); star(214, 90, 12); star(30, 140, 9); star(210, 40, 9)
        for x in (88, 120, 152):                           # necklace
            E((x-4, 206+ (0 if x == 120 else -3), x+4, 214+(0 if x == 120 else -3)), 235, LINE, 2)
    # cheeks, eyes
    E((66, 140, 90, 158), SKIN-20); E((150, 140, 174, 158), SKIN-20)
    for x in (100, 140):
        E((x-7, 120, x+7, 138), LINE)
    # smile
    if kind == "grace":                                   # big open smile
        d.chord([96*S, 138*S, 144*S, 178*S], 0, 180, fill=(LINE, 255)); d.chord([103*S, 138*S, 137*S, 154*S], 0, 180, fill=(255, 255))
    else:
        d.arc([100*S, 140*S, 140*S, 172*S], 15, 165, fill=(LINE, 255), width=4*S)
    if kind == "ethan":                                   # glasses
        for cx in (100, 140):
            E((cx-20, 112, cx+20, 146), 255, LINE, 4) if False else d.ellipse([(cx-20)*S, 110*S, (cx+20)*S, 148*S], outline=(LINE, 255), width=4*S)
        d.line([(120*S, 126*S), (120*S, 126*S)], fill=(LINE, 255), width=4*S)
        d.line([(118*S, 126*S), (122*S, 126*S)], fill=(LINE, 255), width=4*S)
    if kind == "grace":                                   # drop earrings
        for x in (58, 182):
            d.line([(x*S, 148*S), (x*S, 160*S)], fill=(120, 255), width=2*S); E((x-6, 160, x+6, 178), 150, LINE, 2)
    # name tag
    f = ImageFont.truetype(FONT, 30*S); tw = d.textlength(name, font=f)
    x0, x1 = (W*S-tw)/2-22*S, (W*S+tw)/2+22*S
    d.rounded_rectangle([x0, 236*S, x1, 282*S], radius=23*S, fill=(35, 255), outline=(255, 255), width=3*S)
    d.text(((W*S-tw)/2, 259*S), name, font=f, fill=(255, 255), anchor="lm")
    return im.resize((W, H), Image.LANCZOS)

if __name__ == "__main__":
    kids = [avatar("Ethan", "ethan"), avatar("Grace", "grace"), avatar("Asher", "asher")]
    sheet = Image.new("L", (W*3+80, H+40), 255)
    for i, k in enumerate(kids):
        sheet.paste(k.getchannel(0), (20+i*(W+20), 20), k.getchannel(1))
    sheet.save("draft2.png")
    for k, n in zip(kids, ("ethan", "grace", "asher")): k.save(f"{n}.png")

"""Gatesboro Geminis team logo (owner, 2026-11-30: "Make them a logo"). Original design: a shield in the team's
purple and silver holding the Gemini twins glyph (two pillars joined by curved bars) with two stars for the twin stars,
and a GEMINIS banner. Writes a transparent PNG; stadiums.py paints it at midfield.
usage: python3 tools/photoreal/make_team_logo.py OUT.png [size]"""
import sys, math
from PIL import Image, ImageDraw, ImageFont

PURPLE, DARK, SILVER, SHADE, WHITE = (75, 42, 123), (38, 22, 63), (198, 202, 208), (140, 145, 152), (245, 245, 247)
SERIF = "/usr/share/fonts/truetype/dejavu/DejaVuSerif-Bold.ttf"


def star(cx, cy, r, k=0.42):
    return [(cx + (r if i % 2 == 0 else r * k) * math.sin(i * math.pi / 5), cy - (r if i % 2 == 0 else r * k) * math.cos(i * math.pi / 5)) for i in range(10)]


def logo(size=1024):
    S = 4; N = size * S; im = Image.new("RGBA", (N, N), (0, 0, 0, 0)); d = ImageDraw.Draw(im)
    s = lambda pts, k=1.0: [(N / 2 + (x - 0.5) * N * k, N * 0.47 + (y - 0.47) * N * k) for x, y in pts]
    shield = [(0.5, 0.06), (0.62, 0.1), (0.86, 0.12), (0.86, 0.5), (0.8, 0.66), (0.68, 0.8), (0.5, 0.92), (0.32, 0.8), (0.2, 0.66), (0.14, 0.5), (0.14, 0.12), (0.38, 0.1)]
    d.polygon(s(shield, 1.0), fill=DARK)
    d.polygon(s(shield, 0.94), fill=SILVER)
    d.polygon(s(shield, 0.86), fill=DARK)
    d.polygon(s(shield, 0.81), fill=PURPLE)
    # the Gemini glyph: two pillars, an upper bar bowing up at the ends, a lower bar bowing down
    w = N * 0.065; top, bot = N * 0.29, N * 0.63; xl, xr = N * 0.40, N * 0.60
    def glyph(col, grow):
        g = grow
        for x in (xl, xr): d.rectangle([x - w / 2 - g, top - g, x + w / 2 + g, bot + g], fill=col)
        for y0, sgn in ((top, -1), (bot, 1)):
            pts = []
            for i in range(41):
                t = i / 40; x = N * 0.30 + t * N * 0.40; y = y0 + sgn * (N * 0.045) * (2 * t - 1) ** 2
                pts.append((x, y))
            d.line(pts, fill=col, width=int(N * 0.045 + 2 * g), joint="curve")
            for x, y in (pts[0], pts[-1]): d.ellipse([x - N * 0.0225 - g, y - N * 0.0225 - g, x + N * 0.0225 + g, y + N * 0.0225 + g], fill=col)
    glyph(DARK, N * 0.014); glyph(SILVER, 0)
    for x in (xl, xr): d.rectangle([x - w / 2 + N * 0.012, top + N * 0.03, x - w / 2 + N * 0.022, bot - N * 0.03], fill=WHITE)   # highlight
    for cx in (xl, xr):
        d.polygon(star(cx, N * 0.195, N * 0.038), fill=DARK); d.polygon(star(cx, N * 0.195, N * 0.028), fill=WHITE)
    # banner
    by0, by1 = N * 0.72, N * 0.82
    d.polygon([(N * 0.08, by0 + N * 0.02), (N * 0.2, by0), (N * 0.2, by1), (N * 0.08, by1 + N * 0.02), (N * 0.12, (by0 + by1) / 2 + N * 0.01)], fill=SHADE)
    d.polygon([(N * 0.92, by0 + N * 0.02), (N * 0.8, by0), (N * 0.8, by1), (N * 0.92, by1 + N * 0.02), (N * 0.88, (by0 + by1) / 2 + N * 0.01)], fill=SHADE)
    d.rectangle([N * 0.17, by0 - N * 0.012, N * 0.83, by1 + N * 0.012], fill=DARK)
    d.rectangle([N * 0.18, by0, N * 0.82, by1], fill=SILVER)
    f = ImageFont.truetype(SERIF, int(N * 0.08))
    d.text((N / 2, (by0 + by1) / 2), "GEMINIS", font=f, fill=DARK, anchor="mm")
    return im.resize((size, size), Image.LANCZOS)


if __name__ == "__main__":
    logo(int(sys.argv[2]) if len(sys.argv) > 2 else 1024).save(sys.argv[1])

"""Glass City Fishmen team logo (story canon: pro basketball, home in The Glasshouse; royal blue and chrome silver,
leaping bass logo, no brand tags). Original design: a royal-blue roundel with a chrome-silver ring, a largemouth bass
leaping in an arc across a basketball, and GLASS CITY / FISHMEN lettering. Writes a transparent PNG; arena.py paints it
at centre court.
usage: python3 tools/photoreal/fishmen_logo.py OUT.png [size]"""
import math
import sys

from PIL import Image, ImageDraw, ImageFont

ROYAL, NAVY, SILVER, SHADE, WHITE, ORANGE = (18, 58, 168), (10, 26, 74), (200, 205, 212), (128, 134, 144), (246, 247, 250), (214, 104, 34)
FONT = "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"


def _arc_text(d, im, text, cx, cy, r, a0, a1, font, fill, outward=True):
    """letters spaced along an arc from angle a0 to a1 (radians, 0 = up, clockwise)"""
    n = len(text)
    for i, ch in enumerate(text):
        a = a0 + (a1 - a0) * (i + 0.5) / n
        x, y = cx + r * math.sin(a), cy - r * math.cos(a)
        g = Image.new("RGBA", (font.size * 2, font.size * 2), (0, 0, 0, 0)); gd = ImageDraw.Draw(g)
        gd.text((font.size, font.size), ch, font=font, fill=fill, anchor="mm")
        rot = -math.degrees(a) if outward else -math.degrees(a) + 180
        g = g.rotate(rot, resample=Image.BICUBIC)
        im.alpha_composite(g, (int(x - g.width / 2), int(y - g.height / 2)))


def logo(size=1024):
    S = 3; N = size * S; im = Image.new("RGBA", (N, N), (0, 0, 0, 0)); d = ImageDraw.Draw(im)
    c = N / 2
    for r, col in ((0.495, NAVY), (0.475, SILVER), (0.455, SHADE), (0.445, NAVY), (0.43, ROYAL)):
        d.ellipse([c - N * r, c - N * r, c + N * r, c + N * r], fill=col)
    d.ellipse([c - N * 0.305, c - N * 0.305, c + N * 0.305, c + N * 0.305], fill=NAVY)
    d.ellipse([c - N * 0.295, c - N * 0.295, c + N * 0.295, c + N * 0.295], fill=(30, 80, 190))
    # basketball behind the fish
    bx, by, br = c, c + N * 0.02, N * 0.17
    ball = Image.new("RGBA", (N, N), (0, 0, 0, 0)); d0 = d; d = ImageDraw.Draw(ball)
    d.ellipse([bx - br, by - br, bx + br, by + br], fill=ORANGE)
    d.line([(bx - br, by), (bx + br, by)], fill=NAVY, width=int(N * 0.008))
    d.line([(bx, by - br), (bx, by + br)], fill=NAVY, width=int(N * 0.008))
    for sx in (-1, 1):                                   # the two curved seams
        d.arc([bx + sx * br * 1.15 - br * 0.95, by - br * 0.95, bx + sx * br * 1.15 + br * 0.95, by + br * 0.95], 0, 360, fill=NAVY, width=int(N * 0.008))
    mask = Image.new("L", (N, N), 0); ImageDraw.Draw(mask).ellipse([bx - br, by - br, bx + br, by + br], fill=255)
    ball.putalpha(Image.composite(ball.getchannel("A"), Image.new("L", (N, N), 0), mask))
    im.alpha_composite(ball); d = d0
    d.ellipse([bx - br, by - br, bx + br, by + br], outline=NAVY, width=int(N * 0.01))
    # the leaping bass: body along an upward arc, open mouth at the left, forked tail at the right
    def body(t):                                   # t 0 (mouth) .. 1 (tail root): centre line on an arc
        ang = math.radians(200 - 140 * t)
        R = N * 0.2
        return c + R * math.cos(ang) * 1.05, c + N * 0.1 - R * math.sin(ang) * 0.9
    def thick(t): return N * (0.06 * math.sin(math.pi * min(1, t * 1.15)) ** 0.7 + 0.012)
    top, bot = [], []
    for i in range(41):
        t = i / 40; x, y = body(t); x2, y2 = body(min(1, t + 0.01)); dx, dy = x2 - x, y2 - y; L = math.hypot(dx, dy) or 1
        nx, ny = -dy / L, dx / L; w = thick(t)
        top.append((x + nx * w * 1.15, y + ny * w * 1.15)); bot.append((x - nx * w * 0.85, y - ny * w * 0.85))
    outline = top + bot[::-1]
    tx, ty = body(1.0); tx0, ty0 = body(0.95); ax, ay = tx - tx0, ty - ty0; L = math.hypot(ax, ay); ax, ay = ax / L, ay / L; px, py = -ay, ax
    tail = [(tx, ty), (tx + ax * N * 0.09 + px * N * 0.075, ty + ay * N * 0.09 + py * N * 0.075), (tx + ax * N * 0.05, ty + ay * N * 0.05),
            (tx + ax * N * 0.09 - px * N * 0.075, ty + ay * N * 0.09 - py * N * 0.075)]
    fin = [body(0.35), body(0.6)]; fx, fy = body(0.47)
    dors = [top[14], (fx + 0 * N, fy - N * 0.13), top[26]]
    for grow, col in ((N * 0.016, NAVY), (N * 0.007, WHITE), (0, None)):
        for poly in (outline, tail, dors):
            if col is None: continue
            P = [(x, y) for x, y in poly]
            d.polygon(P, fill=col)
            d.line(P + [P[0]], fill=col, width=int(grow * 2) + 1, joint="curve")
    d.polygon(dors, fill=SHADE); d.polygon(tail, fill=SHADE)
    d.polygon(outline, fill=(120, 140, 165))                                      # chrome-silver back (team colours)
    belly = [p for p in bot]; mid = [((a[0] + b[0]) / 2, (a[1] + b[1]) / 2) for a, b in zip(top, bot)]
    d.polygon(mid + [p for p in top][::-1], fill=(236, 238, 242))
    d.line(mid[4:36], fill=NAVY, width=int(N * 0.012))                    # lateral stripe
    mx, my = body(0.02); d.polygon([(mx, my), (mx - N * 0.06, my - N * 0.035), (mx - N * 0.055, my + N * 0.03)], fill=NAVY)  # open mouth
    ex, ey = body(0.1); d.ellipse([ex - N * 0.014, ey - N * 0.03, ex + N * 0.014, ey - N * 0.002], fill=WHITE)
    d.ellipse([ex - N * 0.007, ey - N * 0.022, ex + N * 0.007, ey - N * 0.008], fill=NAVY)
    f = ImageFont.truetype(FONT, int(N * 0.075))
    _arc_text(d, im, "GLASS CITY", c, c, N * 0.37, -1.05, 1.05, f, WHITE)
    _arc_text(d, im, "FISHMEN", c, c, N * 0.37, math.pi + 0.95, math.pi - 0.95, f, WHITE, outward=False)
    return im.resize((size, size), Image.LANCZOS)


if __name__ == "__main__":
    out = sys.argv[1]; sz = int(sys.argv[2]) if len(sys.argv) > 2 else 1024
    logo(sz).save(out); print(out)

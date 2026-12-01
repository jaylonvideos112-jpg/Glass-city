"""Freight-car graffiti sheets for the photoreal map (trains.py paints them on boxcars, hoppers, gondolas and auto racks).

Everything here is invented: the words are random syllables (checked against a block list so nothing rude or real-word
comes out), the letter styles are built from plain bold fonts bent, bounced, outlined and shadowed by code, and no
real writer's name, crew, brand or known piece is used or imitated (owner's rule: never copy art).

A sheet is an RGBA PNG covering one car side (5:1): one to three "pieces" (bubble / block letters with a two-colour
fill, highlights, a dark outline, a light cloud outline and a 3D drop shadow), small handstyle tags and throw-ups,
older half-buffed pieces under grey paint-out patches, and weathering (fade, rust chips, drips) so it reads as years
on a car rather than fresh spray. make_sheet(seed, path) writes one; sheets are cached in the work folder."""
import math
import os
import random

import numpy as np
from PIL import Image, ImageChops, ImageDraw, ImageFilter, ImageFont

_FONT_DIRS = ["/usr/share/fonts/truetype/google-fonts/ofl/archivoblack/ArchivoBlack-Regular.ttf",
              "/usr/share/fonts/truetype/google-fonts/ofl/firasans/FiraSans-Black.ttf",
              "/usr/share/fonts/truetype/google-fonts/ofl/anton/Anton-Regular.ttf",
              "/usr/share/fonts/truetype/google-fonts/Poppins-Bold.ttf",
              "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"]
_TAG_FONTS = ["/usr/share/fonts/truetype/google-fonts/ofl/firasans/FiraSans-BlackItalic.ttf",
              "/usr/share/fonts/truetype/google-fonts/Poppins-BoldItalic.ttf",
              "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"]
_BLOCK = ("FUK", "FUC", "FUQ", "SEX", "NIG", "NIGG", "KKK", "FAG", "ASS", "CUM", "TIT", "COK", "COCK", "DIK", "DIC", "HOE",
          "NAZ", "SS", "KIK", "JEW", "GAY", "PUS", "POO", "PEE", "WTF", "RAPE", "KIL", "DIE", "GUN", "ISIS", "HIT")
_CONS = "BCDFGHJKLMNPRSTVWXZ"
_VOW = "AEIOUY"
# fill / outline palettes: saturated spray colours with a dark outline and a light "cloud"
_PAL = [((235, 70, 40), (250, 190, 40)), ((40, 120, 230), (120, 220, 250)), ((140, 230, 60), (240, 250, 90)),
        ((230, 60, 150), (250, 160, 210)), ((250, 150, 30), (255, 230, 120)), ((120, 70, 200), (200, 150, 250)),
        ((30, 180, 160), (170, 250, 230)), ((235, 235, 235), (170, 170, 175)), ((200, 30, 40), (250, 120, 60))]
_OUT = [(20, 20, 25), (30, 20, 60), (10, 40, 30), (60, 10, 20)]
_CLOUD = [(250, 250, 245), (255, 240, 120), (20, 20, 25), (200, 230, 255)]


def _font(paths, size):
    for p in paths:
        if os.path.exists(p): return ImageFont.truetype(p, size)
    return ImageFont.load_default()


def word(rng, n=None):
    """an invented tag name: alternating consonant clusters and vowels, nothing on the block list, no repeats of a
    letter three times in a row"""
    while True:
        n_ = n or rng.choice((3, 4, 4, 5))
        w = ""
        c = rng.random() < 0.7
        while len(w) < n_:
            w += rng.choice(_CONS if c else _VOW); c = not c
        if rng.random() < 0.3: w = w[:-1] + rng.choice("XZKSR")
        if not any(b in w for b in _BLOCK) and not re_triple(w): return w


def re_triple(w):
    return any(w[i] == w[i + 1] == w[i + 2] for i in range(len(w) - 2))


def _letter(ch, font, fill, out, cloud, rng, hl=True):
    """one bubble letter: gradient fill, highlight strokes, dark outline, light cloud, all on its own RGBA tile"""
    S = font.size
    pad = int(S * 0.45)
    W = int(S * 1.4) + 2 * pad; H = int(S * 1.5) + 2 * pad
    m = Image.new("L", (W, H), 0); d = ImageDraw.Draw(m)
    d.text((pad, pad), ch, font=font, fill=255)
    bb = m.getbbox()
    if not bb: return None
    m = m.filter(ImageFilter.GaussianBlur(S * 0.03)).point(lambda v: 255 if v > 100 else 0)   # rounder corners
    o1 = m.filter(ImageFilter.MaxFilter(_odd(S * 0.09)))
    o2 = o1.filter(ImageFilter.MaxFilter(_odd(S * 0.08)))
    y = np.linspace(0, 1, H)[:, None]
    a, b = np.array(fill[0], float), np.array(fill[1], float)
    k = np.clip((y - bb[1] / H) / max((bb[3] - bb[1]) / H, 1e-3), 0, 1)
    if rng.random() < 0.5: k = 1 - k
    grad = (a * (1 - k[..., None]) + b * k[..., None]) * np.ones((1, W, 1))
    tile = np.zeros((H, W, 4), float)
    for msk, col in ((o2, cloud), (o1, out)):
        mm = np.asarray(msk, float)[..., None] / 255
        tile[..., :3] = tile[..., :3] * (1 - mm) + np.array(col, float) * mm; tile[..., 3:] = np.maximum(tile[..., 3:], mm * 255)
    mm = np.asarray(m, float)[..., None] / 255
    tile[..., :3] = tile[..., :3] * (1 - mm) + grad * mm
    img = Image.fromarray(tile.astype(np.uint8), "RGBA")
    img = img.crop(img.getbbox())
    bb = (bb[0] - o2.getbbox()[0], bb[1] - o2.getbbox()[1], bb[2] - o2.getbbox()[0], bb[3] - o2.getbbox()[1])
    m = m.crop(o2.getbbox()); W, H = img.size
    if hl:                                                     # white shine strokes inside the letter
        dd = ImageDraw.Draw(img)
        for _ in range(rng.randint(1, 3)):
            x = rng.uniform(bb[0], bb[2]); yy = rng.uniform(bb[1], bb[3])
            if m.getpixel((int(min(x, W - 1)), int(min(yy, H - 1)))) == 0: continue
            dd.line([(x, yy), (x + S * 0.12, yy - S * 0.08)], fill=(255, 255, 255, 230), width=max(2, S // 28))
    return img


def _odd(v):
    v = max(3, int(v)); return v if v % 2 else v + 1


def piece(rng, w, height):
    """a whole piece: letters bounced, rotated and overlapped, a 3D shadow behind, then a sine warp so it looks sprayed"""
    font = _font([rng.choice(_FONT_DIRS[:3])] + _FONT_DIRS, int(height * 0.62))
    fill = rng.choice(_PAL); out = rng.choice(_OUT); cloud = rng.choice(_CLOUD)
    if rng.random() < 0.5: fill = (fill[0], rng.choice(_PAL)[0])
    tiles = [_letter(ch, font, fill, out, cloud, rng) for ch in w]
    tiles = [t for t in tiles if t is not None]
    if not tiles: return None
    Wt = int(sum(t.width for t in tiles) * 0.72) + height; Ht = int(height * 1.6)
    canvas = Image.new("RGBA", (Wt, Ht), (0, 0, 0, 0))
    x = height * 0.2
    for i, t in enumerate(tiles):
        t = t.rotate(rng.uniform(-9, 9), resample=Image.BICUBIC, expand=True)
        s = rng.uniform(0.85, 1.15) * (1.15 if i == 0 else 1.0)
        t = t.resize((max(1, int(t.width * s)), max(1, int(t.height * s))), Image.BICUBIC)
        y = int((Ht - t.height) / 2 + rng.uniform(-0.12, 0.12) * height)
        canvas.alpha_composite(t, (int(x), max(0, y)))
        x += t.width * rng.uniform(0.74, 0.84)
    # 3D extrusion: the piece's own shape in a dark colour stepped down-right, under it
    sh = Image.new("RGBA", canvas.size, (0, 0, 0, 0))
    a = canvas.getchannel("A")
    shc = rng.choice([(15, 15, 20), (40, 20, 70), (10, 50, 90), (90, 30, 20)])
    steps = int(height * 0.06)
    for k in range(steps, 0, -1):
        layer = Image.new("RGBA", canvas.size, shc + (255,)); layer.putalpha(ImageChops.offset(a, k, k))
        sh.alpha_composite(layer)
    sh.alpha_composite(canvas)
    arr = np.asarray(sh).copy()
    ph = rng.uniform(0, 6.28); amp = height * rng.uniform(0.02, 0.06)
    for xx in range(arr.shape[1]):                                   # gentle wave along the length
        arr[:, xx] = np.roll(arr[:, xx], int(amp * math.sin(xx / max(Wt, 1) * 6.28 * rng.uniform(0.8, 1.2) + ph)), axis=0)
    out_ = Image.fromarray(arr, "RGBA")
    return out_.crop(out_.getbbox()) if out_.getbbox() else None


def tag(rng, size):
    """a quick handstyle tag: slanted italic letters squeezed together, one marker colour, a long underline swoosh"""
    w = word(rng, rng.choice((3, 4)))
    font = _font(_TAG_FONTS, size)
    col = rng.choice([(15, 15, 15), (240, 240, 240), (200, 30, 30), (30, 60, 200), (250, 200, 30), (20, 140, 60)])
    im = Image.new("RGBA", (int(size * (len(w) + 2)), int(size * 2)), (0, 0, 0, 0)); d = ImageDraw.Draw(im)
    x = size * 0.3
    for ch in w:
        d.text((x, size * 0.3 + rng.uniform(-0.12, 0.12) * size), ch, font=font, fill=col + (235,))
        x += size * rng.uniform(0.42, 0.55)
    if rng.random() < 0.7:
        y0 = size * 1.35
        pts = [(size * 0.2 + t * (x - size * 0.1), y0 + math.sin(t * 3.1) * size * 0.12 - t * size * 0.2) for t in np.linspace(0, 1, 12)]
        d.line(pts, fill=col + (235,), width=max(2, size // 12))
    im = im.transform(im.size, Image.AFFINE, (1, 0.25, -size * 0.2, 0, 1, 0), resample=Image.BICUBIC)   # slant
    return im.crop(im.getbbox()) if im.getbbox() else None


def throwup(rng, size):
    """a two-letter throw-up: fat round letters, one fill, one outline, no shadow"""
    w = word(rng, 2)
    font = _font(_FONT_DIRS, size)
    fill = rng.choice([(235, 235, 235), (230, 210, 40), (200, 200, 205), (240, 120, 180)])
    out = rng.choice(_OUT)
    tiles = [_letter(ch, font, (fill, fill), out, out, rng, hl=False) for ch in w]
    tiles = [t for t in tiles if t]
    if not tiles: return None
    im = Image.new("RGBA", (sum(t.width for t in tiles), max(t.height for t in tiles)), (0, 0, 0, 0)); x = 0
    for t in tiles: im.alpha_composite(t, (x, 0)); x += int(t.width * 0.78)
    return im.crop(im.getbbox()) if im.getbbox() else None


def _place(sheet, im, x, y):
    if im is None: return
    sheet.alpha_composite(im, (int(x), int(y)))


def make_sheet(seed, path, W=2400, H=480):
    """one car side of graffiti (see module doc); deterministic for a seed"""
    rng = random.Random(seed * 7919 + 13)
    sheet = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    # older work, half painted out with grey buff patches (railroads paint over graffiti near the reporting marks)
    for _ in range(rng.randint(0, 2)):
        old = piece(rng, word(rng), int(H * rng.uniform(0.45, 0.6)))
        if old is None: continue
        old.putalpha(old.getchannel("A").point(lambda v: int(v * 0.55)))
        _place(sheet, old, rng.uniform(0, W * 0.7), rng.uniform(0, H * 0.4))
    d = ImageDraw.Draw(sheet)
    for _ in range(rng.randint(0, 2)):
        x0 = rng.uniform(0, W * 0.85); y0 = rng.uniform(H * 0.05, H * 0.5)
        g = rng.randint(70, 120); d.rectangle([x0, y0, x0 + rng.uniform(W * 0.06, W * 0.16), y0 + rng.uniform(H * 0.2, H * 0.45)], fill=(g, g, g + 3, 255))
    # the main pieces, spread along the car
    n = rng.choice((1, 1, 2, 2, 3))
    slots = sorted(rng.uniform(0, 1) for _ in range(n))
    x = W * 0.02
    for s in slots:
        p = piece(rng, word(rng), int(H * rng.uniform(0.55, 0.8)))
        if p is None: continue
        if p.width > W * 0.6: p = p.resize((int(W * 0.6), int(p.height * W * 0.6 / p.width)), Image.BICUBIC)
        if p.height > H * 0.95: p = p.resize((int(p.width * H * 0.95 / p.height), int(H * 0.95)), Image.BICUBIC)
        xx = max(x, s * (W - p.width)); xx = min(xx, W - p.width)
        _place(sheet, p, xx, rng.uniform(H * 0.02, H - p.height))
        x = xx + p.width * 0.9
    # tags and throw-ups over and between
    for _ in range(rng.randint(2, 7)):
        t = tag(rng, int(H * rng.uniform(0.07, 0.14)))
        if t: _place(sheet, t, rng.uniform(0, W - t.width), rng.uniform(H * 0.05, H - t.height))
    for _ in range(rng.randint(0, 2)):
        t = throwup(rng, int(H * rng.uniform(0.22, 0.32)))
        if t: _place(sheet, t, rng.uniform(0, W - t.width), rng.uniform(0, H - t.height))
    # weathering: blotchy fade, rust chips punched out, a few drips
    a = np.asarray(sheet).astype(float)
    nz = np.asarray(Image.fromarray((np.random.RandomState(seed).rand(H // 16, W // 16) * 255).astype(np.uint8)).resize((W, H), Image.BICUBIC), float) / 255
    fade = rng.uniform(0.55, 0.9)
    a[..., 3] *= np.clip(fade + (nz - 0.5) * 0.6, 0.25, 1.0)
    chips = np.random.RandomState(seed + 1).rand(H, W) < rng.uniform(0.0003, 0.0012)
    chips = np.asarray(Image.fromarray((chips * 255).astype(np.uint8)).filter(ImageFilter.MaxFilter(7)), bool)
    a[..., 3][chips] = 0
    a[..., :3] = a[..., :3] * rng.uniform(0.78, 0.92) + 18                               # sun-bleached, dusty
    img = Image.fromarray(np.clip(a, 0, 255).astype(np.uint8), "RGBA")
    d = ImageDraw.Draw(img)
    src = np.asarray(img)
    for _ in range(rng.randint(3, 12)):
        x_ = rng.randrange(W); ys = np.nonzero(src[:, x_, 3] > 150)[0]
        if not len(ys): continue
        y_ = ys.max(); c_ = tuple(int(v) for v in src[y_, x_, :3])
        d.line([(x_, y_), (x_, min(H - 1, y_ + rng.uniform(H * 0.03, H * 0.15)))], fill=c_ + (200,), width=rng.choice((2, 3)))
    os.makedirs(os.path.dirname(path), exist_ok=True)
    img.save(path)
    return path


if __name__ == "__main__":                       # preview: python3 graffiti.py OUTDIR [N]
    import sys
    out = sys.argv[1]; n = int(sys.argv[2]) if len(sys.argv) > 2 else 6
    for i in range(n): print(make_sheet(i, os.path.join(out, "graf_%02d.png" % i)))

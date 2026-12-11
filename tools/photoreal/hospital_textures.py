#!/usr/bin/env python3
"""Procedural textures for the hospital room (tools/photoreal/hospital_room.py): speckled sheet-vinyl floor,
2x2 ft acoustic ceiling tiles with the T-bar grid, a pastel privacy-curtain print and a monitor screen.
usage: hospital_textures.py OUTDIR      (writes *_diff.jpg / *_nor.jpg / *_rough.jpg, 1024 px, tileable)"""
import os, sys
import numpy as np
from PIL import Image, ImageDraw, ImageFilter

N = 1024
rng = np.random.default_rng(7)

def save(out, name, diff, nor=None, rough=None):
    Image.fromarray(np.clip(diff, 0, 255).astype(np.uint8)).save(os.path.join(out, name + "_diff.jpg"), quality=92)
    if nor is not None: Image.fromarray(nor).save(os.path.join(out, name + "_nor.jpg"), quality=92)
    if rough is not None: Image.fromarray(np.clip(rough, 0, 255).astype(np.uint8)).save(os.path.join(out, name + "_rough.jpg"), quality=92)

def blur_noise(sigma, amp=1.0):
    a = rng.random((N, N)).astype(np.float32)
    im = Image.fromarray((a * 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(sigma))
    b = np.asarray(im).astype(np.float32) / 255.0
    return (b - b.mean()) / (b.std() + 1e-6) * amp

def normal_from_height(h, strength=2.0):
    gx = np.roll(h, -1, 1) - np.roll(h, 1, 1); gy = np.roll(h, -1, 0) - np.roll(h, 1, 0)
    n = np.dstack([-gx * strength, gy * strength, np.ones_like(h)])
    n /= np.linalg.norm(n, axis=2, keepdims=True)
    return ((n * 0.5 + 0.5) * 255).astype(np.uint8)

def vinyl(out):
    # warm light grey sheet vinyl, fine multi-colour chips, faint mottling, a heat-welded seam every 2 m (texture = 2 m)
    base = np.array([176, 172, 162], np.float32)
    img = np.ones((N, N, 3), np.float32) * base
    img += blur_noise(40, 4)[..., None]
    for col, frac in [((120, 118, 112), 0.012), ((235, 233, 226), 0.02), ((150, 160, 170), 0.006), ((170, 150, 130), 0.006)]:
        m = rng.random((N, N)) < frac
        img[m] = img[m] * 0.4 + np.array(col) * 0.6
    img[:, :2] *= 0.86                                     # seam
    rough = 95 + blur_noise(25, 14) + blur_noise(3, 4)     # satin, scuffed paths
    h = blur_noise(1.0, 0.05); h[:, :2] -= 0.4
    save(out, "hosp_vinyl", img, normal_from_height(h, 3.0), rough)

def ceiling(out):
    # one 0.61 m tile with fissured mineral-fibre face, bevelled edge and the white T-bar (texture = one tile)
    img = np.ones((N, N, 3), np.float32) * 226
    fis = blur_noise(1.2, 1.0)
    pits = (fis < -1.6)
    img[pits] -= 38
    img += blur_noise(12, 3)[..., None]
    h = -pits.astype(np.float32) * 0.6 + blur_noise(2, 0.08)
    e = 22                                                 # T-bar, slightly cooler white, smooth
    for sl in [np.s_[:e, :], np.s_[-e:, :], np.s_[:, :e], np.s_[:, -e:]]:
        img[sl] = [244, 245, 246]; h[sl] = 0.8
    rough = np.where(h > 0.7, 110, 235).astype(np.float32)
    save(out, "hosp_ceiling", img, normal_from_height(h, 2.5), rough)

def curtain(out):
    # pastel geometric print on off-white (hospital cubicle curtain), plus a mesh band image used at the top
    im = Image.new("RGB", (N, N), (232, 230, 222)); d = ImageDraw.Draw(im)
    cols = [(150, 190, 196), (190, 205, 170), (214, 186, 150), (165, 170, 200)]
    s = N // 8
    for i in range(8):
        for j in range(8):
            c = cols[(i * 3 + j * 5) % 4]
            x, y = i * s, j * s
            if (i + j) % 2 == 0: d.polygon([(x, y + s), (x + s // 2, y), (x + s, y + s)], fill=c)
            else: d.rectangle([x + s // 4, y + s // 4, x + 3 * s // 4, y + 3 * s // 4], outline=c, width=10)
    a = np.asarray(im).astype(np.float32) + blur_noise(0.7, 6)[..., None]
    h = blur_noise(0.8, 0.12)                              # woven texture
    save(out, "hosp_curtain", a, normal_from_height(h, 2.0), 225 + blur_noise(4, 6))

def screen(out):
    # patient monitor screen: ECG green, SpO2 cyan, pleth/resp yellow, numbers block
    W, H = 512, 384
    im = Image.new("RGB", (W, H), (6, 8, 10)); d = ImageDraw.Draw(im)
    def trace(y0, col, fn):
        pts = [(x, y0 - fn(x)) for x in range(10, 360)]
        d.line(pts, fill=col, width=3)
    ecg = lambda x: (60 if x % 90 in (40, 41) else -18 if x % 90 in (43, 44) else 8 * np.exp(-((x % 90 - 60) ** 2) / 40))
    trace(90, (60, 230, 90), ecg)
    trace(190, (70, 210, 240), lambda x: 22 * max(0, np.sin(x / 14.0)) ** 2)
    trace(290, (240, 220, 70), lambda x: 14 * np.sin(x / 30.0))
    for y, col, t in [(60, (60, 230, 90), "HR"), (160, (70, 210, 240), "SpO2"), (260, (240, 220, 70), "RR")]:
        d.text((380, y), t, fill=col)
        d.rectangle([380, y + 18, 490, y + 70], outline=col, width=2)
        for k in range(3): d.rectangle([392 + k * 30, y + 28, 412 + k * 30, y + 62], fill=col)   # chunky digits
    d.rectangle([0, 0, W - 1, 24], fill=(30, 34, 40)); d.rectangle([6, 6, 120, 18], fill=(90, 100, 110))
    im.save(os.path.join(out, "hosp_screen_diff.jpg"), quality=92)

def window_view(out):
    # West Toledo from a 4th-floor window on a grey-blue morning: sky, a treeline, house roofs, a far tower
    from PIL import ImageFont
    Wv, Hv = 1536, 768
    y = np.linspace(0, 1, Hv)[:, None]
    sky = np.dstack([170 + 40 * y, 190 + 30 * y, 214 + 16 * y]) * np.ones((1, Wv, 1))
    im = Image.fromarray(np.clip(sky, 0, 255).astype(np.uint8)); d = ImageDraw.Draw(im)
    r = np.random.default_rng(3)
    for k in range(6):                                     # soft clouds
        cx, cy, rw = r.integers(0, Wv), r.integers(40, 260), r.integers(120, 340)
        d.ellipse([cx - rw, cy - rw // 4, cx + rw, cy + rw // 4], fill=(222, 226, 232))
    im = im.filter(ImageFilter.GaussianBlur(14)); d = ImageDraw.Draw(im)
    d.rectangle([1180, 330, 1215, 520], fill=(150, 156, 166)); d.rectangle([1188, 310, 1207, 330], fill=(140, 146, 156))  # far tower
    for x in range(0, Wv, 6):                             # treeline
        h = 470 + 25 * np.sin(x / 37.0) + 18 * np.sin(x / 11.0) + r.integers(-6, 6)
        d.line([(x, h), (x, Hv)], fill=(62 + r.integers(-8, 8), 78 + r.integers(-8, 8), 52), width=7)
    x = 0
    while x < Wv:                                         # roofs poking through
        w = r.integers(90, 170); top = r.integers(540, 590)
        c = [(96, 84, 78), (70, 72, 78), (120, 104, 90)][r.integers(0, 3)]
        d.polygon([(x, top + 30), (x + w // 2, top), (x + w, top + 30), (x + w, Hv), (x, Hv)], fill=c)
        d.rectangle([x + 8, top + 34, x + w - 8, Hv], fill=(196, 190, 176) if r.random() < 0.5 else (168, 150, 130))
        x += w + r.integers(30, 120)
    d.rectangle([0, 700, Wv, Hv], fill=(88, 92, 86))      # parking lot edge
    im = im.filter(ImageFilter.GaussianBlur(1.2))
    im.save(os.path.join(out, "hosp_window_diff.jpg"), quality=90)

def whiteboard(out, fonts):
    from PIL import ImageFont
    im = Image.new("RGB", (1180, 780), (246, 246, 244)); d = ImageDraw.Draw(im)
    fb = ImageFont.truetype(os.path.join(fonts, "Inter-Bold.otf"), 46); fr = ImageFont.truetype(os.path.join(fonts, "Inter-SemiBold.otf"), 34)
    d.rectangle([0, 0, 1180, 96], fill=(22, 82, 140))
    d.text((34, 22), "MediPro Glass City Hospital", font=fb, fill=(255, 255, 255))
    rows = [("Today is", "Thursday"), ("Your nurse", "x4417"), ("Your doctor", "Trauma team"), ("Pain goal", "4 / 10"), ("Today's plan", "Rest. Walk with help.")]
    y = 140
    for k, (a, b) in enumerate(rows):
        d.text((40, y), a + ":", font=fr, fill=(22, 82, 140))
        d.text((380, y - 4), b, font=ImageFont.truetype(os.path.join(fonts, "Inter-SemiBold.otf"), 40), fill=(30, 30, 34) if k != 3 else (170, 30, 30))
        d.line([(370, y + 46), (1130, y + 46)], fill=(200, 200, 204), width=2)
        y += 118
    im.save(os.path.join(out, "hosp_whiteboard_diff.jpg"), quality=92)

if __name__ == "__main__":
    out = sys.argv[1]; os.makedirs(out, exist_ok=True)
    fonts = sys.argv[2] if len(sys.argv) > 2 else os.path.join(os.path.dirname(__file__), "..", "..", "fonts")
    vinyl(out); ceiling(out); curtain(out); screen(out); whiteboard(out, fonts)
    # window: a crop of Poly Haven's mall_parking_lot tonemapped photo (CC0) if present, else the drawn view
    src = os.path.join(out, "view_mall_parking_lot.jpg")
    if os.path.exists(src):
        im = Image.open(src); W2, H2 = im.size
        im.crop((int(W2 * 0.02), int(H2 * 0.18), int(W2 * 0.30), int(H2 * 0.62))).resize((1536, 768)).save(os.path.join(out, "hosp_window_diff.jpg"), quality=90)
    else:
        window_view(out)
    print("ok")

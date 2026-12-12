"""The phone's map for the condensed photoreal map (2026-12-12): Lake Erie (named Lake Glassmere in game) all round,
the land outline from map_layout.json (kept land and the countryside ring), the river and ponds from the chunks' water,
every road from the chunks (data/chunks via tools/dump_roads.gd), and town / neighbourhood labels from the manifest.
Writes textures/phone_map.png and source_data/phone_map.json (world-metre bounds).
usage: python3 tools/pipeline/make_phone_map_condensed.py ROADS.json [width px]"""
import json, math, os, sys
from PIL import Image, ImageDraw, ImageFont
REPO = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))
sys.path.insert(0, os.path.join(REPO, "tools", "photoreal"))
exec(open(os.path.join(REPO, "tools", "photoreal", "layout.py")).read())
D = json.load(open(sys.argv[1]))
WD = int(sys.argv[2]) if len(sys.argv) > 2 else 3600
MARGIN = 1500.0
x0, y0, x1, y1 = LAND.bounds                       # plan metres (y north)
x0 -= MARGIN; y0 -= MARGIN; x1 += MARGIN; y1 += MARGIN
gx0, gx1, gz0, gz1 = x0, x1, -y1, -y0              # game x / z (z south)
HT = int(WD * (gz1 - gz0) / (gx1 - gx0))
s = WD / (gx1 - gx0)
X = lambda x: (x - gx0) * s
Z = lambda z: (z - gz0) * s
SEA = (124, 170, 205); RING = (214, 226, 196); LANDC = (236, 232, 220); RIV = (140, 182, 214)
im = Image.new("RGB", (WD, HT), SEA); dr = ImageDraw.Draw(im)
def poly(g, fill):
    for q in (g.geoms if hasattr(g, "geoms") else [g]):
        dr.polygon([(X(x), Z(-y)) for x, y in q.exterior.coords], fill=fill)
        for h in q.interiors: dr.polygon([(X(x), Z(-y)) for x, y in h.coords], fill=SEA)
poly(LAND, RING); poly(CORE, LANDC)
for t in D["water"]:
    dr.polygon([(X(t[0]), Z(t[1])), (X(t[2]), Z(t[3])), (X(t[4]), Z(t[5]))], fill=RIV)
STY = {0: ((232, 150, 90), 5), 1: ((240, 190, 110), 4), 2: ((250, 214, 130), 3), 3: ((255, 236, 170), 3), 4: ((255, 255, 255), 2), 5: ((255, 255, 255), 1), 6: ((246, 246, 240), 1)}
for cls in (6, 5, 4, 3, 2, 1, 0):                  # minor roads first, highways on top
    col, w = STY.get(cls, STY[5])
    for r in D["roads"]:
        if r[4] == cls: dr.line([(X(r[0]), Z(r[1])), (X(r[2]), Z(r[3]))], fill=col, width=w)
man = json.load(open(os.path.join(REPO, "data", "manifest.json")))
fb = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", 15)
for p in man.get("places", []):
    if not (isinstance(p, list) and len(p) >= 4): continue
    if p[3] not in ("suburb", "town", "village", "city", "neighbourhood", "quarter"): continue
    f = fb if p[3] != "neighbourhood" else ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", 12)
    n = str(p[0]).upper(); tw = dr.textlength(n, font=f)
    dr.text((X(p[1]) - tw / 2, Z(p[2]) - 8), n, fill=(60, 60, 70), font=f, stroke_width=3, stroke_fill=(250, 250, 245))
fl = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans-Oblique.ttf", 34)
dr.text((X(gx0 + 2500), Z(gz0 + 800)), "LAKE GLASSMERE", fill=(70, 110, 150), font=fl)
im.save(os.path.join(REPO, "textures", "phone_map.png"))
json.dump({"_doc": "world-metre bounds of textures/phone_map.png (x left..right, z top..bottom); condensed photoreal map, tools/pipeline/make_phone_map_condensed.py",
           "x0": gx0, "x1": gx1, "z0": gz0, "z1": gz1, "w": WD, "h": HT}, open(os.path.join(REPO, "source_data", "phone_map.json"), "w"))
print("phone map", WD, "x", HT)

"""Build the turf grid (2026-12-11): source_data/turf_blocks.json.
Every 200 m block inside the Toledo city limits (source_data/toledo_city_limits.geojson) goes to the nearest crew anchor
in source_data/crews.json; downtown (downtown_m from the origin) and everything outside the city limits (the outskirt
towns) are nobody's turf. scripts/turf.gd reads the grid: rows top (z0) to bottom, one char per block,
'.' = nobody, 'a'.. = crew index in crews.json. Optional preview over textures/phone_map.png.
usage: python3 tools/pipeline/make_turf.py [PREVIEW.jpg]"""
import json, math, sys
LAT0, LON0, R = 41.6528, -83.5379, 6378137.0
C = math.cos(math.radians(LAT0))
D = json.load(open("source_data/crews.json"))
B = D["block_m"]
for c in D["crews"]:
    lat, lon = c["anchor"]; c["xz"] = ((lon - LON0) * math.pi / 180 * R * C, -(lat - LAT0) * math.pi / 180 * R)
G = json.load(open("source_data/toledo_city_limits.geojson"))
polys = [[(x, -y) for x, y in ring] for poly in G["coordinates"] for ring in poly[:1]]   # outer rings, game z = -north
holes = [[(x, -y) for x, y in ring] for poly in G["coordinates"] for ring in poly[1:]]
def inside(ring, x, z):
    c = False; n = len(ring)
    for i in range(n):
        x1, z1 = ring[i]; x2, z2 = ring[i - 1]
        if (z1 > z) != (z2 > z) and x < (x2 - x1) * (z - z1) / (z2 - z1) + x1: c = not c
    return c
def in_city(x, z): return any(inside(r, x, z) for r in polys) and not any(inside(r, x, z) for r in holes)
xs = [p[0] for r in polys for p in r]; zs = [p[1] for r in polys for p in r]
bx0, bx1 = math.floor(min(xs) / B), math.ceil(max(xs) / B)
bz0, bz1 = math.floor(min(zs) / B), math.ceil(max(zs) / B)
rows = []; counts = {}
for bz in range(bz0, bz1):
    row = ""
    for bx in range(bx0, bx1):
        cx, cz = (bx + .5) * B, (bz + .5) * B
        ch = "."
        if math.hypot(cx, cz) >= D["downtown_m"] and in_city(cx, cz):
            i = min(range(len(D["crews"])), key=lambda i: (D["crews"][i]["xz"][0] - cx) ** 2 + (D["crews"][i]["xz"][1] - cz) ** 2)
            ch = chr(97 + i); counts[D["crews"][i]["name"]] = counts.get(D["crews"][i]["name"], 0) + 1
        row += ch
    rows.append(row)
out = {"_doc": "made by tools/pipeline/make_turf.py from crews.json + toledo_city_limits.geojson. Block (bx,bz) covers x bx*block_m.., z bz*block_m..; rows[bz-bz0][bx-bx0]: '.' nobody, 'a'+i = crews[i].",
       "block_m": B, "bx0": bx0, "bz0": bz0, "w": bx1 - bx0, "h": bz1 - bz0, "rows": rows}
json.dump(out, open("source_data/turf_blocks.json", "w"))
for k, v in sorted(counts.items(), key=lambda kv: -kv[1]): print(f"{k:24s}{v:5d} blocks")
if len(sys.argv) > 1:
    from PIL import Image, ImageDraw, ImageFont
    M = json.load(open("source_data/phone_map.json"))
    img = Image.open("textures/phone_map.png").convert("RGB")
    sx = M["w"] / (M["x1"] - M["x0"]); sz = M["h"] / (M["z1"] - M["z0"])
    X0, X1, Z0, Z1 = bx0 * B - 800, bx1 * B + 800, bz0 * B - 800, bz1 * B + 800
    crop = img.crop((int((X0 - M["x0"]) * sx), int((Z0 - M["z0"]) * sz), int((X1 - M["x0"]) * sx), int((Z1 - M["z0"]) * sz)))
    W = 1400; crop = crop.resize((W, int(W * (Z1 - Z0) / (X1 - X0)))); s = W / (X1 - X0)
    ov = Image.new("RGBA", crop.size, (0, 0, 0, 0)); d = ImageDraw.Draw(ov)
    for j, row in enumerate(rows):
        for i, ch in enumerate(row):
            if ch == ".": continue
            col = D["crews"][ord(ch) - 97]["colour"]; col = tuple(int(col[k:k + 2], 16) for k in (1, 3, 5))
            x = ((bx0 + i) * B - X0) * s; y = ((bz0 + j) * B - Z0) * s
            d.rectangle([x, y, x + B * s, y + B * s], fill=col + (115,))
    o = Image.alpha_composite(crop.convert("RGBA"), ov); d = ImageDraw.Draw(o)
    f = ImageFont.truetype("fonts/Inter-Bold.otf", 16)
    for c in D["crews"]:
        x = (c["xz"][0] - X0) * s; y = (c["xz"][1] - Z0) * s
        d.ellipse([x - 5, y - 5, x + 5, y + 5], fill="white", outline="black")
        d.text((x + 8, y - 9), c["name"], fill="white", font=f, stroke_width=3, stroke_fill="black")
    o.convert("RGB").save(sys.argv[1], quality=88)

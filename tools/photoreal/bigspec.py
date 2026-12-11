"""Big-building photo-match (owner, 2026-12-09: "Do all of those" -> every generic building over 2,500 m2, hand-matched).

Two jobs, both reading the per-building reference folder that tools/photoreal/bigmatch_gather.py fills (outside the repo:
full-density LiDAR grid hag.npz, 0.12 m aerial, the campus_trace.py level draft, the county photo):

  python3 bigspec.py sheet N OUT.png        review sheet: aerial with the numbered LiDAR parts, the county photo, heights
  python3 bigspec.py build HAND.json LIST.json REFDIR OUTDIR
        writes one landmarks/big_<tile>_campus.json per map tile from the hand notes (HAND.json, one entry per reviewed
        building) plus the LiDAR draft: each part becomes a block at its traced height, roof colour measured from the
        aerial inside the part, walls / windows / floor height / plinth from the hand notes (per-part overrides allowed).

Hand note keys: "wall" (WALLS name, or "metal:#hex" / "block:#hex" / "eifs:#hex" / "tilt:#hex" / "clad:#hex" /
"brick:#hex" / "glass"), "win" (ribbon | punched | curtain | none | shop | high: clerestory band), "floor" (storey m),
"bay", "base" ("#hex" or WALLS name: a 1 m plinth), "parapet" (m), "roof" (flat | gable | hip | barrel | shed, with
"rise"), "parts" {index: {same keys, or "drop": true}}, "merge" [{"parts": [indices], "h", "roof", "rise", same keys}]
(one block from several LiDAR parts: a big pitched roof the levels split up), "pitched": rise (every part gets a
sloped "hipgrid" roof of that rise, walls stop at the LiDAR top minus the rise), "skip": true (leave to the general builder), "rest_h": m (height for footprint the LiDAR missed, e.g. built after 2019), "remove": true (demolished since the LiDAR: the
footprint is dropped and nothing is built), "note".
"""
import sys, os, json, math
import numpy as np

TEX = {"metal": ("box_profile_metal_sheet", 2.0), "block": ("concrete_block_wall", 2.4), "eifs": ("white_stucco", 3.0),
       "tilt": ("brushed_concrete", 4.0), "clad": ("exterior_wall_cladding", 2.0), "brick": ("brick_wall_005", 2.0),
       "stone": ("white_sandstone_bricks", 2.0)}
WIN = {"ribbon": {"style": "ribbon", "bay": 3.0, "u": [0.05, 0.95], "v": [0.35, 0.75]},
       "punched": {"style": "punched", "bay": 3.0, "u": [0.3, 0.7], "v": [0.3, 0.75]},
       "curtain": {"style": "curtain", "bay": 1.5},
       "none": {"style": "none"},
       "shop": {"style": "none", "shop": True, "gf": 4.2},
       "high": {"style": "ribbon", "bay": 4.0, "u": [0.1, 0.9], "v": [0.78, 0.92]}}


def hexrgb(h):
    h = h.lstrip("#"); return tuple((int(h[i:i + 2], 16) / 255) ** 2.2 for i in (0, 2, 4))


def wall_of(w):
    if w is None: return "precast"
    if w == "glass": return {"tex": "", "tint": [0.06, 0.08, 0.1], "size": 3.0}
    if ":" in w:
        k, h = w.split(":", 1); t, s = TEX[k]
        return {"tex": t + "_n", "tint": [round(min(1.0, v / 0.745), 3) for v in hexrgb(h)], "size": s}     # neutral copy (neutral_tex.py): tint = the colour
    return w


def aerial_meta(D, b):
    from PIL import Image
    from shapely.geometry import Polygon
    meta = {"bbox": Polygon(b["ring"]).buffer(15).bounds}      # the box bigmatch_gather.py fetched
    im = np.asarray(Image.open(os.path.join(D, "aerial.jpg")).convert("RGB"))
    return im, meta


def roof_colour(im, meta, poly):
    from shapely.geometry import Polygon
    x0, y0, x1, y1 = meta["bbox"]; H, W = im.shape[:2]; sx = W / (x1 - x0); sy = H / (y1 - y0)
    p = Polygon(poly).buffer(-1.0)
    if p.is_empty: p = Polygon(poly)
    a, b, c, d = p.bounds
    cs, rs = np.meshgrid(np.arange(int((a - x0) * sx), int((c - x0) * sx) + 1, 3), np.arange(int((y1 - d) * sy), int((y1 - b) * sy) + 1, 3))
    import shapely
    xs = x0 + (cs + 0.5) / sx; ys = y1 - (rs + 0.5) / sy
    m = shapely.contains_xy(p, xs, ys) & (cs >= 0) & (cs < W) & (rs >= 0) & (rs < H)
    if m.sum() < 5: return "#7a7a78"
    px = im[rs[m], cs[m]].astype(np.float32)
    med = np.median(px, 0)
    return "#%02x%02x%02x" % tuple(int(v) for v in med)


def sheet2(a, b, out):
    """two review sheets stacked in one picture"""
    from PIL import Image
    sheet(a, "/tmp/_s1.png"); sheet(b, "/tmp/_s2.png")
    A, B = Image.open("/tmp/_s1.png"), Image.open("/tmp/_s2.png")
    S = Image.new("RGB", (max(A.width, B.width), A.height + B.height + 6), (60, 60, 60)); S.paste(A, (0, 0)); S.paste(B, (0, A.height + 6))
    S.thumbnail((1400, 1500)); S.save(out)


def sheet(n, out):
    from PIL import Image, ImageDraw, ImageFont
    REF = os.environ.get("BIGREF", "/home/claude/gcwork/big")
    L = json.load(open(os.path.join(REF, "list.json"))); b = L[n]; D = os.path.join(REF, "%04d" % n)
    im, meta = aerial_meta(D, b); A = Image.fromarray(im); x0, y0, x1, y1 = meta["bbox"]
    sx = A.width / (x1 - x0); sy = A.height / (y1 - y0)
    dr = ImageDraw.Draw(A); ft = ImageFont.load_default(size=max(14, int(A.width / 70)))
    dj = json.load(open(os.path.join(D, "draft.json")))
    from shapely.geometry import Polygon
    for i, bl in enumerate(dj["blocks"]):
        if bl.get("area", 999) < 40: continue
        pts = [((x - x0) * sx, (y1 - y) * sy) for x, y in bl["poly"]]
        dr.line(pts + [pts[0]], fill=(255, 40, 200), width=max(2, int(A.width / 500)))
        c = Polygon(bl["poly"]).representative_point()
        dr.text(((c.x - x0) * sx, (y1 - c.y) * sy), "%d:%.0f" % (i, bl["h"]), fill=(255, 255, 0), font=ft, stroke_width=2, stroke_fill=(0, 0, 0))
    A.thumbnail((760, 640))
    lk = json.load(open(os.path.join(REF, "link.json"))).get(b["id"], [""])[0]
    ph = os.path.join(REF, "photos", lk + ".jpg")
    if not os.path.exists(ph):
        import glob as _g; cm = sorted(_g.glob(os.path.join(REF, "commons", "%04d_*.jpg" % n)))
        if cm: ph = cm[0]
    P = Image.open(ph).convert("RGB") if os.path.exists(ph) else Image.new("RGB", (512, 384), (40, 40, 40))
    P.thumbnail((520, 640))
    S = Image.new("RGB", (A.width + P.width + 10, max(A.height, P.height) + 30), (20, 20, 20))
    S.paste(A, (0, 30)); S.paste(P, (A.width + 10, 30))
    ImageDraw.Draw(S).text((6, 6), "#%d %s (%s) %d m2, %s" % (n, b["name"] or "-", b["kind"], b["area"], b["cell"]), fill=(255, 255, 255), font=ImageFont.load_default(size=18))
    S.save(out)


def build(hand_f, list_f, ref, outdir):
    from shapely.geometry import Polygon, box
    from shapely.ops import unary_union
    hand = json.load(open(hand_f)); L = {str(b["n"]): b for b in json.load(open(list_f))}
    G = "/home/claude/gcwork/rows"
    tiles = {}
    for n, hn in hand.items():
        if hn.get("skip"): continue
        b = L[n]; D = os.path.join(ref, "%04d" % int(n))
        dj = json.load(open(os.path.join(D, "draft.json"))); im, meta = aerial_meta(D, b)
        cell = b["cell"]; tb = json.load(open(os.path.join(G, cell, "study.json")))["bbox"]
        T = tiles.setdefault(cell, {"key": "big_" + cell, "name": "Big buildings, %s" % cell, "centre": [(tb[0] + tb[2]) / 2, (tb[1] + tb[3]) / 2],
                                    "per_block_ground": True, "replaces_buildings": [], "blocks": []})
        T["replaces_buildings"].append(b["id"])
        if hn.get("remove"): continue
        parts = dict(hn.get("parts", {}))
        blocks = list(dj["blocks"])
        for mg in hn.get("merge", []):
            ps = [Polygon(blocks[k]["poly"]).buffer(0.6) for k in mg["parts"]]
            u = unary_union(ps).buffer(-0.6)
            if u.geom_type != "Polygon": u = max(u.geoms, key=lambda g: g.area)
            u = u.simplify(0.4)
            for k in mg["parts"]: parts[str(k)] = {"drop": True}
            parts[str(len(blocks))] = {k: v for k, v in mg.items() if k != "parts"}
            blocks.append({"poly": [list(c) for c in u.exterior.coords][:-1], "h": mg.get("h", max(blocks[k]["h"] for k in mg["parts"])), "area": u.area})
        cover = unary_union([Polygon(x["poly"]).buffer(0.5) for k, x in enumerate(blocks)
                             if x.get("area", 999) >= 40 and not parts.get(str(k), {}).get("drop")] or [Polygon()])   # dropped parts (trees) do not cover
        rest = Polygon(b["ring"]).buffer(0).difference(cover).buffer(-1.0).buffer(1.0)    # footprint the LiDAR parts missed
        if not hn.get("no_rest"):
            import numpy as _np, shapely as _sh
            hz = _np.load(os.path.join(D, "hag.npz")); HG = hz["hag"]; hx0, hy0, hc = float(hz["x0"]), float(hz["y0"]), float(hz["cell"])
            for g in getattr(rest, "geoms", [rest]):
                if g.is_empty or g.area < 150: continue
                a_, b_, c_, d_ = g.bounds; xs_, ys_ = _np.meshgrid(_np.arange(a_, c_, hc), _np.arange(b_, d_, hc))
                m_ = _sh.contains_xy(g, xs_, ys_); ci = ((xs_ - hx0) / hc).astype(int); ri = ((ys_ - hy0) / hc).astype(int)
                ok_ = m_ & (ci >= 0) & (ri >= 0) & (ci < HG.shape[1]) & (ri < HG.shape[0])
                v_ = HG[ri[ok_], ci[ok_]] if ok_.any() else _np.array([])
                v_ = v_[v_ > 2.0]
                hh_ = hn.get("rest_h") or (float(_np.median(v_)) if len(v_) > 20 else (b.get("h") or 6.0))
                g = g.simplify(0.4)
                if g.geom_type != "Polygon": continue
                blocks.append({"poly": [list(c) for c in g.exterior.coords][:-1], "h": round(min(hh_, 60.0), 1), "area": g.area, "rest": True})
        for i, bl in enumerate(blocks):
            po = parts.get(str(i), {})
            if po.get("drop") or bl.get("area", 999) < 40: continue
            if not po and not bl.get("rest") and Polygon(bl["poly"]).buffer(-2.0).is_empty: continue     # LiDAR sliver (sawtooth edge, parapet): no wall of its own
            o = dict(hn); o.update(po)
            hh = po.get("h", bl["h"])
            if hn.get("pitched") and "roof" not in po and "h" not in po:
                o["roof"] = "hipgrid"; o["rise"] = hn["pitched"]; hh = max(3.0, bl["h"] - hn["pitched"])
            blk = {"name": "%s part %d %.1f m" % (b["name"] or "big %s" % n, i, bl["h"]), "poly": bl["poly"], "h": round(hh, 2)}
            if bl.get("holes"): blk["holes"] = bl["holes"]
            blk["wall"] = wall_of(o.get("wall"))
            w = dict(WIN[o.get("win", "punched")])
            if "bay" in o: w["bay"] = o["bay"]
            blk["windows"] = w
            blk["floor"] = o.get("floor", 4.0)
            if o.get("base"):
                bs = o["base"]; blk["base"] = {"h": 1.0, "wall": wall_of("tilt:" + bs) if bs.startswith("#") else wall_of(bs)}
            blk["parapet"] = o.get("parapet", 0.8)
            rt = o.get("roof", "flat"); rf = {"type": rt, "color": roof_colour(im, meta, bl["poly"]), "rtu": int(min(12, Polygon(bl["poly"]).area / 600))}
            if o.get("wall") == "greenhouse":                  # glass houses: milky glazed walls and a glazed ridged roof, no rooftop units
                blk["wall"] = {"tex": "", "tint": [0.78, 0.82, 0.8], "size": 3.0}; blk["windows"] = {"style": "curtain", "bay": 3.0}
                blk["h"] = round(min(blk["h"], 3.5), 2); blk["parapet"] = 0.0
                rf = {"type": "hipgrid", "rise": 1.6, "pitch": 0.6, "glazed": True, "rtu": 0}
            if rt != "flat": rf["rise"] = o.get("rise", 2.0); rf["rtu"] = 0
            blk["roof"] = rf
            T["blocks"].append(blk)
    os.makedirs(outdir, exist_ok=True)
    for cell, T in tiles.items():
        json.dump(T, open(os.path.join(outdir, "big_%s_campus.json" % cell.replace("+", "p").replace("-", "m")), "w"), indent=0)
    print(len(tiles), "tiles,", sum(len(t["blocks"]) for t in tiles.values()), "blocks")


if __name__ == "__main__":
    if sys.argv[1] == "sheet": sheet(int(sys.argv[2]), sys.argv[3])
    elif sys.argv[1] == "sheet2": sheet2(int(sys.argv[2]), int(sys.argv[3]), sys.argv[4])
    else: build(*sys.argv[2:6])

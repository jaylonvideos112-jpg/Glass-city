"""Turn a LiDAR block draft (campus_trace.py) into a campus JSON for campus.py, with each block dressed by its
height class (one storey: ribbon windows; two / three storeys: punched windows per floor; tall and big: gym or
auditorium with high clerestory or none), in the school's own wall, plinth and roof colours from a small style
file. Extra hand blocks (stage houses, entrance drums, pitched roofs...) and research notes come from the style too.
usage: python3 tools/photoreal/auto_campus.py DRAFT.json STYLE.json OUT_campus.json"""
import sys, json
from shapely.geometry import Polygon


def main():
    D = json.load(open(sys.argv[1])); S = json.load(open(sys.argv[2])); OUT = sys.argv[3]
    wall = S.get("wall", {"tex": "brick_wall_001", "tint": [0.8, 0.6, 0.48], "size": 2.0})
    base = S.get("base", {"h": 0.9, "wall": {"tex": "concrete_wall_008", "tint": [0.8, 0.77, 0.7], "size": 2.5}})
    roofc = S.get("roof_color")
    blocks = []
    drop = set(S.get("drop", []))
    for i, b in enumerate(D["blocks"]):
        if i in drop or b["area"] < S.get("min_area", 40): continue
        h = b["h"] + S.get("h_add", 0.0); A = b["area"]; o = S.get("override", {}).get(str(i), {})
        if h < 6.6:
            kind = {"windows": {"style": "ribbon", "bay": 3.0}, "floor": h, "roof": {"type": "flat", "rtu": max(1, int(A / 600))}}
        elif h < 11.2 or A < 500:
            fl = h / max(1, round(h / 4.1))
            kind = {"windows": {"style": "punched", "bay": S.get("bay", 3.3), "u": [0.18, 0.82], "v": [0.3, 0.78]}, "floor": round(fl, 2), "roof": {"type": "flat", "rtu": max(1, int(A / 500))}}
        else:
            kind = {"windows": {"style": "ribbon", "v": [0.8, 0.93], "gf": h - 2.6, "bay": 4.0}, "floor": 4.0, "roof": {"type": "flat", "rtu": max(1, int(A / 700))}}
        blk = {"name": o.get("name", "draft %d (%.1f m)" % (i, h)), "poly": b["poly"], "h": round(h, 1), "wall": o.get("wall", wall), "base": base}
        if b.get("holes"): blk["holes"] = b["holes"]
        blk.update(kind)
        if roofc: blk["roof"]["color"] = roofc
        for k, v in o.items():
            if k != "name": blk[k] = v
        blocks.append(blk)
    # hand blocks cut their own space out of the LiDAR blocks (a dome or drum replaces whatever the trace put there)
    from shapely.geometry import Point
    cut = None
    for e in S.get("extra_blocks", []):
        g = Point(*e["circle"][:2]).buffer(e["circle"][2] + 0.3, 48) if "circle" in e else Polygon(e["poly"]).buffer(0.3)
        cut = g if cut is None else cut.union(g)
    if cut is not None:
        kept = []
        for blk in blocks:
            p_ = Polygon(blk["poly"], blk.get("holes", [])).buffer(0).difference(cut)
            for g in (p_.geoms if hasattr(p_, "geoms") else [p_]):
                if g.geom_type != "Polygon" or g.area < 25: continue
                nb = dict(blk); nb["poly"] = [[round(x, 1), round(y, 1)] for x, y in list(g.exterior.coords)[:-1]]
                nb["holes"] = [[[round(x, 1), round(y, 1)] for x, y in list(r.coords)[:-1]] for r in g.interiors]
                if not nb["holes"]: nb.pop("holes")
                kept.append(nb)
        blocks = kept
    blocks += S.get("extra_blocks", [])
    C = {"key": S["key"], "name": S["name"], "game_name": S.get("game_name", ""), "_research": S.get("_research", ""),
         "centre": S["centre"], "replaces_buildings": S.get("replaces_buildings", []), "blocks": blocks,
         "entrances": S.get("entrances", []), "signs": S.get("signs", []), "flagpoles": S.get("flagpoles", []), "fields": S.get("fields", [])}
    json.dump(C, open(OUT, "w"), indent=1)
    print(OUT, len(blocks), "blocks")


if __name__ == "__main__":
    main()

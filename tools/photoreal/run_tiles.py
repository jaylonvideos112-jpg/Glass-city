"""Builds the photoreal map tile by tile, nonstop (owner, 2026-11-29: "don't ask me just keep making new areas of Toledo
until it's completely finished").

usage: python3 tools/photoreal/run_tiles.py WORK [max_tiles]
  Grid: 1800 x 2100 m tiles anchored on East Toledo tile ET1 (x 650, y -1400), covering Toledo (i -8..3, j -3..4),
  done nearest-downtown first. Per tile: extract_area.py -> build_downtown.py with one street-level preview camera
  (fast path: fine clutter / grass only near the camera) -> preview JPG; tiles with almost no buildings (river, lake,
  fields) are marked empty. The .blend is deleted after the preview (disk is tight; any tile is rebuilt with one
  command). Progress: tools/photoreal/tiles_status.json (committed), previews: WORK/photoreal/tiles/T_i_j.jpg."""
import sys, os, json, math, time, subprocess
from shapely.geometry import LineString, Point

WORK = os.path.abspath(sys.argv[1]); MAXT = int(sys.argv[2]) if len(sys.argv) > 2 else 999
REPO = os.path.join(WORK, "proj"); T = os.path.join(WORK, "photoreal", "tiles"); os.makedirs(T, exist_ok=True)
STATUS = os.path.join(REPO, "tools", "photoreal", "tiles_status.json")
TW, TH, AX, AY = 1800, 2100, 650, -1400
st = json.load(open(STATUS)) if os.path.exists(STATUS) else {}
# the Toledo grid first (i -8..3, j -3..4), then outward over the whole game map (data/manifest.json bbox: x -31.4..24.8 km,
# y -15.3..21.9 km), tiles with no game chunk skipped
IR = range(-18, 14) if os.environ.get("TILES_ALL") else range(-8, 4)
JR = range(-7, 11) if os.environ.get("TILES_ALL") else range(-3, 5)
order = sorted(((i, j) for i in IR for j in JR), key=lambda t: (not (-8 <= t[0] <= 3 and -3 <= t[1] <= 4),
               (t[0] * TW + TW / 2 - 300) ** 2 + (t[1] * TH + TH / 2 - 300) ** 2))
try:
    _ch = set(tuple(c) for c in json.load(open(os.path.join(REPO, "data", "manifest.json")))["chunks"])
except Exception:
    _ch = None


def has_game_land(bb):
    if not _ch: return True
    return any((cx, cy) in _ch for cx in range(int(bb[0] // 200), int(bb[2] // 200) + 1) for cy in range(int(-bb[3] // 200), int(-bb[1] // 200) + 1)) \
        or any((cx, cy) in _ch for cx in range(int(bb[0] // 200), int(bb[2] // 200) + 1) for cy in range(int(bb[1] // 200), int(bb[3] // 200) + 1))


def save():
    json.dump(st, open(STATUS, "w"), indent=1, sort_keys=True)


def camera(area_json):
    """a street-level view near the tile centre: on a named street with buildings close by, looking down it"""
    D = json.load(open(area_json)); x0, y0, x1, y1 = D["bbox"]; cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
    best = None
    for r in D["roads"]:
        if r["tags"].get("highway") not in ("residential", "tertiary", "secondary", "primary", "unclassified"): continue
        ls = LineString(r["pts"])
        if ls.length < 80: continue
        d = ls.distance(Point(cx, cy))
        if best is None or d < best[0]: best = (d, ls)
    if best is None: return None
    ls = best[1]; d0 = ls.project(Point(cx, cy)); d0 = min(max(d0, 0), ls.length - 60)
    a, b = ls.interpolate(d0), ls.interpolate(d0 + 60)
    ux, uy = (b.x - a.x) / 60, (b.y - a.y) / 60
    return "%.1f,%.1f,1.7:%.1f,%.1f,2.4" % (a.x - uy * 2.5, a.y + ux * 2.5, b.x, b.y)


done = 0
for i, j in order:
    key = "T_%d_%d" % (i, j)
    if st.get(key, {}).get("state") in ("done", "empty"): continue
    if done >= MAXT: break
    bb = [AX + i * TW, AY + j * TH, AX + (i + 1) * TW, AY + (j + 1) * TH]
    if not has_game_land(bb):
        st[key] = {"tile": [i, j], "bbox": bb, "state": "empty", "note": "outside the game map"}; save(); continue
    st[key] = {"tile": [i, j], "bbox": bb, "state": "running", "t0": time.strftime("%Y-%m-%d %H:%M")}; save()
    aj = os.path.join(T, key + ".json"); t0 = time.time()
    if not os.path.exists(aj):
        r = subprocess.run(["python3", os.path.join(REPO, "tools/photoreal/extract_area.py"), WORK] + [str(v) for v in bb] + [aj],
                           capture_output=True, text=True, timeout=3600)
        if r.returncode != 0:
            st[key].update(state="error", err=r.stderr[-600:]); save(); continue
    nb = len(json.load(open(aj))["buildings"])
    st[key]["buildings_osm"] = nb
    nr = len(json.load(open(aj))["roads"])
    if nb < 5 and nr < 5:
        st[key].update(state="empty", note="no buildings or roads (water / open land)"); os.remove(aj); save(); continue
    cam = camera(aj); png = os.path.join(T, key + ".png"); blend = os.path.join(T, key + ".blend")
    args = [os.path.join(WORK, "bpyenv/bin/python"), os.path.join(REPO, "tools/photoreal/build_downtown.py"), "--", aj, WORK, blend]
    log = os.path.join(T, key + ".log")
    # preview settings, lighter on each retry (a big render can run the 7 GB machine out of memory)
    for det, gr_, tex in (("120", "25", "1024"), ("60", "10", "512"), ("30", "0", "256"), ("30", "0", "norender")):
        a2 = list(args)
        if cam: a2 += ["render=" + png, "cam=" + cam, "cam_ground=1", "lens=26", "samples=24", "res=960x540", "detail_r=" + det,
                       "grass_r=" + gr_, "grass=" + ("0" if gr_ == "0" else "1"), "tex_limit=" + (tex if tex != "norender" else "256")]
        if tex == "norender": a2 += ["norender=1"]     # last resort on very dense tiles: build and save, no preview
        with open(log, "w") as lf:
            r = subprocess.run(a2, stdout=lf, stderr=subprocess.STDOUT, timeout=5400,
                               preexec_fn=lambda: open("/proc/self/oom_score_adj", "w").write("1000"))   # OOM kills the build, not the runner
        txt = open(log).read()
        if r.returncode == 0 or "saved" not in txt: break
    stats = {k: v for k, v in (ln.split(" ", 1) for ln in txt.splitlines() if ln.split(" ", 1)[0] in
             ("buildings", "trees", "lamps", "litter", "FARTA", "wire", "landmarks") and " " in ln)}
    if os.path.exists(blend): os.remove(blend)
    for f in os.listdir(T):
        if f.endswith(".blend1"): os.remove(os.path.join(T, f))
    if r.returncode == 0 and "saved" in txt:
        if os.path.exists(png):
            from PIL import Image
            Image.open(png).convert("RGB").save(png[:-4] + ".jpg", quality=82); os.remove(png)
        st[key].update(state="done", minutes=round((time.time() - t0) / 60, 1), stats=stats, cam=cam)
        open(log, "w").write("\n".join(txt.splitlines()[-40:]))
    else:
        st[key].update(state="error", err=txt[-800:])
    save(); done += 1
print("tiles this run", done)

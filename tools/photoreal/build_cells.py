"""Build the condensed photoreal map area by area (owner, 2026-12-04: "I want you to build before you go to next area").

For every 1 km cell that touches the kept land (layout.py: the 1:1 main map and the moved town cores), in order
(the East Side first: "I want east side to be fully accurate"), and for each kept piece in it:
  1. study the cell if it has no study yet (row_cell.py ROW COL --no-render: LiDAR, aerial, OSM, water);
  2. build it photoreal, clipped to the kept land, and save the slim cell file WORK/cells/rRR_cCCC[_piece].blend
     (slim.py: no horizon surroundings, shared models linked from WORK/photoreal/lib);
  3. render one check picture (oblique aerial from the cell's south-west corner) to WORK/cells/check/;
  4. record it in tools/photoreal/cells_status.json (piece, offset, size, seconds, date), then go on to the next cell.
After the map cells come the countryside ring cells (ring_plan.py: WORK/ring/index.json), built 100 km east of their place
with the blended ring ground (ground=) and the ring's countryside plan (cs_plan=).
Cells already in cells_status.json are skipped, so the loop can be stopped and restarted any time.
usage: python3 tools/photoreal/build_cells.py [WORK] [--only rRR_cCCC,...] [--limit N] [--no-check] [--worker NAME (a second builder running at the same time: own scratch file)]"""
import json, os, subprocess, sys, time, math, datetime

HERE = os.path.dirname(os.path.abspath(__file__)); REPO = os.path.join(HERE, "..", "..")
WORK = next((a for a in sys.argv[1:] if a.startswith("/")), "/home/claude/gcwork")
BPY = os.path.join("/home/claude/bpyenv/bin/python")
ROWS = json.load(open(os.path.join(HERE, "map_rows.json")))
STATUS = os.path.join(HERE, "cells_status.json")
from shapely.geometry import box
exec(open(os.path.join(HERE, "layout.py")).read())


def bbox(r, c):
    y1 = ROWS["north"] - (r - 1) * ROWS["band"]
    return (c * 1000.0, y1 - ROWS["band"], c * 1000.0 + 1000.0, y1)


def cells():
    out = []
    for r in range(1, 31):
        for c in range(-26, 23):
            for name, clip, off in piece_for(bbox(r, c)):
                out.append((r, c, name, off, clip.area))
    def key(t):
        r, c, name, off, a = t
        es = name == "main" and 0 <= c <= 5 and 5 <= r <= 13     # East Toledo, Oregon's town, Northwood first
        east = name == "main" and c >= 0
        return (0 if es else 1 if east else 2 if name == "main" else 3, r, -c if east else c)
    out = sorted(out, key=key)
    ri = os.path.join(WORK, "ring", "index.json")              # then the countryside ring (ring_plan.py), last
    if os.path.exists(ri):
        out += [(None, None, "ring", (-100000.0, 0.0), c["kept_m2"], c) for c in json.load(open(ri))]
    return out


def tag(r, c, name, extra=None):
    if name == "ring": return extra["tag"]
    t = "r%02d_c%+03d" % (r, c)
    return t if name == "main" else t + "_" + name.split()[0].lower()


def main():
    st = json.load(open(STATUS)) if os.path.exists(STATUS) else {}
    only = next((a.split(",") for a in sys.argv[1:] if "," in a or a.startswith("r") and "_c" in a), None)
    limit = int(sys.argv[sys.argv.index("--limit") + 1]) if "--limit" in sys.argv else 10 ** 9
    os.makedirs(os.path.join(WORK, "cells", "check"), exist_ok=True)
    done = 0
    for item in cells():
        r, c, name, off, a = item[:5]; ring = item[5] if len(item) > 5 else None
        t = tag(r, c, name, ring)
        if (t in st and st[t].get("ok")) or (only and t not in only): continue
        if done >= limit: break
        t0 = time.time()
        cd = os.path.join(WORK, "ring", t) if ring else os.path.join(WORK, "rows", "r%02d_c%+03d" % (r, c))
        if not ring and not os.path.exists(os.path.join(cd, "area.json")):
            subprocess.run(["python3", os.path.join(HERE, "row_cell.py"), str(r), str(c), "--no-render"], cwd=REPO, timeout=3600)
        x0, y0, x1, y1 = (ring["x0"] + 100000.0, ring["y0"], ring["x0"] + 101000.0, ring["y0"] + 1000.0) if ring else bbox(r, c); cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
        out = os.path.join(WORK, "cells", t + ".blend"); pic = os.path.join(WORK, "cells", "check", t + ".jpg")
        args = [BPY, os.path.join(HERE, "build_downtown.py"), "--", os.path.join(cd, "area.json"), WORK, os.path.join(WORK, "cells", "_preview%s.blend" % ("_" + sys.argv[sys.argv.index("--worker") + 1] if "--worker" in sys.argv else "")),
                "piece=" + name, "cell_out=" + out]
        if ring: args += ["ground=" + os.path.join(WORK, "map", "ring_ground.npz"), "cs_plan=" + os.path.join(WORK, "ring", "ring_plan.json")]
        if "--no-check" not in sys.argv:
            args += ["render=" + pic.replace(".jpg", ".png"), "cam=%.0f,%.0f,260:%.0f,%.0f,0" % (x0 - 150, y0 - 250, cx, cy), "lens=30", "res=960x540", "samples=16"]
        log = open(os.path.join(WORK, "cells", t + ".log"), "w")
        rc = subprocess.run(args, cwd=REPO, stdout=log, stderr=subprocess.STDOUT, env=dict(os.environ, GC_NO_CROWD="1"), timeout=5400).returncode
        ok = rc == 0 and os.path.exists(out) and os.path.getmtime(out) >= t0   # a failed build must not pass on an old file
        if os.path.exists(pic.replace(".jpg", ".png")):
            subprocess.run(["python3", "-c", "import cv2,sys;cv2.imwrite(sys.argv[2],cv2.imread(sys.argv[1]),[1,88])", pic.replace(".jpg", ".png"), pic])
            os.remove(pic.replace(".jpg", ".png"))
        import fcntl; _lk = open(STATUS + ".lock", "w"); fcntl.flock(_lk, fcntl.LOCK_EX)   # builders take turns: no lost entries
        st = json.load(open(STATUS)) if os.path.exists(STATUS) else {}
        st[t] = {**({"x0": ring["x0"], "y0": ring["y0"]} if ring else {}), "row": r, "col": c, "piece": name, "offset": list(off), "kept_m2": round(a), "ok": ok, "rc": rc,
                 "mb": round(os.path.getsize(out) / 1e6, 1) if ok else 0, "seconds": round(time.time() - t0),
                 "date": datetime.date.today().isoformat()}
        _tmp = STATUS + ".%d.tmp" % os.getpid(); json.dump(st, open(_tmp, "w"), indent=0, sort_keys=True); os.replace(_tmp, STATUS)   # own temp per builder
        fcntl.flock(_lk, fcntl.LOCK_UN); _lk.close()
        print("[%s] %s %s %.0fs %s MB" % (time.strftime("%H:%M"), t, "ok" if ok else "FAILED rc=%s" % rc, time.time() - t0, st[t]["mb"]), flush=True)
        done += 1


if __name__ == "__main__":
    if "--list" in sys.argv:
        L = cells(); print(len(L), "pieces"); [print(tag(*it[:3], it[5] if len(it) > 5 else None), round(it[4] / 1e6, 2)) for it in L[-5:]]
    else:
        main()

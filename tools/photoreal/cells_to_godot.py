"""Convert many photoreal cells for the game and keep data/photoreal/index.json current (2026-12-11).
For each cell: cell_to_godot.py (Blender) writes the .glb, the placed-model .json and any new lib models; the .glb is then
packed to .glbz with Godot's zstd (tools/pack_glbz.gd, about 1/3 the size) and the .glb deleted. Cells already converted
are skipped, so the run can be stopped and restarted. Order: the given --only list, else the East Side first (as the build).
usage: python3 tools/photoreal/cells_to_godot.py [--only rRR_cCCC,...] [--rows A-B] [--cols A-B] [--limit N] [--budget SECONDS] [--min-free-gb G] [--index-only]
--budget stops before starting a cell once that many seconds have passed; --min-free-gb (default 1.5) stops when the disk gets that full."""
import json, os, re, subprocess, sys, time
HERE = os.path.dirname(os.path.abspath(__file__)); REPO = os.path.abspath(os.path.join(HERE, "..", ".."))
WORK = "/home/claude/gcwork"; OUT = os.path.join(REPO, "data", "photoreal")
BPY = "/home/claude/bpyenv/bin/python"; GODOT = "/home/claude/Godot_v4.3-stable_linux.x86_64"
args = sys.argv[1:]
def opt(k, d=None):
    return args[args.index(k) + 1] if k in args else d
status = json.load(open(os.path.join(HERE, "cells_status.json")))

def write_index():
    """index.json: every converted cell with bounds and its piece's offset [dx, dy, dz] (dz = the height step that
    lines a moved town's ground up with its new neighbours, WORK/map/offsets.json from assemble.py)."""
    offp = os.path.join(WORK, "map", "offsets.json")
    offs = json.load(open(offp)) if os.path.exists(offp) else {}
    cells = []
    for f in sorted(os.listdir(os.path.join(OUT, "cells"))):
        if not f.endswith(".json"): continue
        nm = f[:-5]
        if not os.path.exists(os.path.join(OUT, "cells", nm + ".glbz")): continue
        j = json.load(open(os.path.join(OUT, "cells", f)))
        off = list(j["offset"])
        if j["piece"] in offs: off = [offs[j["piece"]][0], offs[j["piece"]][1], offs[j["piece"]][2]]
        cells.append({"cell": nm, "bounds_game": [round(v, 1) for v in j["bounds_game"]], "offset": off, "piece": j["piece"], "tris": j["tris"], "glb": j["glb"]})
    json.dump({"_doc": "photoreal cells converted for the game (tools/photoreal/cells_to_godot.py); read by scripts/photoreal_map.gd", "cells": cells},
              open(os.path.join(OUT, "index.json"), "w"), indent=0)
    return len(cells)

if "--index-only" in args:
    print(write_index(), "cells in index"); sys.exit()
names = [n for n in status if status[n].get("ok")]
if opt("--only"): names = opt("--only").split(",")
else:
    def key(n):
        r = status[n]["row"] if status[n]["row"] is not None else 99; c = status[n]["col"] if status[n]["col"] is not None else 99
        es = status[n]["piece"] == "main" and 0 <= c <= 5 and 5 <= r <= 13
        return (0 if es else 1 if status[n]["piece"] == "main" else 2 if status[n]["piece"] != "ring" else 3, r, c)
    names.sort(key=key)
if opt("--rows"):
    a, b = map(int, opt("--rows").split("-")); names = [n for n in names if status[n]["row"] is not None and a <= status[n]["row"] <= b]
if opt("--cols"):
    a, b = map(int, opt("--cols").split("-")); names = [n for n in names if status[n]["col"] is not None and a <= status[n]["col"] <= b]
limit = int(opt("--limit", 100000)); done = 0
budget = float(opt("--budget", 1e9)); start = time.time()
min_free = float(opt("--min-free-gb", 1.5))
import shutil
os.makedirs(os.path.join(OUT, "cells"), exist_ok=True)
for nm in names:
    if done >= limit or time.time() - start > budget: break
    if shutil.disk_usage(OUT).free / 1e9 < min_free: print("disk nearly full, stopping"); break
    if os.path.exists(os.path.join(OUT, "cells", nm + ".glbz")): continue
    blend = os.path.join(WORK, "cells", nm + ".blend")
    if not os.path.exists(blend): print("missing", blend); continue
    t = time.time()
    r = subprocess.run([BPY, "-I", os.path.join(HERE, "cell_to_godot.py"), "--", blend, OUT, WORK], capture_output=True, text=True)
    line = [l for l in r.stdout.splitlines() if l.startswith("[cell_to_godot]")]
    glb = os.path.join(OUT, "cells", nm + ".glb")
    if r.returncode != 0 or not line:
        print("FAILED", nm, r.stderr[-800:]); continue
    if os.path.exists(glb):
        subprocess.run([GODOT, "--headless", "-s", os.path.join(REPO, "tools", "pack_glbz.gd"), "--", glb, glb + "z"], capture_output=True)
        os.remove(glb)
    else:   # nothing of its own (only placed models): an empty marker keeps the index happy
        open(glb + "z", "wb").close()
    done += 1
    print(line[0], f"(total {time.time()-t:.0f} s)", flush=True)
    write_index()
print(write_index(), "cells in index")

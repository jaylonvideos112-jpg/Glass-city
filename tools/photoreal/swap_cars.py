"""Swap the old low-poly fleet cars in built map cells for the photocar fleet, in place (no cell rebuild).

usage: bpyenv/bin/python -I tools/photoreal/swap_cars.py -- WORK [CELL.blend ...] [--worker N/M]

Every parked car in a cell is a collection instance of an old fleet model (src_car_<model>_<paint>, from the glbs in
assets/models/fleet, front +Y). Each becomes an instance of a map car from tools/photoreal/map_cars.py
(WORK/photoreal/lib/src_fleet_<model>.blend, front +X, so the instance turns +90 degrees), picked by its real Toledo
traffic share from a stable set of at most 24 models per cell (memory) (fleet_map.json) among models no more than 0.35 m longer than the old car (the kerb spacing was laid
out for the old length); in a cell where most old cars are Overmarks (the Jeep plant's output lots) those stay Overmark. The pick is seeded by the
cell and object name, so a re-run gives the same cars. Paint and dirt come from each instance (Object Info Random).
Freight cars (src_car_boxcar_* etc.) are left alone. A swapped cell gets scene["gc_fleet"] = 1 and is skipped later.
With no CELL arguments it does every WORK/cells/*.blend (except _preview*); --worker N/M takes every M-th from N.
"""
import bpy, sys, os, json, math, re, random, glob, zlib

argv = sys.argv[sys.argv.index("--") + 1:]
WORK = argv[0]
worker = None
if "--worker" in argv:
    i = argv.index("--worker"); worker = tuple(int(x) for x in argv[i + 1].split("/")); argv = argv[:i] + argv[i + 2:]
cells = argv[1:] or sorted(f for f in glob.glob(os.path.join(WORK, "cells", "*.blend")) if not os.path.basename(f).startswith("_"))
if worker: cells = cells[worker[0]::worker[1]]
LIB = os.path.join(WORK, "photoreal", "lib")
META = json.load(open(os.path.join(LIB, "fleet_map.json")))
OLD = {"bulward_haul", "bulward_haul_02", "corvane_drifter", "corvane_dutchess", "corvane_stockman", "corvane_stockman_99",
       "halden_fairway", "halden_workhorse", "halden_workhorse_04", "overmark_freedom", "overmark_ridgeback",
       "overmark_ridgeback_05", "overmark_trailhand", "swerve_grand_convoy"}
pat = re.compile(r"^src_car_(.+)_(\d+)$")


def old_base(c):
    m = pat.match(c.name.split(".")[0])
    return m.group(1) if m and m.group(1) in OLD else None


def length_of(c):
    from mathutils import Vector
    ys = [(o.matrix_world @ Vector(b)).y for o in c.all_objects if o.type == "MESH" for b in o.bound_box]
    return max(ys) - min(ys) if ys else 4.8


MAXM = 24     # models a cell draws from (all 99 at once ran a dense cell out of 8 GB); a stable weighted set per cell


def cell_models(cell):
    rng = random.Random(zlib.crc32(("set" + cell).encode())); pool = dict(META); out = {}
    for m in [q for q in META if q.startswith("overmark")][:4]: out[m] = META[m]      # the Jeep plant lots need some
    while len(out) < MAXM and pool:
        m = rng.choices(list(pool), weights=[max(v["share"], 1e-4) for v in pool.values()])[0]; out[m] = pool.pop(m)
    for m in sorted(META, key=lambda q: META[q]["L"])[:2]: out[m] = META[m]           # always something short enough
    return out


def pick(rng, L_old, overmark, MODELS):
    cand = [(m, v) for m, v in MODELS.items() if v["L"] <= L_old + 0.35 and (not overmark or m.startswith("overmark"))]
    if not cand: cand = sorted(((m, v) for m, v in MODELS.items() if not overmark or m.startswith("overmark")), key=lambda q: q[1]["L"])[:3]
    return rng.choices([m for m, _ in cand], weights=[max(v["share"], 1e-4) for _, v in cand])[0]


linked = {}


def coll(model):
    if model not in linked:
        name = "src_fleet_" + model
        with bpy.data.libraries.load(os.path.join(LIB, name + ".blend"), link=True) as (src, dst):
            dst.collections = [name]
        linked[model] = dst.collections[0]
    return linked[model]


done = 0
for path in cells:
    bpy.ops.wm.open_mainfile(filepath=path); linked.clear()
    sc = bpy.context.scene
    if sc.get("gc_fleet"): continue
    lens = {}; n = 0; cell = os.path.basename(path); MODELS = cell_models(cell)
    olds = [old_base(o.instance_collection) for o in bpy.data.objects if o.instance_collection is not None and o.library is None]
    olds = [b for b in olds if b]
    plant = len(olds) > 40 and sum(b.startswith("overmark") for b in olds) > 0.6 * len(olds)     # the Jeep plant's output lots
    for o in list(bpy.data.objects):
        ic = o.instance_collection
        if ic is None or o.library is not None: continue
        b = old_base(ic)
        if b is None: continue
        if b not in lens: lens[b] = length_of(ic)
        rng = random.Random(zlib.crc32((cell + o.name).encode()))
        m = pick(rng, lens[b], plant and b.startswith("overmark"), MODELS)
        o.instance_collection = coll(m); o.rotation_euler.z += math.pi / 2; n += 1
    sc["gc_fleet"] = 1
    bpy.data.orphans_purge(do_local_ids=True, do_linked_ids=True, do_recursive=True)
    bpy.context.preferences.filepaths.save_version = 0
    bpy.ops.wm.save_as_mainfile(filepath=path, compress=True)
    done += 1
    print("swapped", cell, n, "cars", "%.1f MB" % (os.path.getsize(path) / 1e6), flush=True)
print("cells swapped", done)

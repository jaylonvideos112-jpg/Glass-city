"""Game versions of the photoreal fleet for the Godot traffic (owner 2026-12-08: the game's driving traffic still used the
old fleet_cars.py models; 2026-12-10: "work on things the other Claude can pick up").

usage: bpyenv/bin/python -I tools/blender/game_cars.py -- CARS_DIR OUT_DIR [model ...] [tris=9000]

CARS_DIR/<model>.blend is a built photocar (tools/blender/photocar.py MODEL OUT.blend; about 3 min a model, built here
when missing). For each model:
  * dropped: the wheels (the game draws its own at the axles, scripts/wheel_mesh.gd), the interior and the underbody,
    the thin shut-line strips and the plate;
  * kept and joined: body, glass, lamps, grilles, bumpers, mirrors, trim; curves (seals, wipers) become meshes;
  * every material is folded into the engine's contract (scripts/traffic.gd _model_mesh): paint, glass, chrome, trim,
    head (head / fog / running lamps), tail (tail, side and turn lamps, reflectors);
  * decimated to about `tris` triangles, turned so the front is Blender +Y (Godot -Z), the origin on the ground halfway
    between the axles (the game puts its wheels at +-axle * L from there);
  * exported to OUT_DIR/car_<model>.glb.
OUT_DIR/fleet_models.json is rewritten in fleet_cars.py's format (id, glb, make, model, family, years, ranks, size
[L, W, H], axle, wr), so traffic.gd fleet_types() picks the new models up with their real Toledo share. Ranks come from
photocar.FLEET100 (rank 86 repeats rank 46's car); names, years and body family from source_data/toledo_fleet.json.
For the game: OUT_DIR = assets/models/fleet.
"""
import bpy, bmesh, sys, os, json, math, subprocess
from mathutils import Matrix, Vector

argv = sys.argv[sys.argv.index("--") + 1:]
opts = dict(a.split("=", 1) for a in argv if "=" in a)
pos = [a for a in argv if "=" not in a]
CARS, OUT = pos[0], pos[1]
TRIS = int(opts.get("tris", 9000))
REPO = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.makedirs(OUT, exist_ok=True); os.makedirs(CARS, exist_ok=True)
src = open(os.path.join(REPO, "tools", "blender", "photocar.py")).read().split("\ndef pickup_details(")[0]
G = {}; exec(compile("import math\n" + src, "photocar_specs", "exec"), G)
FLEET100 = G["FLEET100"]
TF = json.load(open(os.path.join(REPO, "source_data", "toledo_fleet.json")))["vehicles"]
models = pos[2:] or list(dict.fromkeys(FLEET100))

DROP = ("wheel", "seat", "headrest", "rear_back", "rear_cushion", "dash", "console", "steering", "floor", "carpet",
        "subframe", "control_arm", "drive_shaft", "exhaust", "muffler", "fuel_tank", "floor_pan", "spring", "shock",
        "axle", "brake", "caliper", "_line", "fuel_door", "plate", "interior", "pedal", "gear", "door_card")
HEAD_OBJ = ("headlamp", "fog", "drl", "projector", "head_")
TAIL_OBJ = ("tail", "reflector", "turn", "brake_lamp", "third_brake", "side_marker")


def contract(obj_name, mat_name):
    o, m = obj_name.lower(), (mat_name or "").lower()
    if o.startswith("glass") or "glass" in m and "mirror" not in m: return "glass"
    if any(o.startswith(k) for k in HEAD_OBJ) and ("lens" in m or "projector" in m or "bowl" in m): return "head"
    if any(o.startswith(k) for k in TAIL_OBJ) and ("lens" in m or "bowl" in m): return "tail"
    if m == "paint" or m.startswith("paint") or m.startswith("car_paint"): return "paint"
    if "chrome" in m or m == "mirror" or "alloy" in m or "bowl" in m: return "chrome"
    return "trim"


def build_or_open(model):
    path = os.path.join(CARS, model + ".blend")
    if not os.path.exists(path):
        subprocess.run([sys.executable, os.path.join(REPO, "tools", "blender", "photocar.py"), "--", model, path], check=True,
                       stdout=subprocess.DEVNULL)
    bpy.ops.wm.open_mainfile(filepath=path)


def tri_count(o): return sum(len(p.vertices) - 2 for p in o.data.polygons)


entries = []
ranks_of = {}
for r, m in enumerate(FLEET100, 1): ranks_of.setdefault(m, []).append(r)
for model in models:
    build_or_open(model)
    wheels = [o for o in bpy.data.objects if o.name.startswith("wheel")]
    if len(wheels) < 4: print("skip", model, "no wheels"); continue
    xs = sorted({round(o.location.x, 3) for o in wheels})
    xf, xr = max(xs), min(xs); xm = (xf + xr) / 2
    wr = max(max(o.dimensions.z for o in wheels) / 2, 0.25)
    W_body = float(G["SPECS"][model]["W"])          # body width without the mirrors (the game sets its wheels from it)
    for o in list(bpy.data.objects):
        if any(k in o.name.lower() for k in DROP) or o.type not in ("MESH", "CURVE"): bpy.data.objects.remove(o)
    dg = bpy.context.evaluated_depsgraph_get()
    # bake every object (modifiers, curves) into one bmesh, folding materials into the contract
    order = ["paint", "glass", "chrome", "trim", "head", "tail"]
    bm = bmesh.new()
    for o in list(bpy.data.objects):
        oe = o.evaluated_get(dg)
        try: me = bpy.data.meshes.new_from_object(oe, preserve_all_data_layers=False, depsgraph=dg)
        except RuntimeError: continue
        me.transform(o.matrix_world)
        names = [contract(o.name, s.material.name if s.material else "") for s in o.material_slots] or ["trim"]
        tmp = bmesh.new(); tmp.from_mesh(me)
        for f in tmp.faces: f.material_index = order.index(names[min(f.material_index, len(names) - 1)])
        tmp.to_mesh(me); tmp.free(); bm.from_mesh(me); bpy.data.meshes.remove(me)
    for o in list(bpy.data.objects): bpy.data.objects.remove(o)
    me = bpy.data.meshes.new("car_" + model); bm.to_mesh(me); bm.free()
    # front -> +Y, origin halfway between the axles on the ground
    me.transform(Matrix.Translation((-xm, 0, 0)))
    me.transform(Matrix.Rotation(math.pi / 2, 4, "Z"))
    for k in order:
        mt = bpy.data.materials.get(k) or bpy.data.materials.new(k)
        if mt.name != k: mt.name = k
        me.materials.append(mt)
    ob = bpy.data.objects.new("car_" + model, me); bpy.context.scene.collection.objects.link(ob)
    n0 = tri_count(ob)
    if n0 > TRIS:
        md = ob.modifiers.new("dec", "DECIMATE"); md.ratio = TRIS / n0; md.use_collapse_triangulate = True
        bpy.context.view_layer.objects.active = ob; ob.select_set(True)
        bpy.ops.object.modifier_apply(modifier="dec")
    for p in me.polygons: p.use_smooth = True
    vs = [v.co for v in me.vertices]
    L = max(v.y for v in vs) - min(v.y for v in vs); H = max(v.z for v in vs)
    W = W_body or 2 * max(v.x for v in vs)
    out = os.path.join(OUT, "car_%s.glb" % model)
    bpy.ops.export_scene.gltf(filepath=out, export_format="GLB", use_selection=False, export_apply=True,
                              export_materials="EXPORT", export_normals=True)
    rk = ranks_of.get(model, [])
    tv = TF[rk[0] - 1] if rk else {}
    entries.append({"id": model, "glb": "fleet/car_" + model, "make": tv.get("parody_make", model.split("_")[0].title()),
                    "model": tv.get("parody_model", model), "family": tv.get("body", "sedan"), "years": tv.get("years", ""),
                    "ranks": rk, "size": [round(L, 2), round(W, 2), round(H, 2)], "axle": round((xf - xr) / 2 / L, 3), "wr": round(wr, 2)})
    print("game car", model, "tris %d -> %d" % (n0, tri_count(ob)), "L %.2f W %.2f H %.2f" % (L, W, H), round(os.path.getsize(out) / 1e6, 2), "MB", flush=True)

jp = os.path.join(OUT, "fleet_models.json")
old = json.load(open(jp))["models"] if os.path.exists(jp) else []
keep = [e for e in old if e["id"] not in {x["id"] for x in entries} and not any(set(e["ranks"]) & set(x["ranks"]) for x in entries)]
json.dump({"_doc": "Toledo fleet models for the game traffic. Photoreal fleet (tools/blender/photocar.py) reduced by "
                   "tools/blender/game_cars.py; older fleet_cars.py models stay only for ranks not yet covered. size = [L, W, H] m; "
                   "axle = axle distance from centre / L; wr = wheel radius m; ranks = toledo_fleet.json ranks covered.",
           "models": keep + entries}, open(jp, "w"), indent=1)
print("fleet_models.json:", len(keep), "old +", len(entries), "new")

"""Light map versions of the photocar fleet for the photoreal map (owner 2026-12-08: put the new cars in the map).

usage: bpyenv/bin/python -I tools/photoreal/map_cars.py -- CARS_DIR WORK [model ...] [preview=PNG]

A built car (tools/blender/photocar.py, CARS_DIR/<model>.blend) is about 390k triangles; the map parks thousands of
copies across ~100 models, so each model is reduced to a map version (~50k; 2026-12-08: a dense cell with all 99 models at ~85k ran out of 8 GB, so ~50k and at most 24 models a cell (swap_cars.py)): modifiers applied, curves made meshes,
every part decimated by kind (body, wheels, the thin shut-line strips, the interior). Materials are kept, so every
parked copy still picks its own paint and dirt (Object Info Random of the instance).
Each model goes to WORK/photoreal/lib/src_fleet_<model>.blend as collection src_fleet_<model> (the name scheme slim.py
uses for shared sources), and WORK/photoreal/lib/fleet_map.json lists model -> length, width, traffic share (the
toledo_fleet.json weights of the ranks it stands for; rank 86 repeats rank 46's car).
"""
import bpy, bmesh, sys, os, json

argv = sys.argv[sys.argv.index("--") + 1:]
opts = dict(a.split("=", 1) for a in argv if "=" in a)
pos = [a for a in argv if "=" not in a]
CARS, WORK = pos[0], pos[1]
REPO = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
LIB = os.path.join(WORK, "photoreal", "lib"); os.makedirs(LIB, exist_ok=True)

src = open(os.path.join(REPO, "tools", "blender", "photocar.py")).read().split("\ndef pickup_details(")[0]
G = {}; exec(compile("import math\n" + src, "photocar_specs", "exec"), G)
FLEET100 = G["FLEET100"]
TF = json.load(open(os.path.join(REPO, "source_data", "toledo_fleet.json")))["vehicles"]
share = {}
for rank, m in enumerate(FLEET100, 1):
    share[m] = share.get(m, 0.0) + float(TF[rank - 1]["weight"])
models = pos[2:] or list(dict.fromkeys(FLEET100))

RATIO = [  # (name prefix, keep ratio) first match wins; parts under 400 triangles are kept whole
    ("body", 0.10), ("wheel", 0.05), ("tyre", 0.05), ("glass_seal", 0.2), ("glass", 0.5),
    ("seat", 0.08), ("headrest", 0.08), ("dash", 0.1), ("steer", 0.1), ("console", 0.1),
    ("door_line", 0.15), ("tailgate_line", 0.15), ("hood_side_line", 0.15), ("line", 0.2), ("grille", 0.25),
    ("headlamp", 0.25), ("tail", 0.25), ("lamp", 0.3), ("", 0.3)]


def ratio_for(name):
    for p, r in RATIO:
        if name.startswith(p): return r
    return 0.35


def tris(me): return sum(len(p.vertices) - 2 for p in me.polygons)


def map_version(model):
    bpy.ops.wm.open_mainfile(filepath=os.path.join(CARS, model + ".blend"))
    sc = bpy.context.scene
    for o in list(sc.objects):
        if o.type not in ("MESH", "CURVE"): bpy.data.objects.remove(o)
    dg = bpy.context.evaluated_depsgraph_get()
    out = []; t0 = t1 = 0
    for o in list(sc.objects):
        me = bpy.data.meshes.new_from_object(o.evaluated_get(dg), preserve_all_data_layers=False, depsgraph=dg)
        me.transform(o.matrix_world)
        n = tris(me); t0 += n
        r = ratio_for(o.name)
        if n > 400 and r < 0.99:
            ob = bpy.data.objects.new("tmp", me); sc.collection.objects.link(ob)
            md = ob.modifiers.new("dec", "DECIMATE"); md.ratio = max(r, 250.0 / n); md.use_collapse_triangulate = True
            dg2 = bpy.context.evaluated_depsgraph_get()
            me2 = bpy.data.meshes.new_from_object(ob.evaluated_get(dg2), preserve_all_data_layers=False, depsgraph=dg2)
            bpy.data.objects.remove(ob); bpy.data.meshes.remove(me); me = me2
        for poly in me.polygons: poly.use_smooth = True if o.name.startswith(("body", "wheel")) else poly.use_smooth
        t1 += tris(me)
        out.append((o.name, me))
    for o in list(sc.objects): bpy.data.objects.remove(o)
    col = bpy.data.collections.new("src_fleet_" + model); sc.collection.children.link(col)
    # ONE object per car: a parked car is then one instance (the plant lots hold 8,000+ cars; ~110 parts each was
    # ~900k object instances and ran out of 8 GB), and its paint and dirt share one Object Info Random
    bm = bmesh.new(); mats = []
    for name, me in out:
        remap = []
        for m in me.materials:
            if m not in mats: mats.append(m)
            remap.append(mats.index(m))
        n0 = len(bm.faces); bm.from_mesh(me)
        bm.faces.ensure_lookup_table()
        for f in bm.faces[n0:]: f.material_index = remap[f.material_index] if remap else 0
        bpy.data.meshes.remove(me)
    car = bpy.data.meshes.new("car_" + model); bm.to_mesh(car); bm.free()
    for m in mats: car.materials.append(m)
    ob = bpy.data.objects.new("car_" + model, car); col.objects.link(ob)
    xs = [v.co.x for v in car.vertices]; ys = [v.co.y for v in car.vertices]
    bpy.data.orphans_purge(do_local_ids=True, do_recursive=True)
    f = os.path.join(LIB, col.name + ".blend")
    bpy.data.libraries.write(f, {col}, path_remap="ABSOLUTE", fake_user=True, compress=True)
    info = dict(L=round(max(xs) - min(xs), 3), W=round(max(ys) - min(ys), 3), share=round(share.get(model, 0.0), 6), tris=t1, tris_full=t0)
    print("map car", model, info, "%.1f MB" % (os.path.getsize(f) / 1e6))
    return info


meta_p = os.path.join(LIB, "fleet_map.json")
meta = json.load(open(meta_p)) if os.path.exists(meta_p) else {}
for m in models:
    meta[m] = map_version(m)
    json.dump(meta, open(meta_p + ".tmp", "w"), indent=1); os.replace(meta_p + ".tmp", meta_p)

if opts.get("preview"):           # a studio look at the last model's map version
    import math
    bpy.ops.wm.read_factory_settings(use_empty=True); sc = bpy.context.scene
    with bpy.data.libraries.load(os.path.join(LIB, "src_fleet_%s.blend" % models[-1]), link=True) as (s, d): d.collections = s.collections
    e = bpy.data.objects.new("car", None); e.instance_type = "COLLECTION"; e.instance_collection = d.collections[0]; sc.collection.objects.link(e)
    sc.render.engine = "CYCLES"; sc.cycles.device = "CPU"; sc.cycles.samples = 24
    w = bpy.data.worlds.new("w"); sc.world = w; w.use_nodes = True; w.node_tree.nodes["Background"].inputs[0].default_value = (0.55, 0.62, 0.75, 1)
    sd = bpy.data.lights.new("sun", "SUN"); sd.energy = 4.0; so = bpy.data.objects.new("sun", sd); so.rotation_euler = (math.radians(40), 0, math.radians(30)); sc.collection.objects.link(so)
    bpy.ops.mesh.primitive_plane_add(size=40)
    cd = bpy.data.cameras.new("c"); cd.lens = 40; cam = bpy.data.objects.new("cam", cd); sc.collection.objects.link(cam); sc.camera = cam
    cam.location = (6.2, 4.6, 1.7); dv = -cam.location.copy(); dv.z += 0.9; cam.rotation_euler = dv.to_track_quat("-Z", "Y").to_euler()
    sc.render.resolution_x, sc.render.resolution_y = 1280, 720; sc.render.filepath = opts["preview"]
    bpy.ops.render.render(write_still=True)

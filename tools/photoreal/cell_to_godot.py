"""Convert built photoreal map cells (WORK/cells/*.blend, Blender) into game cells for Godot (owner, 2026-12-11:
"Import map into godot project").

For one cell file it writes into OUT (normally the project's data/photoreal/, gitignored, shipped on the city-data branch):
  cells/<cell>.glb   the cell's own geometry (buildings, roads, curbs, walks, ground, water, bridges, campuses ...), with
                     modifiers applied except the 3D lawn blades, heavy meshes reduced (riprap, ballast, big props), every
                     mesh given world-metre box UVs if it had none, procedural materials swapped for baked tiles
  cells/<cell>.json  the placed models (trees, poles, bins, shrubs, house parts, rail cars ...): model name -> list of
                     game transforms [bx.x,bx.y,bx.z, by.x,by.y,by.z, bz.x,bz.y,bz.z, o.x,o.y,o.z] (game: x east, y up,
                     z south), plus the cell's satellite offset and bounds
  lib/<model>.glb    each placed model once, as a game LOD: trees keep a share of their leaf cards (made bigger so the
                     crown stays full) and lose bark detail; other models are reduced to a triangle budget
Parked photoreal cars are left out (the game parks its own fleet cars, parked_cars.gd).
Baked material tiles are cached in WORK/godot_mat/ (one 512 px tile per procedural material name, shared by all cells).

usage: bpyenv/bin/python -I tools/photoreal/cell_to_godot.py -- CELL.blend OUT_DIR [WORK]
       (tools/photoreal/cells_to_godot.py runs it over many cells and writes OUT/index.json)"""
import bpy, bmesh, json, math, os, random, re, sys, time
from mathutils import Matrix, Vector

argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
CELL, OUT = argv[0], argv[1]
LIBS_ONLY = "--libs-only" in argv          # only (re)build placed models missing from OUT/lib
WORK = argv[2] if len(argv) > 2 and not argv[2].startswith("--") else "/home/claude/gcwork"
NAME = os.path.splitext(os.path.basename(CELL))[0]
MATDIR = os.path.join(WORK, "godot_mat")
for d in (os.path.join(OUT, "cells"), os.path.join(OUT, "lib"), MATDIR): os.makedirs(d, exist_ok=True)
t0 = time.time()
bpy.ops.wm.open_mainfile(filepath=CELL)
scene = bpy.context.scene
SKIP_INST = re.compile(r"^src_fleet_|^src_car_(?!boxcar|tank|hopper)|^crowd|^person")   # parked cars: the game has its own
CELL_BUDGET_OBJ = 40000      # an ordinary object above this many triangles is reduced
LIB_BUDGET = 9000            # placed models are reduced to about this
TREE_LEAF_KEEP = 0.16        # share of leaf cards a tree keeps (thousands of trees per km: keep them light)
G = Matrix(((1, 0, 0), (0, 0, 1), (0, -1, 0)))   # Blender (x, y north, z up) -> game (x, y up, z south)

def tris(o):
    return sum(len(p.vertices) - 2 for p in o.data.polygons) if o.type == "MESH" and o.data else 0

def safe(n): return re.sub(r"[^A-Za-z0-9_\-]+", "_", n)

# ------------------------------------------------------------------ what is placed (instances) and what is the cell
inst_cols = {o.instance_collection for o in bpy.data.objects if o.instance_type == "COLLECTION" and o.instance_collection}
proto = set()
for c in inst_cols:
    for o in c.all_objects: proto.add(o.name)
view = {o.name for o in bpy.context.view_layer.objects}
placed = {}
for o in bpy.data.objects:
    if o.instance_type != "COLLECTION" or not o.instance_collection or o.name not in view: continue
    if o.name in proto: continue                     # instancer inside another placed model: comes with it
    cn = o.instance_collection.name
    if SKIP_INST.search(cn): continue
    M = o.matrix_world @ Matrix.Translation(-o.instance_collection.instance_offset)
    B = G @ M.to_3x3() @ G.inverted(); p = G @ M.translation
    placed.setdefault(cn, []).append([round(v, 4) for v in (B[0][0], B[1][0], B[2][0], B[0][1], B[1][1], B[2][1], B[0][2], B[1][2], B[2][2])] + [round(p.x, 2), round(p.y, 2), round(p.z, 2)])
cell_objs = [o for o in bpy.data.objects if o.type == "MESH" and o.library is None and o.name in view and o.name not in proto
             and not o.hide_render and not re.match(r"car_", o.name)]

# ------------------------------------------------------------------ materials: bake procedural colour to a tile
PROC = {"ShaderNodeTexNoise", "ShaderNodeTexWave", "ShaderNodeTexVoronoi", "ShaderNodeTexMusgrave", "ShaderNodeTexBrick",
        "ShaderNodeTexGradient", "ShaderNodeTexMagic", "ShaderNodeTexChecker", "ShaderNodeTexWhiteNoise"}
_bake_plane = None
_bake_scene = None
def bake_plane():
    """A 4 m plane alone in its own scene, so a bake doesn't sync the whole cell (minutes per material otherwise)."""
    global _bake_plane, _bake_scene
    if _bake_plane: return _bake_plane
    _bake_scene = bpy.data.scenes.new("_bake")
    _bake_scene.render.engine = "CYCLES"; _bake_scene.cycles.samples = 1; _bake_scene.cycles.device = "CPU"
    _bake_scene.render.bake.margin = 0
    me = bpy.data.meshes.new("_bake"); bm = bmesh.new()
    vs = [bm.verts.new(v) for v in ((0, 0, 0), (4, 0, 0), (4, 4, 0), (0, 4, 0))]
    f = bm.faces.new(vs); uv = bm.loops.layers.uv.new("UVMap")
    for l, t in zip(f.loops, ((0, 0), (1, 0), (1, 1), (0, 1))): l[uv].uv = t
    bm.to_mesh(me); bm.free()
    _bake_plane = bpy.data.objects.new("_bake", me); _bake_scene.collection.objects.link(_bake_plane)
    return _bake_plane

def principled(m):
    for n in m.node_tree.nodes:
        if n.bl_idname == "ShaderNodeBsdfPrincipled": return n
    return None

def bake_tile(m, sock_from, path):
    """Bake whatever feeds the base colour of m onto a 4 m tile (emission bake, 1 sample)."""
    pl = bake_plane()
    mc = m.copy(); nt = mc.node_tree
    out = next(n for n in nt.nodes if n.bl_idname == "ShaderNodeOutputMaterial")
    src = nt.nodes[sock_from.node.name].outputs[sock_from.name] if sock_from.node.name in nt.nodes else None
    if src is None: return False
    em = nt.nodes.new("ShaderNodeEmission"); nt.links.new(src, em.inputs["Color"]); nt.links.new(em.outputs[0], out.inputs["Surface"])
    img = bpy.data.images.new("_bk", 512, 512)
    tn = nt.nodes.new("ShaderNodeTexImage"); tn.image = img; nt.nodes.active = tn
    pl.data.materials.clear(); pl.data.materials.append(mc)
    vl = _bake_scene.view_layers[0]
    try:
        with bpy.context.temp_override(scene=_bake_scene, view_layer=vl, active_object=pl, object=pl, selected_objects=[pl]):
            pl.select_set(True, view_layer=vl); vl.objects.active = pl
            bpy.ops.object.bake(type="EMIT", margin=0)
    except Exception as e:
        print("bake failed", m.name, e); return False
    img.filepath_raw = path; img.file_format = "JPEG"
    img.save(); bpy.data.images.remove(img); bpy.data.materials.remove(mc)
    return True

def fix_material(m):
    """Make m glTF-friendly: procedural base colour -> baked tile (UV); other procedural inputs -> plain values."""
    if m is None or not m.use_nodes or m.get("_gc_fixed"): return
    m["_gc_fixed"] = True
    nt = m.node_tree; p = principled(m)
    if p is None: return
    def upstream_proc(sock):
        seen, stack = set(), [sock]
        while stack:
            s = stack.pop()
            for l in s.links:
                n = l.from_node
                if n.name in seen: continue
                seen.add(n.name)
                if n.bl_idname in PROC: return True
                stack.extend(i for i in n.inputs if i.is_linked)
        return False
    bc = p.inputs["Base Color"]
    def upstream_attr(sock):
        seen, stack = set(), [sock]
        while stack:
            s2 = stack.pop()
            for l in s2.links:
                n = l.from_node
                if n.name in seen: continue
                seen.add(n.name)
                if n.bl_idname in ("ShaderNodeAttribute", "ShaderNodeVertexColor"): return True
                stack.extend(i for i in n.inputs if i.is_linked)
        return False
    if bc.is_linked and upstream_attr(bc):
        # colour comes from the build's per-face colours: those travel as vertex colours (gc_col); "__vc" tells the game
        for l in list(bc.links): nt.links.remove(l)
        bc.default_value = (1, 1, 1, 1)
        m.name = re.sub(r"\.\d+$", "", m.name) + "__vc"
    elif bc.is_linked and upstream_proc(bc):
        base = re.sub(r"\.\d+$", "", m.name)
        path = os.path.join(MATDIR, safe(base) + ".jpg")
        ok = os.path.exists(path) or bake_tile(m, bc.links[0].from_socket, path)
        if ok:
            img = bpy.data.images.load(path, check_existing=True)
            tn = nt.nodes.new("ShaderNodeTexImage"); tn.image = img
            uvn = nt.nodes.new("ShaderNodeUVMap"); uvn.uv_map = "gc_box"
            nt.links.new(uvn.outputs[0], tn.inputs[0]); nt.links.new(tn.outputs[0], bc)
    for nm, dv in (("Roughness", 0.8), ("Metallic", None), ("Normal", None), ("Alpha", None)):
        s = p.inputs.get(nm)
        if s and s.is_linked and upstream_proc(s):
            for l in list(s.links): nt.links.remove(l)
            if dv is not None: s.default_value = dv

def box_uv(o, size=4.0):
    """World-metre box projection UVs (named gc_box) so baked tiles and textures map at real scale."""
    me = o.data
    if me.users > 1: o.data = me = me.copy()
    bm = bmesh.new(); bm.from_mesh(me)
    uv = bm.loops.layers.uv.get("gc_box") or bm.loops.layers.uv.new("gc_box")
    mw = o.matrix_world; rot = mw.to_3x3()
    for f in bm.faces:
        n = (rot @ f.normal); ax = max(range(3), key=lambda i: abs(n[i]))
        for l in f.loops:
            w = mw @ l.vert.co
            u, v = ((w.y, w.z), (w.x, w.z), (w.x, w.y))[ax]
            l[uv].uv = (u / size, v / size)
    bm.to_mesh(me); bm.free()

def uses_uv(m):
    """UV map names the material's image textures read ("" = the default / first map)."""
    out = set()
    if m is None or not m.use_nodes: return out
    for n in m.node_tree.nodes:
        if n.bl_idname == "ShaderNodeTexImage":
            l = n.inputs[0].links
            if not l: out.add("")
            elif l[0].from_node.bl_idname == "ShaderNodeUVMap": out.add(l[0].from_node.uv_map)
            else: out.add("?")
    return out

def needs_box(o):
    return any("gc_box" in uses_uv(sl.material) for sl in o.material_slots)

def prune_uv(o):
    """Keep only the UV maps some material reads (each extra map costs 8 bytes a vertex in the GLB)."""
    used = set()
    for sl in o.material_slots: used |= uses_uv(sl.material)
    layers = o.data.uv_layers
    if not layers: return
    keep = {l.name for l in layers if l.name in used}
    if "" in used or "?" in used: keep.add(layers[0].name)
    if not keep: keep.add(layers[0].name)            # glTF wants one for the default material anyway
    for l in [l for l in layers if l.name not in keep]: layers.remove(l)

def vertex_colours(o):
    """Per-face colours the build stored (attribute fcol: house siding / roof colour) -> a corner colour "gc_col" that
    the GLB carries as COLOR_0 (the game multiplies its siding / roof textures by it). White where there is none, so
    joined meshes don't go black."""
    me = o.data
    src = me.attributes.get("fcol")
    if "gc_col" in me.attributes: return
    col = me.color_attributes.new("gc_col", "BYTE_COLOR", "CORNER")
    if src is not None and src.domain == "FACE":
        data = col.data
        for p in me.polygons:
            c = src.data[p.index].color
            for li in p.loop_indices: data[li].color = (c[0], c[1], c[2], 1.0)
    else:
        vals = [1.0] * (len(me.loops) * 4); col.data.foreach_set("color", vals)
    me.color_attributes.active_color = col

def join_tiles(objs, tile=250.0):
    """Apply modifiers and merge the cell's objects into one mesh per 250 m tile (847 meshes -> 16 draw lists)."""
    for o in bpy.context.view_layer.objects: o.select_set(False)
    for o in objs: o.select_set(True)
    bpy.context.view_layer.objects.active = objs[0]
    bpy.ops.object.convert(target="MESH")
    groups = {}
    for o in objs:
        c = o.matrix_world @ (sum((Vector(b) for b in o.bound_box), Vector()) / 8)
        groups.setdefault((math.floor(c.x / tile), math.floor(c.y / tile)), []).append(o)
    out = []
    for k, g in groups.items():
        for o in bpy.context.view_layer.objects: o.select_set(False)
        for o in g: o.select_set(True)
        bpy.context.view_layer.objects.active = g[0]
        if len(g) > 1: bpy.ops.object.join()
        g[0].name = "tile_%d_%d" % k
        out.append(g[0])
    return out

def shrink_images(limit=1024):
    for im in bpy.data.images:
        try:
            if im.size[0] > limit or im.size[1] > limit:
                k = limit / max(im.size); im.scale(max(1, int(im.size[0] * k)), max(1, int(im.size[1] * k)))
        except Exception: pass

def decimate(o, ratio):
    if ratio >= 0.98: return
    md = o.modifiers.new("gc_dec", "DECIMATE"); md.ratio = max(0.03, ratio); md.use_collapse_triangulate = True

def export(objs, path):
    for o in bpy.context.view_layer.objects: o.select_set(False)
    for o in objs: o.select_set(True)
    bpy.context.view_layer.objects.active = objs[0]
    bpy.ops.export_scene.gltf(filepath=path, export_format="GLB", use_selection=True, export_apply=True, export_yup=True,
        export_image_format="JPEG", export_jpeg_quality=80, export_cameras=False, export_lights=False, export_animations=False,
        export_skins=False, export_morph=False, export_extras=False, export_tangents=False, **VC)

VC = {}
try:      # Blender 4.2+: export the active colour attribute as COLOR_0 even if no material node reads it
    bpy.ops.export_scene.gltf.get_rna_type().properties["export_vertex_color"]; VC = {"export_vertex_color": "ACTIVE"}
except Exception: pass

# ------------------------------------------------------------------ the cell geometry
cell_out = []
for o in ([] if LIBS_ONLY else cell_objs):
    for md in o.modifiers:
        if md.type == "NODES": md.show_viewport = md.show_render = False      # lawn blades: the game draws its own grass
    t = tris(o)
    if t > CELL_BUDGET_OBJ and not re.match(r"(houses|b_w|g_w|roads|curb|walk|sidewalk|underlay|lots|road)", o.name):
        decimate(o, CELL_BUDGET_OBJ / t)
    if o.data.users > 1: o.data = o.data.copy()
    for sl in o.material_slots: fix_material(sl.material)
    if needs_box(o) or not o.data.uv_layers: box_uv(o)
    prune_uv(o)
    vertex_colours(o)
    cell_out.append(o)
shrink_images(512)
cell_out = join_tiles(cell_out) if cell_out else []
tri_total = sum(tris(o) for o in cell_out)
if cell_out: export(cell_out, os.path.join(OUT, "cells", NAME + ".glb"))

# ------------------------------------------------------------------ placed models -> lib (once each)
def is_leaf(m):
    return m is not None and re.search(r"leaf|leaves|needle|foliage|shrub|blade|hedge", m.name, re.I) is not None

made_libs = []
for cn in placed:
    path = os.path.join(OUT, "lib", safe(cn) + ".glb")
    if os.path.exists(path): continue
    col = bpy.data.collections[cn]
    off = col.instance_offset.copy()
    objs = []
    for src in col.all_objects:
        if src.type != "MESH": continue
        me = src.data.copy()
        o = bpy.data.objects.new(src.name + "_lod", me); scene.collection.objects.link(o)
        o.matrix_world = Matrix.Translation(-off) @ src.matrix_world
        for i, m in enumerate(me.materials):
            if m is not None and m.library: me.materials[i] = m.copy()     # linked materials are read-only
        objs.append(o)
    if not objs: continue
    total = sum(tris(o) for o in objs)
    leafy_model = any(is_leaf(sl.material) for o in objs for sl in o.material_slots)
    for o in objs:
        leafy = any(is_leaf(s.material) for s in o.material_slots)
        if leafy and total > LIB_BUDGET:
            # keep a share of the cards (islands), scale each up so the crown stays full
            bm = bmesh.new(); bm.from_mesh(o.data); bm.faces.ensure_lookup_table()
            rnd = random.Random(7); seen = set(); kill = []
            for f in bm.faces:
                if f.index in seen: continue
                isl, stack = [], [f]
                while stack:
                    g = stack.pop()
                    if g.index in seen: continue
                    seen.add(g.index); isl.append(g)
                    for e in g.edges:
                        for h in e.link_faces:
                            if h.index not in seen: stack.append(h)
                if rnd.random() > TREE_LEAF_KEEP: kill.extend(isl)
                else:
                    vs = {v for g in isl for v in g.verts}; c = sum((v.co for v in vs), Vector()) / len(vs)
                    for v in vs: v.co = c + (v.co - c) * 1.9
            bmesh.ops.delete(bm, geom=list(set(kill)), context="FACES")
            bm.to_mesh(o.data); bm.free()
            if tris(o) > 4000: decimate(o, 4000 / tris(o))
        elif leafy_model and tris(o) > 1200:
            decimate(o, 1200 / tris(o))                   # a tree's bark: trunk and main limbs are enough
        elif total > LIB_BUDGET:
            decimate(o, LIB_BUDGET / total)
        for s in o.material_slots: fix_material(s.material)
        if not o.data.uv_layers: box_uv(o, 1.0)
        prune_uv(o)
    shrink_images(512)
    export(objs, path)
    made_libs.append(cn)
    for o in objs: bpy.data.objects.remove(o)

# ------------------------------------------------------------------ cell json
st = json.load(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "cells_status.json"))).get(NAME, {})
xs = [ (o.matrix_world @ Vector(b)).x for o in cell_out for b in o.bound_box ] or [0]
ys = [ (o.matrix_world @ Vector(b)).y for o in cell_out for b in o.bound_box ] or [0]
info = {"cell": NAME, "offset": st.get("offset", [0, 0]), "piece": st.get("piece", "main"),
        "bounds_game": [min(xs), -max(ys), max(xs), -min(ys)], "tris": tri_total,
        "instances": placed, "glb": bool(cell_out)}
if not LIBS_ONLY: json.dump(info, open(os.path.join(OUT, "cells", NAME + ".json"), "w"))
print(f"[cell_to_godot] {NAME}: {tri_total} tris, {sum(len(v) for v in placed.values())} placed ({len(placed)} models, {len(made_libs)} new), {time.time()-t0:.0f} s")

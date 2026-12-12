"""The player character (owner, 2026-12-12: "create a player using a couple different programs and we'll go with what
looks best"), version A: MPFB2 (MakeHuman Plugin for Blender, CC0 assets) matched by eye to the owner's reference photo
(the photo itself is never stored in the repo). Builds the human with macro + face sliders, skin, brown eyes, eyebrows,
curly hair, and the outfit from the photo: grey zip hoodie with the hood up over a black headband, black tee, silver
chain with a cross, grey sweatpants, black watch. Renders front / three-quarter / side portraits with Cycles.
usage: bpyenv/bin/python -I tools/blender/player_mpfb.py -- OUTDIR [variant]
needs MPFB2 enabled as the extension bl_ext.user_default.mpfb with the MakeHuman CC0 asset packs in its user data."""
import bpy, addon_utils, sys, os, math, bmesh
from mathutils import Vector, Matrix

argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
OUT = argv[0] if argv else "/tmp/player"
VAR = argv[1] if len(argv) > 1 else "a"
os.makedirs(OUT, exist_ok=True)
addon_utils.enable("bl_ext.user_default.mpfb", default_set=True)
from bl_ext.user_default.mpfb.services.humanservice import HumanService
from bl_ext.user_default.mpfb.services.targetservice import TargetService
from bl_ext.user_default.mpfb.services.locationservice import LocationService
D = LocationService.get_user_data()
SYS = os.path.join(os.path.dirname(addon_utils.enable.__code__.co_filename), "")
for o in list(bpy.data.objects): bpy.data.objects.remove(o)

# ---------------------------------------------------------------- body: young adult man, slim, average height
macro = TargetService.get_default_macro_info_dict()
macro.update({"gender": 1.0, "age": 0.47, "muscle": 0.52, "weight": 0.40, "proportions": 0.62, "height": 0.56})
macro["race"] = {"african": 0.52, "caucasian": 0.43, "asian": 0.05}
h = HumanService.create_human(macro_detail_dict=macro)
TGT = os.path.join(os.path.dirname(bpy.utils.user_resource('EXTENSIONS')), "extensions", "user_default", "mpfb", "data", "targets")
FACE = {   # matched by eye to the photo: fuller lips, wider soft nose, slim face, low heavy-lidded eyes, light chin beard
    "nose/nose-flaring-incr": 0.35, "nose/nose-scale-horiz-incr": 0.20, "nose/nose-width1-incr": 0.15,
    "nose/nose-point-width-incr": 0.25, "nose/nose-hump-decr": 0.3,
    "mouth/mouth-lowerlip-volume-incr": 0.45, "mouth/mouth-upperlip-volume-incr": 0.35, "mouth/mouth-scale-horiz-incr": 0.10,
    "eyes/r-eye-height2-decr": 0.25, "eyes/l-eye-height2-decr": 0.25, "eyes/r-eye-scale-decr": 0.10, "eyes/l-eye-scale-decr": 0.10,
    "head/head-fat-decr": 0.25, "head/head-oval": 0.35, "chin/chin-prominent-incr": 0.15, "chin/chin-width-decr": 0.15,
    "cheek/r-cheek-bones-incr": 0.20, "cheek/l-cheek-bones-incr": 0.20, "neck/neck-scale-horiz-decr": 0.10,
}
for t, w in FACE.items():
    p = os.path.join(TGT, t + ".target.gz")
    if os.path.exists(p): TargetService.load_target(h, p, weight=w)
    else: print("no target", t)

# ---------------------------------------------------------------- skin, eyes, brows, lashes, hair
skin = "middleage_african_male"
HumanService.set_character_skin(os.path.join(D, "skins", skin, skin + ".mhmat"), h, skin_type="ENHANCED_SSS")
TONE = {"a": (1.0, 0.82, 1.78), "b": (1.0, 0.80, 2.05)}.get(VAR, (1, 1, 1))     # hue, saturation, value: light-medium brown
def skin_tree():
    m = h.material_slots[0].material
    for n in m.node_tree.nodes:
        if n.bl_idname == "ShaderNodeGroup" and n.node_tree and "DiffuseTexture" in n.node_tree.nodes: return n.node_tree
    return m.node_tree
def tone_skin():
    nt = skin_tree()
    for n in list(nt.nodes):
        if n.bl_idname == "ShaderNodeTexImage" and n.image and n.image.size[0] > 1000 and n.outputs[0].is_linked:
            hs = nt.nodes.new("ShaderNodeHueSaturation")
            hs.inputs["Hue"].default_value = 0.5 + (TONE[0] - 1.0); hs.inputs["Saturation"].default_value = TONE[1]; hs.inputs["Value"].default_value = TONE[2]
            for l in list(n.outputs[0].links):
                to = l.to_socket; nt.links.remove(l); nt.links.new(hs.outputs[0], to)
            nt.links.new(n.outputs[0], hs.inputs["Color"])
            break
tone_skin()
def clo(rel, kind="Clothes", sub=0):
    p = os.path.join(D, rel)
    if not os.path.exists(p): print("missing", rel); return None
    return HumanService.add_mhclo_asset(p, h, asset_type=kind, subdiv_levels=sub, material_type="MAKESKIN", set_up_rigging=False)
clo("eyes/high-poly/high-poly.mhclo", "Eyes")
clo("eyebrows/eyebrow001/eyebrow001.mhclo", "Eyebrows")
clo("eyelashes/eyelashes02/eyelashes02.mhclo", "Eyelashes")
hair = clo("hair/cortu_strawberry_cloud_hair/cortu_strawberry_cloud_hair.mhclo", "Hair", 1) if VAR == "a" else None   # chin-length curls (B grows its own)
shirt = clo("clothes/male_casualsuit02/male_casualsuit02.mhclo", "Clothes", 1)              # long sleeves + trousers
shoes = clo("clothes/shoes05/shoes05.mhclo", "Clothes", 0)

def recolour(obj, rgb, rough=0.85, keep_tex=0.0):
    """swap an asset's material colour (keeps a bit of its texture for weave detail if keep_tex > 0)"""
    if obj is None: return
    for s in obj.material_slots:
        m = s.material
        if m is None: continue
        nt = m.node_tree
        p = next((n for n in nt.nodes if n.bl_idname == "ShaderNodeBsdfPrincipled"), None)
        if p is None: continue
        bc = p.inputs["Base Color"]
        if bc.is_linked and keep_tex > 0:
            mix = nt.nodes.new("ShaderNodeMix"); mix.data_type = "RGBA"; mix.blend_type = "MULTIPLY"
            mix.inputs["Factor"].default_value = keep_tex
            nt.links.new(bc.links[0].from_socket, mix.inputs[7]); mix.inputs[6].default_value = (*rgb, 1)
            hsv = nt.nodes.new("ShaderNodeHueSaturation"); hsv.inputs["Saturation"].default_value = 0.0
            nt.links.new(mix.outputs[2], hsv.inputs["Color"]); nt.links.new(hsv.outputs[0], bc)
        else:
            for l in list(bc.links): nt.links.remove(l)
            bc.default_value = (*rgb, 1)
        p.inputs["Roughness"].default_value = rough

# the casual suit's top and jeans: heather grey hoodie body and grey sweatpants
recolour(shirt, (0.36, 0.36, 0.37), 0.95)
recolour(shoes, (0.85, 0.85, 0.85), 0.6)
recolour(hair, (0.025, 0.017, 0.012), 0.55, keep_tex=0.6)

# ---------------------------------------------------------------- hood, headband, chain, watch, facial hair (modelled)
bb = [h.matrix_world @ Vector(c) for c in h.bound_box]
top = max(v.z for v in bb)
dg0 = bpy.context.evaluated_depsgraph_get(); hv = [h.matrix_world @ v.co for v in h.evaluated_get(dg0).data.vertices]
top = max(v.z for v in hv)
band = [v for v in hv if top - 0.075 < v.z < top - 0.045]
head_c = Vector((sum(v.x for v in band) / len(band), sum(v.y for v in band) / len(band), top - 0.06))
if hair is not None:   # shorter, fuller curls (his sit around the ears and the back of the neck)
    hair.scale = (1.06, 1.04, 0.86); hair.location = (head_c.x * -0.06, head_c.y * -0.04, top * (1 - 0.86) + 0.004)
def mat(name, rgb, rough=0.6, metal=0.0):
    m = bpy.data.materials.new(name); m.use_nodes = True
    p = m.node_tree.nodes["Principled BSDF"]; p.inputs["Base Color"].default_value = (*rgb, 1)
    p.inputs["Roughness"].default_value = rough; p.inputs["Metallic"].default_value = metal
    return m
GREY = mat("hoodie_grey", (0.36, 0.36, 0.37), 0.97); BLACK = mat("headband_black", (0.02, 0.02, 0.022), 0.7)
SILVER = mat("chain_silver", (0.85, 0.85, 0.87), 0.25, 1.0)
# headband: a band round the head at the hairline
# headband: a ring that follows the skull just above the brows (radius per angle from the head's own vertices)
hd = [v for v in hv if top - 0.085 < v.z < top - 0.035]
ring = []
for i in range(72):
    ang = i / 72 * math.tau; dx, dy = math.cos(ang), math.sin(ang)
    r = max(((v.x - head_c.x) * dx + (v.y - head_c.y) * dy for v in hd if abs(-(v.x - head_c.x) * dy + (v.y - head_c.y) * dx) < 0.012), default=0.09)
    ring.append((dx, dy, r + 0.003))
me = bpy.data.meshes.new("headband"); bm = bmesh.new(); vs = []
for dx, dy, r in ring:
    front = max(0.0, -dy)                  # front of the head is -y: tilt the band down at the front
    zc = top - 0.050 - 0.010 * front
    vs.append((bm.verts.new((head_c.x + dx * r, head_c.y + dy * r, zc - 0.020)), bm.verts.new((head_c.x + dx * r, head_c.y + dy * r, zc + 0.020))))
for i in range(len(vs)):
    a0, a1 = vs[i]; b0, b1 = vs[(i + 1) % len(vs)]
    bm.faces.new((a0, b0, b1, a1))
bm.to_mesh(me); bm.free()
hb = bpy.data.objects.new("headband", me); bpy.context.collection.objects.link(hb)
hb.modifiers.new("s", "SOLIDIFY").thickness = 0.004; hb.modifiers.new("sub", "SUBSURF").levels = 1
hb.data.materials.append(BLACK)
# hood down: a soft roll of fabric lying round the back of the neck, plus the zip line and drawstrings
neck_z0 = top - 0.255
bpy.ops.mesh.primitive_torus_add(major_radius=0.105, minor_radius=0.032, major_segments=48, minor_segments=12, location=(0, 0.035, neck_z0))
hood = bpy.context.object; hood.name = "hood_down"; hood.scale = (1.0, 0.95, 0.75); hood.rotation_euler = (math.radians(-18), 0, 0)
bpy.ops.object.mode_set(mode="EDIT"); bm = bmesh.from_edit_mesh(hood.data)
bmesh.ops.delete(bm, geom=[f for f in bm.faces if f.calc_center_median().y < -0.06], context="FACES")   # open at the front
bmesh.update_edit_mesh(hood.data); bpy.ops.object.mode_set(mode="OBJECT")
hood.modifiers.new("sub", "SUBSURF").levels = 1; hood.data.materials.append(GREY)
for sx in (-1, 1):   # drawstrings
    bpy.ops.mesh.primitive_cylinder_add(vertices=8, radius=0.0035, depth=0.16, location=(sx * 0.035, -0.105, neck_z0 - 0.13))
    ds = bpy.context.object; ds.rotation_euler = (math.radians(8), 0, 0); ds.data.materials.append(GREY); ds.name = "drawstring"
# chain + cross
neck_z = top - 0.30
bpy.ops.mesh.primitive_torus_add(major_radius=0.072, minor_radius=0.0018, major_segments=64, minor_segments=6, location=(0, -0.035, neck_z - 0.06))
ch = bpy.context.object; ch.name = "chain"; ch.rotation_euler = (math.radians(62), 0, 0); ch.scale = (1, 1.25, 1); ch.data.materials.append(SILVER)
for dims, off in (((0.006, 0.004, 0.032), (0, 0, 0)), ((0.02, 0.004, 0.006), (0, 0, 0.006))):
    bpy.ops.mesh.primitive_cube_add(size=1, location=Vector((0, -0.118, neck_z - 0.155)) + Vector(off))
    cr = bpy.context.object; cr.scale = dims; cr.data.materials.append(SILVER); cr.name = "cross"
# ---------------------------------------------------------------- version B: hand-built coils and a real zip hoodie
if VAR == "b":
    import random
    rnd = random.Random(11)
    HAIR = mat("coils", (0.022, 0.015, 0.011), 0.5)
    hp = HAIR.node_tree.nodes["Principled BSDF"]
    try: hp.inputs["Coat Weight"].default_value = 0.15
    except Exception: pass
    # scalp: head vertices above the ears, not the face, not under the band's front
    scalp = [v for v in hv if v.z > top - 0.125 and (v.z > top - 0.040 or v.y > head_c.y - 0.022) and v.y < head_c.y + 0.12]
    rnd.shuffle(scalp)
    cu = bpy.data.curves.new("coils", "CURVE"); cu.dimensions = "3D"; cu.bevel_depth = 0.0021; cu.bevel_resolution = 1; cu.resolution_u = 2
    for root in (scalp * 3)[:3200]:
        root = root + Vector((rnd.uniform(-0.004, 0.004), rnd.uniform(-0.004, 0.004), rnd.uniform(-0.003, 0.003)))
        out = (root - head_c); out.z *= 0.6; out.y += 0.25 * max(0.0, 0.05 - (root.z - (top - 0.06))) * 10; out.normalize()   # side hair sweeps back, off the face
        L = rnd.uniform(0.045, 0.095) * (0.7 if root.z > top - 0.03 else 1.0)      # shorter on top, fuller round the sides and back
        r = rnd.uniform(0.0035, 0.0055); turns = L / rnd.uniform(0.008, 0.012); ph = rnd.uniform(0, math.tau)
        # a frame along the strand: out from the scalp, then falling under its own weight
        n = max(8, int(turns * 8)); sp = cu.splines.new("POLY"); sp.points.add(n - 1)
        side = out.cross(Vector((0, 0, 1))); side = side.normalized() if side.length > 1e-4 else Vector((1, 0, 0))
        for i in range(n):
            t = i / (n - 1)
            d = (out * (1 - t * 0.7) + Vector((0, 0, -1)) * t * 0.9).normalized()
            up = d.cross(side).normalized()
            centre = root + out * 0.003 + (out * 0.7 + Vector((0, 0, -0.3))) * L * t + out * 0.012 * math.sin(t * math.pi)
            a2 = ph + t * turns * math.tau
            p2 = centre + (side * math.cos(a2) + up * math.sin(a2)) * r * min(1.0, t * 4)
            sp.points[i].co = (p2.x, p2.y, p2.z, 1)
    coils = bpy.data.objects.new("coils", cu); bpy.context.collection.objects.link(coils); cu.materials.append(HAIR)
    # hoodie: zip down the front, kangaroo pocket seam, ribbed cuffs and hem (dark lines on the grey top), hood down
    DARK = mat("zip", (0.08, 0.08, 0.085), 0.4, 0.6)
    sv = [shirt.matrix_world @ v.co for v in shirt.data.vertices] if shirt else []
    if sv:
        fz = [v for v in sv if abs(v.x) < 0.012]
        zt = max(v.z for v in fz if v.z < top - 0.22); zb = min(v.z for v in fz)
        yf = min(v.y for v in fz if zb + 0.05 < v.z < zt - 0.05)
        pts = []
        for i in range(24):
            z = zt - (zt - zb) * i / 23
            near = [v for v in fz if abs(v.z - z) < 0.02]
            y = min(v.y for v in near) if near else yf
            pts.append(Vector((0, y - 0.004, z)))
        zc = bpy.data.curves.new("zip", "CURVE"); zc.dimensions = "3D"; zc.bevel_depth = 0.0035
        sp = zc.splines.new("POLY"); sp.points.add(len(pts) - 1)
        for i, q in enumerate(pts): sp.points[i].co = (q.x, q.y, q.z, 1)
        zo = bpy.data.objects.new("zip", zc); bpy.context.collection.objects.link(zo); zc.materials.append(DARK)

# facial hair: a thin moustache and chin beard painted into the skin texture (stubble speckle through the UVs)
def paint_beard(basemesh):
    import numpy as np
    from PIL import Image, ImageDraw, ImageFilter
    img_node = skin_tree().nodes.get("DiffuseTexture")
    if img_node is None: print("no skin image"); return
    src = bpy.path.abspath(img_node.image.filepath)
    im = Image.open(src).convert("RGB"); W, H = im.size
    mask = Image.new("L", (W, H), 0); dr = ImageDraw.Draw(mask)
    me = basemesh.data; uv = me.uv_layers.active.data
    import numpy as np
    n = len(me.vertices); base = np.zeros(n * 3); me.vertices.foreach_get("co", base); acc = base.copy()
    if me.shape_keys:          # the shaped face = basis + every shape key at its weight (the mask modifier drops vertices)
        kb0 = me.shape_keys.key_blocks[0]; b0 = np.zeros(n * 3); kb0.data.foreach_get("co", b0)
        acc = b0.copy()
        for kb in me.shape_keys.key_blocks[1:]:
            if kb.value == 0 or kb.mute: continue
            k = np.zeros(n * 3); kb.data.foreach_get("co", k); acc += kb.value * (k - b0)
    acc = acc.reshape(-1, 3)
    co = [basemesh.matrix_world @ Vector(acc[i]) for i in range(n)]
    head = [c for c in co if c.z > top - 0.26]
    tip = min(head, key=lambda c: c.y)               # the nose tip is the front-most point of the face
    nz = tip.z
    for poly in me.polygons:
        c = sum((co[i] for i in poly.vertices), Vector()) / len(poly.vertices)
        front = c.y < tip.y + 0.045
        a = 0
        if front and nz - 0.036 < c.z < nz - 0.019 and abs(c.x) < 0.028: a = 255                      # moustache
        elif front and nz - 0.102 < c.z < nz - 0.062 and abs(c.x) < 0.024: a = 255                    # chin beard
        elif nz - 0.10 < c.z < nz - 0.045 and abs(c.x) < 0.058 and c.y < tip.y + 0.07 and not (abs(c.x) < 0.03 and c.z > nz - 0.066): a = 60   # light stubble
        if a:
            pts = [(uv[li].uv[0] * W, (1 - uv[li].uv[1]) * H) for li in poly.loop_indices]
            dr.polygon(pts, fill=a)
    mask = mask.filter(ImageFilter.GaussianBlur(W / 900))
    rng = np.random.default_rng(3)
    speck = (rng.random((H, W)) < 0.75).astype(np.float32)
    mk = np.asarray(mask, dtype=np.float32) / 255.0 * speck
    arr = np.asarray(im, dtype=np.float32)
    dark = np.array([22, 15, 11], dtype=np.float32)
    arr = arr * (1 - mk[..., None] * 0.85) + dark * (mk[..., None] * 0.85)
    outp = os.path.join(OUT, f"skin_{VAR}_beard.png"); Image.fromarray(arr.clip(0, 255).astype(np.uint8)).save(outp)
    img_node.image = bpy.data.images.load(outp)
    print("[player] beard painted into", outp)
paint_beard(h)

# ---------------------------------------------------------------- render
scn = bpy.context.scene
scn.render.engine = "CYCLES"; scn.cycles.samples = 48; scn.cycles.use_denoising = True
scn.render.resolution_x, scn.render.resolution_y = 720, 900
w = bpy.data.worlds.new("w"); scn.world = w; w.use_nodes = True
w.node_tree.nodes["Background"].inputs["Color"].default_value = (0.32, 0.33, 0.35, 1); w.node_tree.nodes["Background"].inputs["Strength"].default_value = 0.35
def light(loc, energy, size=1.0):
    bpy.ops.object.light_add(type="AREA", location=loc); L = bpy.context.object; L.data.energy = energy; L.data.size = size
    L.rotation_euler = (Vector((0, 0, top - 0.2)) - Vector(loc)).to_track_quat("-Z", "Y").to_euler()
light((-1.2, -1.6, top + 0.4), 45); light((1.4, -1.0, top), 18); light((0.3, 1.5, top + 0.6), 30)
scn.view_settings.view_transform = "AgX"; scn.view_settings.look = "AgX - Medium High Contrast" if "AgX - Medium High Contrast" in [l.name for l in []] else "None"
bpy.ops.object.camera_add(); cam = bpy.context.object; scn.camera = cam; cam.data.lens = 85
for name, ang, dist, zc in (("front", 0, 1.25, top - 0.16), ("three_quarter", 35, 1.25, top - 0.16), ("side", 90, 1.25, top - 0.16), ("full", 20, 4.4, top * 0.52)):
    a = math.radians(ang)
    cam.location = Vector((math.sin(a) * dist, -math.cos(a) * dist, zc + 0.02))
    cam.rotation_euler = (Vector((0, 0, zc)) - cam.location).to_track_quat("-Z", "Y").to_euler()
    scn.render.filepath = os.path.join(OUT, f"mpfb_{VAR}_{name}.png")
    bpy.ops.render.render(write_still=True)
bpy.ops.wm.save_as_mainfile(filepath=os.path.join(OUT, f"player_mpfb_{VAR}.blend"))
print("[player] done", OUT)

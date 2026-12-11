#!/usr/bin/env python3
"""Photoreal patient room at MediPro Glass City Hospital (ProMedica Toledo Hospital, West Toledo) for the game's
opening scene (scripts/opening.gd, owner 2026-12-11).

Builds the room in Blender with real proportions (4.8 x 6.0 m, 2.75 m drop ceiling) and exports a GLB:
  shell: sheet-vinyl floor with cove base, painted plaster walls with a bumper rail, 2x2 ft acoustic tile ceiling
         with two LED troffers and sprinkler heads, aluminium window with half-lowered blinds over a photo backdrop (crop of Poly Haven mall_parking_lot, CC0),
         corridor door with a vision panel and lever handle;
  care: electric bed (frame, wheels, raised head section, mattress, sheet, pillow, folded blanket, four side rails,
        foot-board controls), headwall (rail, outlets, green O2 flowmeter, suction), patient monitor on an arm,
        IV pole with a bag and line, privacy curtain on a ceiling track (folded mesh), over-bed table with a cup;
  room: teal vinyl visitor recliner, wall TV, whiteboard (MediPro Glass City Hospital header), clock, sink vanity with mirror, soap and
        sanitiser dispensers, sharps box, waste bin.
Markers (empties) the game reads: MK_cam_bed, MK_det_spot, MK_mirror_stand, MK_mirror_cam, MK_lamp_1, MK_lamp_2,
MK_window_light.

Coordinates in this file are GAME coordinates (x east, y up, z toward the door wall); G() converts to Blender.
usage: bpy-python hospital_room.py -- TEXDIR OUT.glb [PREVIEW_DIR]
       TEXDIR from hospital_textures.py plus Poly Haven beige_wall_001 / cotton_jersey / jersey_melange /
       fabric_leather_02 / laminate_floor_02 (1k, fetch_polyhaven.py)."""
import math, os, sys
import bpy, bmesh
from mathutils import Vector, Matrix

argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else sys.argv[1:]
TEX, OUT = argv[0], argv[1]
PREVIEW = argv[2] if len(argv) > 2 else ""

W, D, H = 4.8, 6.0, 2.75            # room width (x), depth (z), ceiling height
X0, X1, Z0, Z1 = -W / 2, W / 2, -D / 2, D / 2

def G(x, y, z):
    return Vector((x, -z, y))

bpy.ops.wm.read_factory_settings(use_empty=True)
scene = bpy.context.scene

# ------------------------------------------------------------------ materials
_mats = {}
def tex_node(nt, name, non_color=False):
    path = os.path.join(TEX, name)
    if not os.path.exists(path): return None
    n = nt.nodes.new("ShaderNodeTexImage")
    n.image = bpy.data.images.load(path, check_existing=True)
    if non_color: n.image.colorspace_settings.name = "Non-Color"
    return n

def mat(name, color=(0.8, 0.8, 0.8), rough=0.5, metal=0.0, tex=None, emit=None, emit_strength=1.0, alpha=1.0, tint=None):
    """tex = texture set prefix in TEX (diff/nor/rough). tint multiplies the diffuse (glTF baseColorFactor)."""
    if name in _mats: return _mats[name]
    m = bpy.data.materials.new(name); m.use_nodes = True
    nt = m.node_tree; b = nt.nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value = (*color, 1.0)
    b.inputs["Roughness"].default_value = rough
    b.inputs["Metallic"].default_value = metal
    if tex:
        d = tex_node(nt, tex + "_diff.jpg")
        if d:
            if tint:
                mx = nt.nodes.new("ShaderNodeMix"); mx.data_type = "RGBA"; mx.blend_type = "MULTIPLY"
                mx.inputs["Factor"].default_value = 1.0
                nt.links.new(d.outputs["Color"], mx.inputs[6]); mx.inputs[7].default_value = (*tint, 1.0)
                nt.links.new(mx.outputs[2], b.inputs["Base Color"])
            else:
                nt.links.new(d.outputs["Color"], b.inputs["Base Color"])
        r = tex_node(nt, tex + "_rough.jpg", True)
        if r: nt.links.new(r.outputs["Color"], b.inputs["Roughness"])
        n = tex_node(nt, tex + "_nor.jpg", True)
        if n:
            nm = nt.nodes.new("ShaderNodeNormalMap"); nt.links.new(n.outputs["Color"], nm.inputs["Color"])
            nt.links.new(nm.outputs["Normal"], b.inputs["Normal"])
    if emit is not None:
        if isinstance(emit, str):
            e = tex_node(nt, emit)
            nt.links.new(e.outputs["Color"], b.inputs["Emission Color"])
            nt.links.new(e.outputs["Color"], b.inputs["Base Color"])
        else:
            b.inputs["Emission Color"].default_value = (*emit, 1.0)
        b.inputs["Emission Strength"].default_value = emit_strength
    if alpha < 1.0:
        b.inputs["Alpha"].default_value = alpha
        m.blend_method = "BLEND" if hasattr(m, "blend_method") else None
        try: m.surface_render_method = "BLENDED"
        except Exception: pass
    _mats[name] = m
    return m

M = {
    "floor": mat("vinyl_floor", tex="hosp_vinyl", rough=0.4),
    "cove": mat("cove_base", (0.36, 0.36, 0.34), 0.45),
    "wall": mat("wall_paint", tex="hosp_wall", rough=0.85),
    "wall_accent": mat("wall_accent", tex="hosp_wall", tint=(0.72, 0.8, 0.78), rough=0.85),
    "ceiling": mat("ceiling_tile", tex="hosp_ceiling", rough=0.9),
    "rail": mat("bumper_rail", (0.72, 0.68, 0.6), 0.35),
    "alu": mat("aluminium", (0.78, 0.79, 0.8), 0.32, 1.0),
    "steel": mat("brushed_steel", (0.75, 0.76, 0.77), 0.25, 1.0),
    "chrome": mat("chrome", (0.9, 0.9, 0.92), 0.06, 1.0),
    "glass": mat("glass", (0.7, 0.8, 0.85), 0.02, 0.0, alpha=0.18),
    "sky": mat("window_view", (0.65, 0.78, 0.92), 1.0, emit="hosp_window_diff.jpg", emit_strength=1.0),
    "blind": mat("blind_slats", (0.86, 0.85, 0.8), 0.5),
    "troffer": mat("led_panel", (0.98, 0.98, 1.0), 0.3, emit=(1.0, 0.98, 0.94), emit_strength=1.6),
    "bed_frame": mat("bed_frame", (0.78, 0.79, 0.8), 0.45),
    "bed_dark": mat("bed_dark_plastic", (0.22, 0.23, 0.25), 0.5),
    "bed_blue": mat("bed_blue_trim", (0.17, 0.36, 0.58), 0.45),
    "rail_plastic": mat("rail_plastic", (0.84, 0.85, 0.86), 0.35),
    "mattress": mat("mattress_vinyl", (0.18, 0.3, 0.45), 0.35),
    "sheet": mat("sheet", tex="hosp_sheet", rough=0.9),
    "blanket": mat("blanket", tex="jersey_melange", tint=(0.85, 0.92, 1.0), rough=0.95),
    "pillow": mat("pillow", tex="hosp_sheet", rough=0.9),
    "laminate": mat("wood_laminate", tex="laminate_floor_02", rough=0.45),
    "plastic_w": mat("white_plastic", (0.9, 0.9, 0.88), 0.4),
    "plastic_g": mat("grey_plastic", (0.55, 0.56, 0.57), 0.45),
    "green": mat("o2_green", (0.12, 0.55, 0.3), 0.35),
    "screen": mat("monitor_screen", (0.02, 0.02, 0.02), 0.15, emit="hosp_screen_diff.jpg", emit_strength=1.4),
    "tv_glass": mat("tv_glass", (0.01, 0.01, 0.012), 0.08),
    "curtain": mat("privacy_curtain", tex="hosp_curtain", rough=0.9),
    "mesh": mat("curtain_mesh", (0.9, 0.9, 0.88), 0.9, alpha=0.55),
    "ivbag": mat("iv_bag", (0.9, 0.93, 0.95), 0.1, alpha=0.45),
    "door": mat("door_laminate", tex="laminate_floor_02", tint=(0.95, 0.85, 0.72), rough=0.5),
    "whiteboard": mat("whiteboard", (0.96, 0.96, 0.95), 0.15, tex="hosp_whiteboard"),
    "recliner": mat("recliner_vinyl", tex="fabric_leather_02", tint=(0.55, 0.75, 0.78), rough=0.45),
    "mirror": mat("mirror", (0.95, 0.95, 0.95), 0.0, 1.0),
    "counter": mat("solid_surface", (0.88, 0.87, 0.84), 0.3),
    "red": mat("sharps_red", (0.65, 0.08, 0.06), 0.35),
    "clock_face": mat("clock_face", (0.95, 0.95, 0.94), 0.4),
    "black": mat("black", (0.03, 0.03, 0.03), 0.4),
}

# ------------------------------------------------------------------ geometry helpers
def _obj(name, bm, material, parent=None):
    me = bpy.data.meshes.new(name); bm.to_mesh(me); bm.free()
    o = bpy.data.objects.new(name, me); bpy.context.collection.objects.link(o)
    if material: o.data.materials.append(material)
    if parent: o.parent = parent
    return o

def uv_box(o, size=1.0):
    """World-scale box UVs (texture repeats every `size` metres)."""
    me = o.data
    if not me.uv_layers: me.uv_layers.new()
    uv = me.uv_layers.active.data
    mw = o.matrix_world
    for poly in me.polygons:
        n = poly.normal
        ax = max(range(3), key=lambda i: abs(n[i]))
        for li in poly.loop_indices:
            v = mw @ me.vertices[me.loops[li].vertex_index].co
            if ax == 0: u, w = v.y, v.z
            elif ax == 1: u, w = v.x, v.z
            else: u, w = v.x, v.y
            uv[li].uv = (u / size, w / size)

def box(name, size, center, material, uv=1.0, bevel=0.0, rot=None):
    """size/center in GAME coords (sx, sy, sz)."""
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
    bmesh.ops.scale(bm, vec=Vector((size[0], size[2], size[1])), verts=bm.verts)
    o = _obj(name, bm, material)
    o.location = G(*center)
    if rot: o.rotation_euler = rot
    if bevel > 0:
        b = o.modifiers.new("bevel", "BEVEL"); b.width = bevel; b.segments = 3; b.limit_method = "ANGLE"
    bpy.context.view_layer.update()
    uv_box(o, uv)
    return o

def cyl(name, r, h, center, material, axis="y", verts=24, r2=None):
    bm = bmesh.new()
    bmesh.ops.create_cone(bm, cap_ends=True, cap_tris=False, segments=verts, radius1=r, radius2=r if r2 is None else r2, depth=h)
    o = _obj(name, bm, material)
    o.location = G(*center)
    if axis == "x": o.rotation_euler = (0, math.pi / 2, 0)
    elif axis == "z": o.rotation_euler = (math.pi / 2, 0, 0)
    bpy.context.view_layer.update()
    uv_box(o, 0.5)
    return o

def plane(name, w, h, center, normal, material, uv=1.0, fit=False, flip=False):
    """A w x h rectangle facing `normal` ('+x','-x','+z','-z','-y')."""
    bm = bmesh.new()
    bmesh.ops.create_grid(bm, x_segments=1, y_segments=1, size=0.5)
    bmesh.ops.scale(bm, vec=Vector((w, h, 1)), verts=bm.verts)
    o = _obj(name, bm, material)
    rots = {"+x": (math.pi / 2, 0, math.pi / 2), "-x": (math.pi / 2, 0, -math.pi / 2), "-z": (math.pi / 2, 0, 0),
            "+z": (math.pi / 2, 0, math.pi), "-y": (math.pi, 0, 0), "+y": (0, 0, 0)}
    o.rotation_euler = rots[normal]
    o.location = G(*center)
    bpy.context.view_layer.update()
    uv_box(o, uv)
    # plane UV from its own extent (box UV can squash for vertical planes)
    me = o.data; uvl = me.uv_layers.active.data
    for poly in me.polygons:
        for li in poly.loop_indices:
            co = me.vertices[me.loops[li].vertex_index].co
            if fit: uvl[li].uv = ((co.x + w / 2) / w, (co.y + h / 2) / h)    # an image fills the plane
            else: uvl[li].uv = ((co.x + w / 2) / uv, (co.y + h / 2) / uv)
            if flip: uvl[li].uv = (uvl[li].uv[0], 1.0 - uvl[li].uv[1])
    return o

def marker(name, pos, look_at=None):
    e = bpy.data.objects.new(name, None); bpy.context.collection.objects.link(e)
    e.location = G(*pos)
    if look_at is not None:
        d = (G(*look_at) - G(*pos)).normalized()
        e.rotation_mode = "QUATERNION"; e.rotation_quaternion = d.to_track_quat("-Z", "Y")
    return e

# ------------------------------------------------------------------ shell
plane("floor", W, D, (0, 0, 0), "+y", M["floor"], 2.0)
# ceiling: tile texture repeats per 0.61 m tile
plane("ceiling", W, D, (0, H, 0), "-y", M["ceiling"], 0.61)
WT = 0.12
def wall_piece(name, x0, x1, y0, y1, z0, z1, accent=False):
    box(name, (x1 - x0, y1 - y0, z1 - z0), ((x0 + x1) / 2, (y0 + y1) / 2, (z0 + z1) / 2), M["wall_accent" if accent else "wall"], 1.5)
# back (headwall side, z = Z0): accent colour behind the bed
wall_piece("wall_back", X0, X1, 0, H, Z0 - WT, Z0, accent=True)
# door wall (z = Z1)
wall_piece("wall_front", X0, X1, 0, H, Z1, Z1 + WT)
# corridor side (x = X0) with a door opening z 1.55..2.65
wall_piece("wall_left_a", X0 - WT, X0, 0, H, Z0, 1.55)
wall_piece("wall_left_b", X0 - WT, X0, 0, H, 2.65, Z1)
wall_piece("wall_left_head", X0 - WT, X0, 2.2, H, 1.55, 2.65)
# window side (x = X1): window z -2.6..-0.4, y 0.85..2.3
WZ0, WZ1, WY0, WY1 = -2.6, -0.4, 0.85, 2.3
wall_piece("wall_right_a", X1, X1 + WT, 0, H, Z0, WZ0)
wall_piece("wall_right_b", X1, X1 + WT, 0, H, WZ1, Z1)
wall_piece("wall_right_sill", X1, X1 + WT, 0, WY0, WZ0, WZ1)
wall_piece("wall_right_head", X1, X1 + WT, WY1, H, WZ0, WZ1)
# cove base and bumper rail all round
for nm, (sx, sz, cx, cz) in {"n": (W, 0.012, 0, Z0 + 0.006), "s": (W, 0.012, 0, Z1 - 0.006),
                              "w": (0.012, D, X0 + 0.006, 0), "e": (0.012, D, X1 - 0.006, 0)}.items():
    box("cove_" + nm, (sx, 0.1, sz), (cx, 0.05, cz), M["cove"])
    box("bumper_" + nm, (sx if sx > 1 else 0.03, 0.14, sz if sz > 1 else 0.03), (cx, 0.92, cz), M["rail"], bevel=0.008)
# window: aluminium frame, mullion, glass, sky backdrop, sill, blinds half down
box("win_sill", (0.25, 0.03, WZ1 - WZ0 + 0.1), (X1 - 0.08, WY0, (WZ0 + WZ1) / 2), M["counter"], bevel=0.005)
for i, z in enumerate([WZ0, (WZ0 + WZ1) / 2, WZ1]):
    box("win_mullion_%d" % i, (0.06, WY1 - WY0, 0.05), (X1 + 0.03, (WY0 + WY1) / 2, z), M["alu"])
for i, y in enumerate([WY0, WY1]):
    box("win_rail_%d" % i, (0.06, 0.05, WZ1 - WZ0), (X1 + 0.03, y, (WZ0 + WZ1) / 2), M["alu"])
plane("win_glass", WZ1 - WZ0, WY1 - WY0, (X1 + 0.04, (WY0 + WY1) / 2, (WZ0 + WZ1) / 2), "-x", M["glass"])
vw = plane("win_view", 9.0, 4.5, (X1 + 2.5, 1.2, (WZ0 + WZ1) / 2), "-x", M["sky"], fit=True, flip=True)
box("blind_head", (0.06, 0.06, WZ1 - WZ0), (X1 - 0.05, WY1 - 0.04, (WZ0 + WZ1) / 2), M["blind"])
yb = WY1 - 0.08
while yb > 1.6:                                                   # slats down to ~1.6 m, tilted half open
    box("blind_slat", (0.025, 0.002, WZ1 - WZ0 - 0.04), (X1 - 0.05, yb, (WZ0 + WZ1) / 2), M["blind"], rot=None)
    yb -= 0.025
box("blind_bottom", (0.03, 0.015, WZ1 - WZ0 - 0.04), (X1 - 0.05, yb, (WZ0 + WZ1) / 2), M["blind"])
# door: laminate slab, vision panel, lever, kick plate, frame
box("door_slab", (0.045, 2.13, 1.05), (X0 + 0.02, 1.065, 2.1), M["door"], 1.0)
box("door_vision", (0.05, 0.6, 0.12), (X0 + 0.02, 1.5, 1.85), M["glass"])
box("door_lever", (0.07, 0.02, 0.14), (X0 + 0.08, 1.0, 2.5), M["steel"], bevel=0.005)
box("door_kick", (0.05, 0.25, 1.0), (X0 + 0.025, 0.13, 2.1), M["steel"])
for z in (1.55, 2.65):
    box("door_jamb", (0.14, 2.2, 0.05), (X0 + 0.0, 1.1, z), M["alu"])
box("door_head", (0.14, 0.05, 1.15), (X0, 2.22, 2.1), M["alu"])
# ceiling: two LED troffers and sprinklers
for i, (x, z) in enumerate([(-0.4, -1.7), (0.6, 1.0)]):
    box("troffer_frame_%d" % i, (0.64, 0.03, 1.24), (x, H - 0.012, z), M["plastic_w"])
    plane("troffer_%d" % i, 0.58, 1.18, (x, H - 0.03, z), "-y", M["troffer"])
for x, z in [(-1.6, -0.2), (1.3, -2.0), (1.2, 2.2)]:
    cyl("sprinkler", 0.03, 0.04, (x, H - 0.02, z), M["chrome"])

# ------------------------------------------------------------------ headwall and bed
BX, BZ = -0.55, -1.75          # bed centre (head toward Z0)
box("headwall_panel", (2.6, 0.36, 0.06), (BX, 1.45, Z0 + 0.03), M["plastic_w"], bevel=0.01)
box("headwall_rail", (2.6, 0.05, 0.05), (BX, 1.2, Z0 + 0.04), M["alu"])
for i, x in enumerate([-1.6, -1.35, 0.3, 0.55]):
    box("outlet_%d" % i, (0.08, 0.12, 0.02), (BX + x * 0.6, 1.45, Z0 + 0.07), M["plastic_w"])
    box("outlet_face_%d" % i, (0.03, 0.05, 0.01), (BX + x * 0.6, 1.45, Z0 + 0.08), M["plastic_g"])
box("o2_port", (0.08, 0.08, 0.04), (BX + 0.8, 1.45, Z0 + 0.08), M["green"])
cyl("o2_flowmeter", 0.025, 0.16, (BX + 0.8, 1.32, Z0 + 0.13), M["glass"])
cyl("o2_knob", 0.02, 0.03, (BX + 0.8, 1.42, Z0 + 0.15), M["green"], axis="z")
cyl("suction_canister", 0.07, 0.2, (BX - 1.0, 1.25, Z0 + 0.13), M["ivbag"])
box("nurse_call", (0.1, 0.14, 0.03), (BX + 1.1, 1.45, Z0 + 0.08), M["plastic_w"])
box("overbed_light", (1.2, 0.1, 0.16), (BX, 2.05, Z0 + 0.08), M["plastic_w"], bevel=0.01)
plane("overbed_light_glow", 1.1, 0.12, (BX, 2.0, Z0 + 0.12), "-y", M["troffer"])
# bed frame
L, Wb = 2.15, 0.95
box("bed_base", (Wb - 0.1, 0.12, L - 0.3), (BX, 0.28, BZ), M["bed_dark"], bevel=0.02)
box("bed_deck", (Wb, 0.06, L), (BX, 0.42, BZ), M["bed_frame"], bevel=0.02)
for sx in (-1, 1):
    for sz in (-1, 1):
        cyl("bed_caster", 0.055, 0.05, (BX + sx * 0.36, 0.06, BZ + sz * 0.85), M["bed_dark"], axis="x")
        cyl("bed_leg", 0.025, 0.2, (BX + sx * 0.36, 0.18, BZ + sz * 0.85), M["steel"])
# mattress: flat foot part + raised head section (35 degrees)
HL = 0.8                                      # head section length
box("mattress_foot", (Wb - 0.06, 0.16, L - HL - 0.05), (BX, 0.53, BZ + HL / 2 + 0.02), M["mattress"], bevel=0.04)
ang = math.radians(35)
hc = (BX, 0.53 + math.sin(ang) * HL / 2, BZ - L / 2 + HL / 2 * (1 + (1 - math.cos(ang))) - 0.02)
box("mattress_head", (Wb - 0.06, 0.16, HL), hc, M["mattress"], bevel=0.04, rot=(-ang, 0, 0))
box("sheet_foot", (Wb - 0.02, 0.02, L - HL), (BX, 0.62, BZ + HL / 2 + 0.02), M["sheet"], 0.8, bevel=0.01)
box("sheet_head", (Wb - 0.02, 0.02, HL), (hc[0], hc[1] + 0.09 * math.cos(ang), hc[2] + 0.09 * math.sin(ang) * -1 + 0.0), M["sheet"], 0.8, bevel=0.01, rot=(-ang, 0, 0))
# pillow: a soft rounded slab against the head section
pil = box("pillow", (0.62, 0.13, 0.42), (BX, hc[1] + 0.2, hc[2] - 0.12), M["pillow"], 0.8, bevel=0.05, rot=(-ang, 0, 0))
# blanket over the legs, folded back at the waist
box("blanket", (Wb + 0.04, 0.035, 1.05), (BX, 0.65, BZ + 0.48), M["blanket"], 0.6, bevel=0.012)
box("blanket_fold", (Wb + 0.04, 0.05, 0.22), (BX, 0.685, BZ - 0.08), M["blanket"], 0.6, bevel=0.02)
for sx in (-1, 1):                                             # blanket hanging over the sides
    box("blanket_side", (0.02, 0.22, 1.05), (BX + sx * (Wb / 2 + 0.03), 0.56, BZ + 0.48), M["blanket"], 0.6)
# head and foot boards
box("headboard", (Wb + 0.04, 0.5, 0.05), (BX, 0.75, BZ - L / 2 - 0.02), M["laminate"], bevel=0.015)
box("footboard", (Wb + 0.04, 0.42, 0.06), (BX, 0.66, BZ + L / 2 + 0.02), M["laminate"], bevel=0.015)
box("footboard_panel", (0.34, 0.16, 0.01), (BX, 0.7, BZ + L / 2 + 0.055), M["bed_dark"])
# side rails: 2 per side, white plastic with blue trim
for sx in (-1, 1):
    for i, (zc, ln) in enumerate([(BZ - L / 2 + 0.45, 0.72), (BZ + 0.45, 0.9)]):
        x = BX + sx * (Wb / 2 + 0.02)
        box("side_rail_%d" % i, (0.035, 0.3, ln), (x, 0.78, zc), M["rail_plastic"], bevel=0.012)
        box("side_rail_trim_%d" % i, (0.04, 0.03, ln - 0.06), (x, 0.92, zc), M["bed_blue"], bevel=0.005)
        box("side_rail_slot_%d" % i, (0.04, 0.12, ln - 0.25), (x, 0.76, zc), M["bed_dark"])
# call pendant on a cord
box("pendant", (0.05, 0.14, 0.03), (BX + 0.35, 0.67, BZ - 0.3), M["plastic_w"], bevel=0.008)

# ------------------------------------------------------------------ monitor, IV, curtain, table
mx, mz = BX - 0.95, Z0 + 0.25
box("monitor_arm_mount", (0.1, 0.2, 0.06), (mx, 1.7, Z0 + 0.04), M["plastic_g"])
box("monitor_arm", (0.05, 0.05, 0.3), (mx, 1.72, Z0 + 0.2), M["plastic_g"])
box("monitor_body", (0.36, 0.28, 0.08), (mx, 1.72, mz + 0.12), M["plastic_w"], bevel=0.015, rot=(0, 0, math.radians(-20)))
mon = plane("monitor_screen", 0.31, 0.23, (mx + 0.014, 1.72, mz + 0.165), "+z", M["screen"], fit=True, flip=True)
mon.rotation_euler.z = math.radians(-20)
# IV pole on the window side of the bed head
ivx, ivz = BX + 0.85, BZ - 0.75
for k in range(5):
    a = k * 2 * math.pi / 5
    box("iv_leg", (0.32, 0.025, 0.03), (ivx + 0.15 * math.cos(a), 0.06, ivz + 0.15 * math.sin(a)), M["steel"], rot=(0, 0, -a))
    cyl("iv_wheel", 0.03, 0.02, (ivx + 0.3 * math.cos(a), 0.03, ivz + 0.3 * math.sin(a)), M["bed_dark"], axis="x")
cyl("iv_pole", 0.012, 1.95, (ivx, 1.05, ivz), M["chrome"])
cyl("iv_hook_bar", 0.008, 0.3, (ivx, 2.0, ivz), M["chrome"], axis="x")
box("iv_bag", (0.12, 0.2, 0.03), (ivx + 0.1, 1.85, ivz), M["ivbag"], bevel=0.015)
box("iv_pump", (0.14, 0.18, 0.12), (ivx, 1.25, ivz + 0.04), M["plastic_w"], bevel=0.01)
plane("iv_pump_screen", 0.08, 0.05, (ivx, 1.29, ivz + 0.101), "+z", M["screen"], fit=True, flip=True)
# IV line: a sagging tube from the bag to the pump to the bed
crv = bpy.data.curves.new("iv_line", "CURVE"); crv.dimensions = "3D"; crv.bevel_depth = 0.003
sp = crv.splines.new("BEZIER"); pts = [(ivx + 0.1, 1.75, ivz), (ivx, 1.35, ivz + 0.1), (ivx - 0.15, 0.95, ivz + 0.3), (BX + 0.3, 0.72, BZ - 0.2)]
sp.bezier_points.add(len(pts) - 1)
for bp, p in zip(sp.bezier_points, pts):
    bp.co = G(*p); bp.handle_left_type = bp.handle_right_type = "AUTO"
ivl = bpy.data.objects.new("iv_line", crv); bpy.context.collection.objects.link(ivl); crv.materials.append(M["ivbag"])
# privacy curtain: ceiling track around the bed's window side, curtain bunched at the head wall
tx = BX + Wb / 2 + 0.6
box("curtain_track_long", (0.03, 0.03, 3.2), (tx, H - 0.06, Z0 + 1.6), M["alu"])
box("curtain_track_foot", (2.0, 0.03, 0.03), (tx - 1.0, H - 0.06, Z0 + 3.2), M["alu"])
def curtain(name, z0, z1, folds, x, depth=0.09):
    n = 64
    bm = bmesh.new()
    top, bot = H - 0.62, 0.32
    verts = []
    for i in range(n + 1):
        t = i / n
        z = z0 + (z1 - z0) * t
        dx = math.sin(t * folds * 2 * math.pi) * depth
        verts.append((bm.verts.new(G(x + dx, top, z)), bm.verts.new(G(x + dx * 1.15, bot, z))))
    uvs = []
    for i in range(n):
        f = bm.faces.new([verts[i][0], verts[i + 1][0], verts[i + 1][1], verts[i][1]])
    o = _obj(name, bm, M["curtain"])
    me = o.data; me.uv_layers.new(); uvl = me.uv_layers.active.data
    for poly in me.polygons:
        for li in poly.loop_indices:
            v = me.vertices[me.loops[li].vertex_index].co
            uvl[li].uv = ((-v.y - z0) / 0.6, (v.z - bot) / 0.6)
    s = o.modifiers.new("solid", "SOLIDIFY"); s.thickness = 0.004
    return o
curtain("curtain", Z0 + 0.05, Z0 + 0.95, 7, tx)
plane("curtain_mesh_band", 0.9, 0.5, (tx, H - 0.37, Z0 + 0.5), "-x", M["mesh"])
for k in range(10):
    cyl("curtain_glide", 0.012, 0.03, (tx, H - 0.09, Z0 + 0.06 + k * 0.09), M["plastic_w"])
# over-bed table across the foot of the bed
otx, otz = BX, BZ + 0.55
box("otable_base", (0.65, 0.04, 0.4), (otx + 0.55, 0.06, otz), M["plastic_g"])
cyl("otable_column", 0.03, 0.8, (otx + 0.7, 0.48, otz), M["steel"])
box("otable_top", (0.82, 0.03, 0.4), (otx + 0.25, 0.9, otz), M["laminate"], bevel=0.008)
cyl("cup", 0.035, 0.1, (otx + 0.05, 0.965, otz + 0.05), M["plastic_w"], r2=0.04)
cyl("cup_lid", 0.042, 0.01, (otx + 0.05, 1.02, otz + 0.05), M["plastic_w"])
box("tissue_box", (0.12, 0.08, 0.22), (otx + 0.4, 0.955, otz - 0.05), M["plastic_w"])

# ------------------------------------------------------------------ room furniture
# wall TV opposite the bed (door wall), whiteboard and clock on the corridor wall
box("tv_bracket", (0.2, 0.2, 0.06), (BX, 2.0, Z1 - 0.03), M["black"])
box("tv_body", (0.98, 0.58, 0.05), (BX, 2.0, Z1 - 0.09), M["black"], bevel=0.006)
plane("tv_screen", 0.94, 0.54, (BX, 2.0, Z1 - 0.116), "-z", M["tv_glass"])
box("whiteboard_frame", (0.03, 0.82, 1.22), (X0 + 0.015, 1.55, -0.6), M["alu"])
wbp = plane("whiteboard", 1.18, 0.78, (X0 + 0.032, 1.55, -0.6), "+x", M["whiteboard"], fit=True, flip=True)
box("marker_tray", (0.06, 0.02, 0.5), (X0 + 0.05, 1.14, -0.6), M["alu"])
cyl("clock_rim", 0.16, 0.04, (X0 + 0.02, 2.25, -0.6), M["black"], axis="x")
plane("clock_face", 0.27, 0.27, (X0 + 0.045, 2.25, -0.6), "+x", M["clock_face"], fit=True)
box("clock_hand_h", (0.005, 0.08, 0.012), (X0 + 0.05, 2.28, -0.6), M["black"])
box("clock_hand_m", (0.005, 0.012, 0.11), (X0 + 0.05, 2.25, -0.55), M["black"])
# sink vanity with mirror on the door wall, window end
sx_, sz_ = 1.4, Z1 - 0.3
box("vanity", (0.9, 0.82, 0.55), (sx_, 0.41, sz_), M["laminate"], bevel=0.01)
box("counter", (0.95, 0.04, 0.6), (sx_, 0.84, sz_), M["counter"], bevel=0.008)
cyl("basin", 0.18, 0.05, (sx_, 0.84, sz_ - 0.02), M["plastic_w"], r2=0.16)
cyl("faucet", 0.015, 0.22, (sx_, 0.97, sz_ + 0.18), M["chrome"])
box("faucet_spout", (0.02, 0.02, 0.14), (sx_, 1.07, sz_ + 0.11), M["chrome"])
box("mirror_frame", (0.84, 1.04, 0.02), (sx_, 1.62, Z1 - 0.01), M["steel"])
plane("mirror", 0.8, 1.0, (sx_, 1.62, Z1 - 0.022), "-z", M["mirror"])
box("towel_dispenser", (0.3, 0.38, 0.12), (sx_ + 0.75, 1.35, Z1 - 0.06), M["plastic_w"], bevel=0.015)
box("soap", (0.12, 0.22, 0.1), (sx_ - 0.6, 1.2, Z1 - 0.05), M["plastic_w"], bevel=0.01)
box("sanitizer", (0.11, 0.24, 0.09), (X0 + 0.05, 1.3, 1.3), M["plastic_w"], bevel=0.01)
box("glove_box", (0.08, 0.3, 0.26), (X0 + 0.05, 1.3, 1.05), M["plastic_w"])
box("sharps", (0.18, 0.28, 0.14), (X0 + 0.07, 1.25, 0.6), M["red"], bevel=0.01)
cyl("waste_bin", 0.17, 0.42, (X0 + 0.3, 0.21, 0.6), M["plastic_g"], r2=0.19)
box("wardrobe", (0.6, 2.0, 0.9), (X0 + 0.3, 1.0, 0.0 - 1.9), M["laminate"], bevel=0.01)
# visitor recliner by the window: teal vinyl seat and back on a steel base, laminate arm caps
rx, rz, rr = 1.75, 0.55, math.radians(-40)
def rbox(name, size, off, m, bev=0.04, rot=None):
    c, sn = math.cos(rr), math.sin(rr)
    x = rx + off[0] * c + off[2] * sn; z = rz - off[0] * sn + off[2] * c
    o = box(name, size, (x, off[1], z), m, 0.5, bevel=bev)
    o.rotation_euler = (rot[0] if rot else 0, 0, rr)
    return o
rbox("recliner_base", (0.62, 0.12, 0.6), (0, 0.1, 0), M["steel"], 0.01)
rbox("recliner_seat", (0.58, 0.18, 0.6), (0, 0.42, 0.02), M["recliner"])
rbox("recliner_back", (0.58, 0.72, 0.16), (0, 0.82, 0.34), M["recliner"], rot=(math.radians(-12), 0, 0))
rbox("recliner_head", (0.5, 0.2, 0.12), (0, 1.15, 0.38), M["recliner"], 0.05)
for sx in (-1, 1):
    rbox("recliner_arm", (0.1, 0.36, 0.62), (sx * 0.34, 0.45, 0.04), M["recliner"], 0.03)
    rbox("recliner_armcap", (0.12, 0.03, 0.6), (sx * 0.34, 0.64, 0.04), M["laminate"], 0.01)

# ------------------------------------------------------------------ markers for the game
marker("MK_cam_bed", (BX, 1.3, BZ - 0.45), look_at=(BX + 1.15, 1.6, BZ + 0.2))
marker("MK_det_spot", (BX + 1.15, 0, BZ + 0.2), look_at=(BX, 0, BZ - 0.6))
marker("MK_mirror_stand", (sx_, 0, Z1 - 0.95))
marker("MK_mirror_cam", (sx_, 1.62, Z1 - 0.12), look_at=(sx_, 1.55, Z1 - 0.95))
marker("MK_lamp_1", (-0.4, H - 0.25, -1.7)); marker("MK_lamp_2", (0.6, H - 0.25, 1.0))
marker("MK_window_light", (X1 - 0.3, 1.7, (WZ0 + WZ1) / 2))

# ------------------------------------------------------------------ export
bpy.ops.export_scene.gltf(filepath=OUT, export_format="GLB", export_apply=True, export_lights=False,
                          export_cameras=False, export_extras=False, export_image_format="JPEG", export_jpeg_quality=88)
print("exported", OUT, os.path.getsize(OUT) // 1024, "KB")

# ------------------------------------------------------------------ preview renders (Cycles)
if PREVIEW:
    os.makedirs(PREVIEW, exist_ok=True)
    scene.render.engine = "CYCLES"; scene.cycles.samples = 40; scene.cycles.use_denoising = True
    scene.render.resolution_x, scene.render.resolution_y = 960, 540
    scene.view_settings.view_transform = "AgX"
    world = bpy.data.worlds.new("w"); scene.world = world; world.use_nodes = True
    world.node_tree.nodes["Background"].inputs[0].default_value = (0.7, 0.8, 0.95, 1); world.node_tree.nodes["Background"].inputs[1].default_value = 0.3
    for i, (x, z) in enumerate([(-0.4, -1.7), (0.6, 1.0)]):
        ld = bpy.data.lights.new("troffer_light_%d" % i, "AREA"); ld.size = 0.6; ld.size_y = 1.2; ld.shape = "RECTANGLE"; ld.energy = 120
        lo = bpy.data.objects.new("troffer_light_%d" % i, ld); bpy.context.collection.objects.link(lo); lo.location = G(x, H - 0.05, z)
    sun = bpy.data.lights.new("sun", "SUN"); sun.energy = 3.0
    so = bpy.data.objects.new("sun", sun); bpy.context.collection.objects.link(so); so.rotation_euler = (math.radians(60), 0, math.radians(-100))
    lw = bpy.data.lights.new("window_fill", "AREA"); lw.size = 2.2; lw.size_y = 1.4; lw.shape = "RECTANGLE"; lw.energy = 70
    lwo = bpy.data.objects.new("window_fill", lw); bpy.context.collection.objects.link(lwo); lwo.location = G(X1 - 0.05, 1.6, -1.5)
    lwo.rotation_euler = (0, math.radians(-90), 0)
    cam = bpy.data.cameras.new("cam"); co = bpy.data.objects.new("cam", cam); bpy.context.collection.objects.link(co); scene.camera = co
    for name, pos, tgt, lens in [("room", (X0 + 0.4, 1.7, Z1 - 0.4), (BX + 0.2, 0.8, BZ), 16),
                                 ("bed", (BX, 1.3, BZ - 0.45), (BX + 1.15, 1.45, BZ + 0.6), 18),
                                 ]:
        cam.lens = lens
        co.location = G(*pos)
        d = (G(*tgt) - G(*pos)).normalized(); co.rotation_mode = "QUATERNION"; co.rotation_quaternion = d.to_track_quat("-Z", "Y")
        scene.render.filepath = os.path.join(PREVIEW, "hospital_%s.png" % name)
        bpy.ops.render.render(write_still=True)
        print("rendered", name)

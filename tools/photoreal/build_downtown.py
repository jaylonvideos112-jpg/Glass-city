"""Photoreal Blender build of downtown Toledo (owner, 2026-11-28: "Let's get the whole downtown done in the photo
realism style"; the photoreal, dirty look is the game's art direction).

What goes in, all at true position and height (plan metres, z = game y = metres above the 176 m datum):
  * terrain from the 4 m LiDAR DEM (downtown climbs from the Maumee), every ground surface draped on it
  * the 97 hand-made landmark replicas (assets/models/bld_*.glb, placed from data/replicas.json), with each named
    material swapped for a photo-scanned one (same name->texture table as scripts/replicas.gd)
  * every other building from the exact downtown LiDAR massing (lidar/downtown_exact.pkl: tiers / setbacks), or the
    OSM footprint + LiDAR height outside it; facades get a window/storefront grid in the shader (UV = metres along
    the wall, height), so thousands of windows cost nothing; flat roofs with parapets and rooftop units
  * streets (wider downtown), sidewalks, crosswalks, parking lots, plazas, parks, the river (water), street trees
    from LiDAR, lamps; the dirt pass (grime, stains, oil, worn grass)

usage: bpyenv/bin/python tools/photoreal/build_downtown.py -- AREA.json WORK OUT.blend
           [render=PNG cam=x,y,z:tx,ty,tz] [samples=64] [lens=28] [res=1280x720] [sun_az=150] [sun_el=40]
   AREA.json from tools/photoreal/extract_area.py; WORK = folder with lidar/ and the repo as proj/."""
import sys, os, re, json, math, random, pickle
import bpy, bmesh
import numpy as np
from mathutils import Vector
import shapely
import shapely.affinity
import shapely.errors
from shapely.geometry.base import BaseGeometry as _BG


def _robust(name):
    """overlay ops that survive GEOS 'unable to determine result dimension' on messy OSM geometry: retry snapped"""
    orig = getattr(_BG, name)

    def f(self, other, grid_size=None):
        try:
            return orig(self, other, grid_size=grid_size)
        except shapely.errors.GEOSException:
            a = shapely.make_valid(self); b = shapely.make_valid(other) if isinstance(other, _BG) else other
            try:
                return orig(a, b, grid_size=0.01)
            except shapely.errors.GEOSException:
                return orig(a.buffer(0), b.buffer(0) if isinstance(b, _BG) else b, grid_size=0.05)
    setattr(_BG, name, f)


for _n in ("difference", "intersection", "union"): _robust(_n)
from shapely import wkt
from shapely.geometry import Polygon, MultiPolygon, LineString, Point, box as sbox
from shapely.ops import unary_union as _uu0


def unary_union(gs):
    """unary_union that cleans its inputs and retries on a GEOS topology error (clipped OSM shapes can come out
    slightly invalid, e.g. r07_c+04 on 2026-12-04)"""
    gs = list(gs)
    try: return _uu0(gs)
    except Exception: return _uu0([g.buffer(0) for g in gs if g is not None])


argv = sys.argv[sys.argv.index("--") + 1:]
AREA, WORK, OUT = (os.path.abspath(a) for a in argv[:3])
OPT = dict(a.split("=", 1) for a in argv[3:] if "=" in a)
REPO = os.path.join(WORK, "proj")
D = json.load(open(AREA))
X0, Y0, X1, Y1 = D["bbox"]
# condensed map (source_data/map_layout.json, 2026-12-04): keep only the part of this cell that is in the map. piece=NAME
# picks the main map or a moved town core; the cell is built in real coordinates and PIECE_OFF is applied at assembly.
exec(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "layout.py")).read())
_pcs = [p_ for p_ in piece_for((X0, Y0, X1, Y1)) if p_[0] == OPT.get("piece", p_[0])]
RSHIFT = 100000.0
if OPT.get("layout") == "off":          # the old full island, uncut (previews of cut areas)
    PIECE, CLIP, PIECE_OFF = "full", sbox(X0, Y0, X1, Y1), (0.0, 0.0)
elif OPT.get("piece") == "ring":        # a cell of the empty countryside ring, built 100 km east of its place (ring_plan.py)
    from shapely.affinity import translate as _rtr
    PIECE, PIECE_OFF = "ring", (-RSHIFT, 0.0)
    CLIP = sbox(X0, Y0, X1, Y1).intersection(_rtr(LAND.difference(CORE), RSHIFT, 0))
    from shapely.prepared import prep as _cprep
    _CP = _cprep(CLIP)
elif not _pcs:
    print("cell is outside the condensed map: nothing to build"); sys.exit(3)
else:
    PIECE, CLIP, PIECE_OFF = _pcs[0]
    from shapely.prepared import prep as _cprep
    _CP = _cprep(CLIP)
    def _clip_lines(lst):
        out = []
        for r_ in lst:
            g_ = LineString(r_["pts"]).intersection(CLIP) if len(r_["pts"]) > 1 else None
            for q_ in ([] if g_ is None or g_.is_empty else getattr(g_, "geoms", [g_])):
                if q_.geom_type == "LineString" and len(q_.coords) > 1: out.append(dict(r_, pts=[list(c) for c in q_.coords]))
        return out
    def _clip_areas(lst):
        out = []
        for a_ in lst:
            g_ = Polygon(a_["ring"]).buffer(0).intersection(CLIP)
            for q_ in ([] if g_.is_empty else getattr(g_, "geoms", [g_])):
                if q_.geom_type == "Polygon" and q_.area > 1: out.append(dict(a_, ring=[list(c) for c in q_.exterior.coords]))
        return out
    D["buildings"] = [b_ for b_ in D["buildings"] if _CP.contains(Polygon(b_["ring"]).buffer(0).representative_point())]
    D["roads"] = _clip_lines(D["roads"]); D["lines"] = _clip_lines(D.get("lines", []))
    D["areas"] = _clip_areas(D["areas"]); D["points"] = [q_ for q_ in D.get("points", []) if _CP.contains(Point(q_.get("p", (X0 - 1, Y0 - 1))))]
print("piece", PIECE, "offset", PIECE_OFF, "kept %.0f%% of the cell" % (100 * CLIP.area / max(1.0, (X1 - X0) * (Y1 - Y0))))
DATUM = 176.0
WATER_Z = -1.6
rng = random.Random(11)
CAMS0 = [tuple(map(float, c.split(":")[0].split(",")[:2])) for c in OPT.get("cam", "").split(";") if c]


def clear_of_cams(x, y, r):
    """keep the render cameras out of parked cars and poles"""
    return all((x - cx) ** 2 + (y - cy) ** 2 > r * r for cx, cy in CAMS0)

import zlib


def shash(v):
    """stable hash (Python's hash() of strings changes every run, which reshuffled facades and shelters)"""
    return zlib.crc32(repr(v).encode())


# ------------------------------------------------------------------ terrain (same DEM and maths as build_city.TZ)
_dem = {}


def _tile(cx, cy):
    if (cx, cy) not in _dem:
        f = os.path.join(WORK, "lidar", "dem", "%d_%d.npz" % (cx, cy))
        _dem[(cx, cy)] = np.load(f)["h"].astype(np.float32) / 100.0 + 150.0 - DATUM if os.path.exists(f) else None
    return _dem[(cx, cy)]


_RG = np.load(OPT["ground"]) if OPT.get("ground") else None     # ring cells: the blended ring ground (assemble.py)


def TZ(x, y):
    if _RG is not None:
        gx = (x - RSHIFT - float(_RG["x0"])) / float(_RG["step"]); gy = (y - float(_RG["y0"])) / float(_RG["step"])
        Z = _RG["z"]; i0 = min(max(int(math.floor(gx)), 0), Z.shape[1] - 2); j0 = min(max(int(math.floor(gy)), 0), Z.shape[0] - 2)
        fx = min(max(gx - i0, 0.0), 1.0); fy = min(max(gy - j0, 0.0), 1.0)
        return float(Z[j0, i0] * (1 - fx) * (1 - fy) + Z[j0, i0 + 1] * fx * (1 - fy) + Z[j0 + 1, i0] * (1 - fx) * fy + Z[j0 + 1, i0 + 1] * fx * fy)
    gx = x / 4.0 - 0.5; gy = y / 4.0 - 0.5
    i0 = math.floor(gx); j0 = math.floor(gy); fx = gx - i0; fy = gy - j0
    v = 0.0
    for di, dj, w in ((0, 0, (1 - fx) * (1 - fy)), (1, 0, fx * (1 - fy)), (0, 1, (1 - fx) * fy), (1, 1, fx * fy)):
        ci, cj = i0 + di, j0 + dj
        t = _tile(ci // 125, cj // 125)
        v += w * (float(t[124 - cj % 125, ci % 125]) if t is not None else 0.0)
    return v


# ------------------------------------------------------------------ scene + materials
bpy.ops.wm.read_factory_settings(use_empty=True)
SC = bpy.context.scene
COLS = {}


def coll(n):
    if n not in COLS:
        c = bpy.data.collections.new(n); SC.collection.children.link(c); COLS[n] = c
    return COLS[n]


def img(p, nc=False):
    im = bpy.data.images.load(p, check_existing=True)
    if nc: im.colorspace_settings.name = "Non-Color"
    return im


PBR = os.path.join(REPO, "textures", "pbr")
PH = os.path.join(WORK, "photoreal", "assets", "tex")
os.makedirs(os.path.join(WORK, "photoreal", "assets", "field_numbers"), exist_ok=True)   # sign / number images (fresh work folder)


def tex_files(name):
    """diffuse / normal / roughness for a texture set: textures/pbr/<name>_diff.jpg or photoreal assets/<name>/"""
    out = {}
    for k, alts in (("diff", ("_diff.jpg", "_diff.png")), ("nor", ("_nor.jpg", "_nor_gl.jpg", "_nor.png")), ("rough", ("_rough.jpg", "_rough.png"))):
        for a in alts:
            if os.path.exists(os.path.join(PBR, name + a)): out[k] = os.path.join(PBR, name + a); break
        if k not in out and os.path.exists(os.path.join(PH, name, k + ".jpg")): out[k] = os.path.join(PH, name, k + ".jpg")
    return out


def surface(nt, tex, tint, size, rough, metal, uv=False, bump=0.8):
    """builds the textured base of a material into node tree nt; returns (colour socket, roughness socket, normal)"""
    N, Lk = nt.nodes, nt.links
    files = tex_files(tex) if tex else {}
    if uv:
        src = N.new("ShaderNodeUVMap").outputs["UV"]
    else:
        src = N.new("ShaderNodeTexCoord").outputs["Object"]
    mp = N.new("ShaderNodeMapping"); mp.inputs["Scale"].default_value = (1 / size,) * 3; Lk.new(src, mp.inputs["Vector"])
    col = rs = nrm = None
    if "diff" in files:
        t = N.new("ShaderNodeTexImage"); t.image = img(files["diff"])
        if not uv: t.projection = "BOX"; t.projection_blend = 0.25
        Lk.new(mp.outputs["Vector"], t.inputs["Vector"])
        m = N.new("ShaderNodeMix"); m.data_type = "RGBA"; m.blend_type = "MULTIPLY"; m.inputs["Factor"].default_value = 1
        Lk.new(t.outputs["Color"], m.inputs["A"]); m.inputs["B"].default_value = (*tint, 1); col = m.outputs["Result"]
    if "rough" in files:
        t = N.new("ShaderNodeTexImage"); t.image = img(files["rough"], True)
        if not uv: t.projection = "BOX"; t.projection_blend = 0.25
        Lk.new(mp.outputs["Vector"], t.inputs["Vector"]); rs = t.outputs["Color"]
    if "nor" in files:
        t = N.new("ShaderNodeTexImage"); t.image = img(files["nor"], True)
        if not uv: t.projection = "BOX"; t.projection_blend = 0.25
        Lk.new(mp.outputs["Vector"], t.inputs["Vector"])
        nm = N.new("ShaderNodeNormalMap"); nm.inputs["Strength"].default_value = bump
        Lk.new(t.outputs["Color"], nm.inputs["Color"]); nrm = nm.outputs["Normal"]
    if col is None:
        rgb = N.new("ShaderNodeRGB"); rgb.outputs[0].default_value = (*tint, 1); col = rgb.outputs[0]
    if rs is None:
        v = N.new("ShaderNodeValue"); v.outputs[0].default_value = rough; rs = v.outputs[0]
    return col, rs, nrm


def plain_mat(name, tex, tint, rough, metal, size, bump=0.8, attr=None, attr_type="GEOMETRY"):
    m = bpy.data.materials.new(name); m.use_nodes = True
    b = m.node_tree.nodes["Principled BSDF"]
    col, rs, nrm = surface(m.node_tree, tex, tint, size, rough, metal, bump=bump)
    if attr:
        an = m.node_tree.nodes.new("ShaderNodeAttribute"); an.attribute_name = attr; an.attribute_type = attr_type
        am = m.node_tree.nodes.new("ShaderNodeMix"); am.data_type = "RGBA"; am.blend_type = "MULTIPLY"; am.inputs["Factor"].default_value = 1
        m.node_tree.links.new(col, am.inputs["A"]); m.node_tree.links.new(an.outputs["Color"], am.inputs["B"]); col = am.outputs["Result"]
    m.node_tree.links.new(col, b.inputs["Base Color"]); m.node_tree.links.new(rs, b.inputs["Roughness"])
    if nrm: m.node_tree.links.new(nrm, b.inputs["Normal"])
    b.inputs["Metallic"].default_value = metal
    return m


def patchy(m, dark=(0.55, 0.62, 0.42), dry=(1.25, 1.12, 0.72), big=0.07, small=0.45):
    """street-level realism (owner, 2026-12-05): real lawns and dirt are never one colour. Multiplies the base colour by
    two noise layers: big patches (~1/big m) between a darker, greener tone and a dry, yellowed one, and small clumps."""
    nt = m.node_tree; N, Lk = nt.nodes, nt.links; b = N["Principled BSDF"]
    src = b.inputs["Base Color"].links[0].from_socket if b.inputs["Base Color"].links else None
    if src is None: return m
    tc = N.new("ShaderNodeTexCoord")
    n1 = N.new("ShaderNodeTexNoise"); n1.inputs["Scale"].default_value = big; n1.inputs["Detail"].default_value = 3; n1.inputs["Roughness"].default_value = 0.6
    n2 = N.new("ShaderNodeTexNoise"); n2.inputs["Scale"].default_value = small; n2.inputs["Detail"].default_value = 5
    Lk.new(tc.outputs["Object"], n1.inputs["Vector"]); Lk.new(tc.outputs["Object"], n2.inputs["Vector"])
    ramp = N.new("ShaderNodeValToRGB"); ramp.color_ramp.elements[0].position = 0.32; ramp.color_ramp.elements[1].position = 0.68
    ramp.color_ramp.elements[0].color = (*dark, 1); ramp.color_ramp.elements[1].color = (*dry, 1)
    mid = ramp.color_ramp.elements.new(0.5); mid.color = (1, 1, 1, 1)
    Lk.new(n1.outputs["Fac"], ramp.inputs["Fac"])
    m1 = N.new("ShaderNodeMix"); m1.data_type = "RGBA"; m1.blend_type = "MULTIPLY"; m1.inputs["Factor"].default_value = 1
    Lk.new(src, m1.inputs["A"]); Lk.new(ramp.outputs["Color"], m1.inputs["B"])
    cl = N.new("ShaderNodeMapRange"); cl.inputs["To Min"].default_value = 0.8; cl.inputs["To Max"].default_value = 1.15; Lk.new(n2.outputs["Fac"], cl.inputs["Value"])
    m2 = N.new("ShaderNodeMix"); m2.data_type = "RGBA"; m2.blend_type = "MULTIPLY"; m2.inputs["Factor"].default_value = 1
    Lk.new(m1.outputs["Result"], m2.inputs["A"]); Lk.new(cl.outputs["Result"], m2.inputs["B"])
    Lk.new(m2.outputs["Result"], b.inputs["Base Color"])
    return m


def glass(name, rgb=(0.05, 0.07, 0.08), rough=0.04):
    m = bpy.data.materials.new(name); m.use_nodes = True
    b = m.node_tree.nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value = (*rgb, 1); b.inputs["Roughness"].default_value = rough
    b.inputs["Metallic"].default_value = 0.0
    if "Specular IOR Level" in b.inputs: b.inputs["Specular IOR Level"].default_value = 1.0
    b.inputs["Coat Weight"].default_value = 0.6; b.inputs["Coat Roughness"].default_value = 0.02
    return m


# the replica material names -> [texture, tint, roughness, metallic, metres per repeat], read from the game itself
REP = {}
src = open(os.path.join(REPO, "scripts", "replicas.gd")).read()
for m in re.finditer(r'"(\w+)": \["([\w]*)", Color\(([\d., ]+)\), ([\d.]+), ([\d.]+), ([\d.]+)\]', src):
    nm, tx, c, r, mt, sz = m.groups()
    c = [min(1.0, float(q)) * (float(q) if float(q) > 1 else 1.0) ** 0.0 for q in c.split(",")]
    REP[nm] = (tx, tuple(min(1.6, float(q)) for q in m.group(3).split(",")), float(r), float(mt), float(sz))
M = {}


def mat(name):
    """photoreal material for a replica material name (cached)"""
    if name in M: return M[name]
    if name.startswith("glass"):
        tint = {"glass_curtain": (0.06, 0.09, 0.1), "glass_teal": (0.04, 0.12, 0.12), "glass_dark": (0.02, 0.025, 0.03),
                "glass_shop": (0.04, 0.045, 0.05)}.get(name, (0.05, 0.06, 0.07))
        M[name] = glass(name, tint)
    else:
        tx, tint, r, mt, sz = REP.get(name, ("", (0.6, 0.6, 0.6), 0.8, 0.0, 1.0))
        tint = tuple(min(1.0, q) for q in tint)
        M[name] = plain_mat(name, tx, tint, r, mt, sz)
    return M[name]


# ------------------------------------------------------------------ facade shader for generic buildings
def facade_mat(name, wall_tex, tint, size, bay, floor, gf, curtain=False, cornice=None, shop=True, win_u=(0.22, 0.78),
               win_v=(0.22, 0.8), lap=0.0, attr=None):
    """walls with a window grid driven by UV (u = metres along the wall, v = metres above the building's base):
    punched windows (deep frame shadow, varied blinds / lights per window) above a storefront ground floor;
    curtain=True: glass bands with spandrels instead of punched windows"""
    m = bpy.data.materials.new(name); m.use_nodes = True
    nt = m.node_tree; N, Lk = nt.nodes, nt.links
    b = N["Principled BSDF"]
    col, rs, nrm = surface(nt, wall_tex, tint, size, 0.85, 0.0)
    if attr:                     # per-face paint colour from the mesh (shared material, each house its own colour)
        an = N.new("ShaderNodeAttribute"); an.attribute_name = attr
        am = N.new("ShaderNodeMix"); am.data_type = "RGBA"; am.blend_type = "MULTIPLY"; am.inputs["Factor"].default_value = 1
        Lk.new(col, am.inputs["A"]); Lk.new(an.outputs["Color"], am.inputs["B"]); col = am.outputs["Result"]
    uv = N.new("ShaderNodeUVMap"); sep = N.new("ShaderNodeSeparateXYZ"); Lk.new(uv.outputs["UV"], sep.inputs[0])
    U, V = sep.outputs["X"], sep.outputs["Y"]

    def math_(op, a, bb=None, clamp=False):
        n = N.new("ShaderNodeMath"); n.operation = op; n.use_clamp = clamp
        for i, s in enumerate((a, bb)):
            if s is None: continue
            if isinstance(s, (int, float)): n.inputs[i].default_value = s
            else: Lk.new(s, n.inputs[i])
        return n.outputs[0]

    def band(x, lo, hi, soft=0.01):          # 1 inside [lo, hi] of a 0..1 value
        a = math_("SUBTRACT", x, lo); a = math_("DIVIDE", a, soft); a = math_("MINIMUM", math_("MAXIMUM", a, 0.0), 1.0)
        c = math_("SUBTRACT", hi, x); c = math_("DIVIDE", c, soft); c = math_("MINIMUM", math_("MAXIMUM", c, 0.0), 1.0)
        return math_("MULTIPLY", a, c)
    vu = math_("DIVIDE", U, bay); fu = math_("FRACT", vu); iu = math_("FLOOR", vu)
    vv = math_("DIVIDE", math_("SUBTRACT", V, gf), floor); fv = math_("FRACT", vv); iv = math_("FLOOR", vv)
    above = math_("GREATER_THAN", V, gf)
    if curtain:
        win = math_("MULTIPLY", band(fv, 0.0, 0.72, 0.004), band(fu, 0.02, 0.98, 0.004))
    else:
        win = math_("MULTIPLY", band(fu, *win_u), band(fv, *win_v))
    win = math_("MULTIPLY", win, above)
    # storefront: tall glass between thin mullions, a sign band above
    sf = math_("MULTIPLY", band(math_("FRACT", math_("DIVIDE", U, 3.1)), 0.04, 0.96, 0.004), band(math_("DIVIDE", V, gf), 0.08, 0.72, 0.004))
    sf = math_("MULTIPLY", sf, math_("LESS_THAN", V, gf))
    if not shop: sf = math_("MULTIPLY", sf, 0.0)
    glassm = math_("MAXIMUM", win, sf)
    frame = math_("SUBTRACT", math_("MULTIPLY", band(fu, win_u[0] - 0.04, win_u[1] + 0.04), band(fv, win_v[0] - 0.04, win_v[1] + 0.04)), win, True) if not curtain else math_("MULTIPLY", 0.0, 0.0)
    frame = math_("MULTIPLY", frame, above)
    # per-window variety: blinds part-down, curtains, a few lit rooms
    cell = N.new("ShaderNodeCombineXYZ"); Lk.new(iu, cell.inputs[0]); Lk.new(iv, cell.inputs[1]); cell.inputs[2].default_value = shash(name) % 97
    wn = N.new("ShaderNodeTexWhiteNoise"); wn.noise_dimensions = "3D"; Lk.new(cell.outputs[0], wn.inputs["Vector"])
    ramp = N.new("ShaderNodeValToRGB"); E = ramp.color_ramp.elements
    E[0].position = 0.0; E[0].color = (0.012, 0.014, 0.018, 1)
    e = E.new(0.55); e.color = (0.03, 0.035, 0.04, 1)
    e = E.new(0.75); e.color = (0.22, 0.2, 0.16, 1)        # blinds
    E[-1].position = 0.97; E[-1].color = (0.5, 0.42, 0.28, 1)   # lit / bright curtain
    Lk.new(wn.outputs["Value"], ramp.inputs["Fac"])
    blinds_dn = math_("GREATER_THAN", fv, math_("MULTIPLY", wn.outputs["Value"], 0.8))
    gcol = N.new("ShaderNodeMix"); gcol.data_type = "RGBA"; Lk.new(blinds_dn, gcol.inputs["Factor"])
    gcol.inputs["A"].default_value = (0.02, 0.025, 0.03, 1); Lk.new(ramp.outputs["Color"], gcol.inputs["B"])
    sfc = N.new("ShaderNodeMix"); sfc.data_type = "RGBA"; Lk.new(sf, sfc.inputs["Factor"])
    Lk.new(gcol.outputs["Result"], sfc.inputs["A"]); sfc.inputs["B"].default_value = (0.05, 0.05, 0.05, 1)
    fr = N.new("ShaderNodeMix"); fr.data_type = "RGBA"; Lk.new(frame, fr.inputs["Factor"])
    Lk.new(col, fr.inputs["A"]); fr.inputs["B"].default_value = (0.7, 0.7, 0.68, 1) if lap else (0.03, 0.028, 0.026, 1)    # white trim on houses, deep reveal elsewhere
    if cornice is not None:      # a darker stone cornice / parapet cap band at the top (v near the wall height)
        pass
    out = N.new("ShaderNodeMix"); out.data_type = "RGBA"; Lk.new(glassm, out.inputs["Factor"])
    Lk.new(fr.outputs["Result"], out.inputs["A"]); Lk.new(sfc.outputs["Result"], out.inputs["B"])
    Lk.new(out.outputs["Result"], b.inputs["Base Color"])
    rr = N.new("ShaderNodeMix"); rr.data_type = "FLOAT"; Lk.new(glassm, rr.inputs["Factor"]); Lk.new(rs, rr.inputs["A"]); rr.inputs["B"].default_value = 0.03
    Lk.new(rr.outputs["Result"], b.inputs["Roughness"])
    if "Specular IOR Level" in b.inputs:
        sp = N.new("ShaderNodeMix"); sp.data_type = "FLOAT"; Lk.new(glassm, sp.inputs["Factor"]); sp.inputs["A"].default_value = 0.4; sp.inputs["B"].default_value = 1.0
        Lk.new(sp.outputs["Result"], b.inputs["Specular IOR Level"])
    # relief: windows and storefronts read as set into the wall (bump from the window masks, ~10 cm deep)
    hgt = math_("SUBTRACT", 1.0, math_("MINIMUM", math_("ADD", glassm, math_("MULTIPLY", frame, 0.5)), 1.0))
    if lap:      # lap siding: a 3 cm step every board
        hgt = math_("ADD", hgt, math_("MULTIPLY", math_("FRACT", math_("DIVIDE", V, lap)), 0.3))
    bp = N.new("ShaderNodeBump"); bp.inputs["Distance"].default_value = 0.1; bp.inputs["Strength"].default_value = 1.0
    Lk.new(hgt, bp.inputs["Height"])
    if nrm:
        nm2 = N.new("ShaderNodeMix"); nm2.data_type = "VECTOR"; Lk.new(glassm, nm2.inputs["Factor"])
        geo = N.new("ShaderNodeNewGeometry"); Lk.new(nrm, nm2.inputs["A"]); Lk.new(geo.outputs["Normal"], nm2.inputs["B"])
        Lk.new(nm2.outputs["Result"], bp.inputs["Normal"])
    Lk.new(bp.outputs["Normal"], b.inputs["Normal"])
    # splash-back grime: the bottom metre of every wall is darker and dirtier (rain splash, street dirt, dogs)
    gb = math_("MULTIPLY", math_("MAXIMUM", math_("SUBTRACT", 1.0, math_("DIVIDE", V, 1.1)), 0.0), 0.6)
    gnz = N.new("ShaderNodeTexNoise"); gnz.inputs["Scale"].default_value = 3.0; Lk.new(uv.outputs["UV"], gnz.inputs["Vector"])
    gb = math_("MULTIPLY", gb, math_("ADD", gnz.outputs["Fac"], 0.4))
    gm_ = N.new("ShaderNodeMix"); gm_.data_type = "RGBA"; Lk.new(gb, gm_.inputs["Factor"])
    Lk.new(out.outputs["Result"], gm_.inputs["A"]); gm_.inputs["B"].default_value = (0.06, 0.055, 0.045, 1)
    Lk.new(gm_.outputs["Result"], b.inputs["Base Color"])
    return m


FAC = {}
WALLS = [("brick_red", "red_brick_03", (1, 1, 1), 2.0), ("brick_brown", "brick_wall_001", (0.8, 0.7, 0.6), 2.0),
         ("brick_buff", "brick_wall_003", (1.0, 0.98, 0.9), 1.4), ("brick_tan", "brick_wall_003", (1.0, 0.9, 0.78), 1.4),
         ("limestone", "large_sandstone_blocks", (1.0, 0.97, 0.9), 3.0), ("precast", "concrete_wall_008", (1.0, 1.0, 0.97), 3.0)]


BLOOK = {}       # building key -> photo wall class / colour (bld_looks_keys.json), filled by the building loop


def facade_for(key, h, area, shop=True):
    r = random.Random(shash(key) & 0xffffffff)
    bl = BLOOK.get(key)
    if bl and h <= 45 and (bl.get("cls") or bl.get("wall")):   # the wall seen in the county photo (a roof-only look from
        # the aerial, as row_cell.py writes, must not turn every wall into flat grey paint with no windows): brick / buff brick / light or grey (precast, block) / painted
        wc = bl.get("cls"); hexs = bl.get("wall", "#888888").lstrip("#")
        hexs = "".join("%02x" % min(255, int(int(hexs[i:i + 2], 16) / 40 + 0.5) * 40) for i in (0, 2, 4))   # few materials: colour buckets
        rgb = tuple((int(hexs[i:i + 2], 16) / 255) ** 2.2 for i in (0, 2, 4))
        if wc == "brick": kind = WALLS[r.choice([0, 1])]
        elif wc == "buff": kind = WALLS[r.choice([2, 3])]
        elif wc in ("light", "grey"): kind = ("photo_%s" % hexs, "concrete_wall_008", tuple(min(1, v * 1.5) for v in rgb), 3.0)
        else: kind = ("paint_%s" % hexs, "", rgb, 1.0)
        bay = r.choice([2.2, 2.6, 3.0]); fl = 3.7; gf = 4.6 if area > 120 else 3.6
        k = (kind[0], bay, fl, gf, False, shop)
        if k not in FAC:
            FAC[k] = facade_mat("fac_%s_%d" % (kind[0][:12], len(FAC)), kind[1], tuple(min(1, q) for q in kind[2]), kind[3], bay, fl, gf, shop=shop)
        return FAC[k]
    if h > 45 and r.random() < 0.6:
        kind = ("curtain", "concrete_wall_008", (0.75, 0.78, 0.8), 3.0)
        cur = True
    else:
        if h <= 16: kind = WALLS[r.choice([0, 0, 1, 1, 2, 3])]
        elif h <= 45: kind = WALLS[r.choice([0, 1, 2, 4, 4, 5])]
        else: kind = WALLS[r.choice([4, 5, 5])]
        cur = False
    bay = r.choice([2.2, 2.6, 3.0]) if not cur else r.choice([1.5, 3.0])
    fl = 3.7 if h < 40 else 3.6
    gf = 4.6 if area > 120 else 3.6
    k = (kind[0], bay, fl, gf, cur, shop)
    if k not in FAC:
        FAC[k] = facade_mat("fac_%s_%d" % (kind[0], len(FAC)), kind[1], tuple(min(1, q) for q in kind[2]), kind[3], bay, fl, gf, curtain=cur, shop=shop)
    return FAC[k]


ROOF = plain_mat("roof_membrane", "", (0.24, 0.24, 0.25), 0.95, 0.0, 1.0)
ROOF_GRAVEL = plain_mat("roof_gravel", "brushed_concrete", (0.45, 0.44, 0.42), 0.95, 0.0, 2.5)
HVAC = plain_mat("hvac", "", (0.55, 0.56, 0.55), 0.45, 0.6, 1.0)
CAP = plain_mat("parapet_cap", "concrete_wall_008", (0.62, 0.6, 0.57), 0.8, 0.0, 3.0)


# ------------------------------------------------------------------ geometry helpers
def polys(g):
    out = []
    for q in getattr(g, "geoms", [g]):
        if q.geom_type == "Polygon" and not q.is_empty and q.area > 0.05: out.append(q)
        elif hasattr(q, "geoms"): out.extend(polys(q))
    return out


def tris(g):
    t = shapely.constrained_delaunay_triangles(g)
    return [list(q.exterior.coords)[:3] for q in getattr(t, "geoms", [t]) if not q.is_empty]


class MB:
    """one mesh per material; vertices + faces + optional per-loop UVs + optional per-face colour ("fcol", read by
    shared materials: thousands of houses in their own paint cost one material, not one each)"""
    def __init__(self): self.d = {}; self.cur = {}

    def add(self, m, V, F, UV=None):
        v, f, uv, cl = self.d.setdefault(m, ([], [], [], []))
        o = len(v); v.extend(V); f.extend([[i + o for i in q] for q in F])
        uv.extend(UV if UV is not None else [None] * len(F))
        cl.extend([self.cur.get(m)] * len(F))

    def done(self, name, col):
        for m, (V, F, UVs, CL) in self.d.items():
            me = bpy.data.meshes.new(name); me.from_pydata(V, [], F); me.update()
            if any(u is not None for u in UVs):
                lay = me.uv_layers.new(name="UVMap")
                for p, u in zip(me.polygons, UVs):
                    for k, li in enumerate(p.loop_indices):
                        lay.data[li].uv = u[k] if u is not None else (0, 0)
            if any(c is not None for c in CL):
                at = me.attributes.new("fcol", "FLOAT_COLOR", "FACE")
                flat_ = []
                for c in CL: flat_.extend(c if c is not None else (1.0, 1.0, 1.0, 1.0))
                at.data.foreach_set("color", flat_)
            o = bpy.data.objects.new(name, me); coll(col).objects.link(o); o.data.materials.append(m)
        self.d = {}


def drape(name, geom, mtl, col, dz=0.0, flat=None, cell=16.0):
    """ground polygons cut on a grid so the surface follows the terrain; flat=z keeps it level (water); flat=f(x, y) gives each vertex its own height (river reaches)"""
    B = MB()
    for p in polys(geom):
        minx, miny, maxx, maxy = p.bounds
        pieces = []
        for gx in np.arange(math.floor(minx / cell) * cell, maxx, cell):
            for gy in np.arange(math.floor(miny / cell) * cell, maxy, cell):
                q = p.intersection(sbox(gx, gy, gx + cell, gy + cell))
                pieces.extend(polys(q))
        for q in pieces:
            for t in tris(q):
                (ax, ay), (bx, by), (cx_, cy_) = t
                if (bx - ax) * (cy_ - ay) - (by - ay) * (cx_ - ax) < 0: t = [t[0], t[2], t[1]]
                V = [(x, y, (flat(x, y) if callable(flat) else flat if flat is not None else TZ(x, y)) + dz) for x, y in t]
                B.add(mtl, V, [[0, 1, 2]])
    B.done(name, col)


# ------------------------------------------------------------------ ground: roads, sidewalks, parking, parks, water
area = sbox(X0, Y0, X1, Y1).intersection(CLIP)     # only the part of the cell that is in the condensed map
W_ = {"motorway": 22, "trunk": 18, "primary": 16, "secondary": 14, "tertiary": 12, "residential": 10, "unclassified": 10,
      "service": 6, "motorway_link": 8, "trunk_link": 8, "primary_link": 8, "secondary_link": 8, "living_street": 7}
road_g, side_g, bridges = [], [], []
CORE_T = sbox(-150, -520, 520, 470)     # downtown business core (wide walks to the curb, meters, lanterns)
# commercial strips (East Toledo's Main St, Starr, ...): shops built up to the sidewalk -> walk runs to the curb, no tree lawn
from shapely.strtree import STRtree as _STR0
_BP = [Polygon(b_["ring"]).buffer(0) for b_ in D["buildings"]]
_BT = _STR0(_BP)


def shopfront_street(ls, w):
    near = [_BP[int(k)] for k in _BT.query(ls.buffer(w / 2 + 7))]
    if not near: return False
    band = ls.buffer(w / 2 + 7, cap_style="flat").difference(ls.buffer(w / 2 + 1.5, cap_style="flat"))
    return unary_union([q.intersection(band) for q in near]).area / max(ls.length, 1) > 2.2
def street_walks(ls, w, t):
    """walks as measured in the aerial (walks.py: gc_walk_l / _r = curb to walk centre, 0 = none) or as tagged in OSM
    (sidewalk=no / left / right / both / separate); False = no information, use the default layout"""
    if "gc_walk_l" in t:
        sides = {"l": (t["gc_walk_l"], t.get("gc_walk_lw", 1.4)), "r": (t["gc_walk_r"], t.get("gc_walk_rw", 1.4))}
    elif t.get("sidewalk") in ("no", "none", "separate", "left", "right", "both"):
        sw = t["sidewalk"]
        sides = {k: ((3.3, 1.4) if sw in ("both", {"l": "left", "r": "right"}[k]) else (0, 0)) for k in ("l", "r")}
    else:
        return False
    for k, (o, bw) in sides.items():
        if o <= 0: continue
        bw = max(1.2, min(2.2, bw)); o = max(o, bw / 2)
        sg = 1 if k == "l" else -1
        a_, b_ = w / 2 + o - bw / 2, w / 2 + o + bw / 2
        band = ls.buffer(sg * b_, single_sided=True, cap_style="flat").difference(ls.buffer(sg * a_, single_sided=True, cap_style="flat"))
        side_g.append(band.buffer(0))
    return True


for r in D["roads"]:
    hw = r["tags"].get("highway")
    if hw not in W_: continue
    ls = LineString(r["pts"])
    if not ls.intersects(area.buffer(30)): continue
    w = W_[hw]
    g = ls.buffer(w / 2, cap_style="flat")
    if r["tags"].get("tunnel") in ("yes", "building_passage"): continue
    _lay = r["tags"].get("layer", "0")
    if r["tags"].get("bridge") or (_lay not in ("0", "") and not _lay.startswith("-")):
        bridges.append((ls, w, r["tags"])); continue
    road_g.append(g)
    if hw not in ("service", "motorway", "motorway_link", "trunk_link") and street_walks(ls, w, r["tags"]):
        pass
    elif hw not in ("service", "motorway", "motorway_link", "trunk_link") and PIECE != "ring":   # country roads: no walks
        if (hw in ("residential", "unclassified", "living_street", "tertiary", "secondary") and not CORE_T.contains(ls.centroid)
                and not shopfront_street(ls, w)):
            side_g.append(ls.buffer(w / 2 + 4.0, cap_style="flat").difference(ls.buffer(w / 2 + 2.6, cap_style="flat")))   # tree lawn, then a 1.4 m walk
        else:
            side_g.append(ls.buffer(w / 2 + 4.5, cap_style="flat").difference(ls.buffer(w / 2, cap_style="flat")))
roads = unary_union(road_g).buffer(1.0).buffer(-1.0).intersection(area)
# the river: the same water polygons the game uses (OSM water + the Maumee relation, lidar/water.pkl)
water = unary_union([g.buffer(0) for g in pickle.load(open(os.path.join(WORK, "lidar", "water.pkl"), "rb"))
                     if g.intersects(area)] + [Polygon(a_["ring"]).buffer(0) for a_ in D["areas"] if a_["tags"].get("natural") == "water"]
                    or [Polygon()]).intersection(area)
exec(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "rivers.py")).read())         # rivers / creeks at their own level
parking = unary_union([Polygon(a["ring"]).buffer(0) for a in D["areas"] if a["tags"].get("amenity") == "parking"] or [Polygon()])
parks = unary_union([Polygon(a["ring"]).buffer(0) for a in D["areas"] if a["tags"].get("leisure") in ("park", "garden", "pitch")
                     or a["tags"].get("landuse") in ("grass", "recreation_ground")] or [Polygon()])
plaza = unary_union([Polygon(a["ring"]).buffer(0) for a in D["areas"] if a["tags"].get("highway") == "pedestrian"
                     or a["tags"].get("area:highway")] or [Polygon()])

# buildings first (their footprints are cut out of the ground)
REPL = json.load(open(os.path.join(REPO, "data", "replicas.json")))["replicas"]
import glob as _gr
_REPL_SKIP = {k for _f in _gr.glob(os.path.join(os.path.dirname(os.path.abspath(__file__)), "landmarks", "*_campus.json"))
              for k in json.load(open(_f)).get("replaces_replicas", [])}       # hand-built campuses that stand in for an older replica
REPL = [r for r in REPL if r["key"] not in _REPL_SKIP]
EXACT = pickle.load(open(os.path.join(WORK, "lidar", "downtown_exact.pkl"), "rb"))
foot_all = []
rep_here = []
for r in REPL:
    x, z = r["anchor"]; y = -z
    if X0 <= x < X1 and Y0 <= y < Y1: rep_here.append(r)
rep_keys = {r["key"] for r in rep_here}


def import_replica(r):
    p = os.path.join(REPO, "assets", "models", "bld_%s.glb" % r["key"])
    if not os.path.exists(p): return None
    before = set(bpy.data.objects)
    bpy.ops.import_scene.gltf(filepath=p)
    new = [o for o in bpy.data.objects if o not in before]
    for o in new:
        for uc in list(o.users_collection): uc.objects.unlink(o)
        coll("landmarks").objects.link(o)
        if o.parent is None:
            o.location = (r["anchor"][0], -r["anchor"][1], r.get("y", 0.0))
        if o.type == "MESH":
            for i, ms in enumerate(o.data.materials):
                if ms is None: continue
                base = ms.name.split(".")[0]
                o.data.materials[i] = mat(base)
    # footprint for the ground cut: the meshes' xy hull
    pts = [tuple((o.matrix_world @ Vector(c)).xy) for o in new if o.type == "MESH" for c in o.bound_box]
    return sbox(min(p[0] for p in pts), min(p[1] for p in pts), max(p[0] for p in pts), max(p[1] for p in pts)) if pts else None


for r in rep_here:
    fp = import_replica(r)
    if fp is not None: foot_all.append(fp.buffer(-1.0))
rep_u = unary_union(foot_all) if foot_all else Polygon()
print("landmarks", len(rep_here))


def wall_uv_quads(B, mtl, ring, z0, z1, base):
    """walls of one ring from z0 to z1 with UV = (metres along the wall, height above the building base)"""
    cs = list(ring.coords)
    run = 0.0
    for (ax, ay), (bx, by) in zip(cs, cs[1:]):
        L = math.hypot(bx - ax, by - ay)
        if L < 0.05: continue
        B.add(mtl, [(ax, ay, z0), (bx, by, z0), (bx, by, z1), (ax, ay, z1)], [[0, 1, 2, 3]],
              [[(run, z0 - base), (run + L, z0 - base), (run + L, z1 - base), (run, z1 - base)]])
        run += L


GWALL = []      # ground-floor wall segments (graffiti, bags against the wall)


NPITCH = [0]
SILO_FAC = None


def hip_roof(B, p, z, rise, r):
    """shingled hip roof over the minimum rotated rectangle of p (0.45 m overhang), eave at z, ridge at z + rise"""
    mr = list(p.minimum_rotated_rectangle.exterior.coords)[:4]
    (ax, ay), (bx, by), (cx, cy) = mr[0], mr[1], mr[2]
    L1, L2 = math.hypot(bx - ax, by - ay), math.hypot(cx - bx, cy - by)
    if L1 < L2: (ax, ay), (bx, by), (cx, cy) = mr[1], mr[2], mr[3]; L1, L2 = L2, L1
    ux, uy = (bx - ax) / L1, (by - ay) / L1; vx, vy = (cx - bx) / L2, (cy - by) / L2
    mx, my = (ax + cx) / 2, (ay + cy) / 2; hu, hv = L1 / 2 + 0.45, L2 / 2 + 0.45
    rise = min(rise, hv * 0.9)                                  # no steeper than about 42 degrees
    def Q(u, v, zz): return (mx + ux * u + vx * v, my + uy * u + vy * v, zz)
    rl = max(0.0, hu - hv)
    e = [Q(-hu, -hv, z), Q(hu, -hv, z), Q(hu, hv, z), Q(-hu, hv, z)]
    k0, k1 = Q(-rl, 0, z + rise), Q(rl, 0, z + rise)
    rm = SHINGLE if r.random() < 0.65 else SHINGLE_B
    B.add(rm, e + [k0, k1], [[0, 1, 5, 4], [2, 3, 4, 5], [1, 2, 5], [3, 0, 4]])
    B.add(TRIM, [Q(-hu, -hv, z - 0.25), Q(hu, -hv, z - 0.25), Q(hu, hv, z - 0.25), Q(-hu, hv, z - 0.25)] + e,
          [[0, 1, 5, 4], [1, 2, 6, 5], [2, 3, 7, 6], [3, 0, 4, 7], [3, 2, 1, 0]])      # fascia and soffit


def building(key, tiers, ground, shop=True, pitch=0.0, fac=None):
    """tiers: [(z0_above_ground, z1_above_ground, polygon)]; ground = base z; pitch > 0: a shingled hip roof of that
    rise over the footprint's rectangle instead of the flat roof, parapet and rooftop units (apartments, condos)"""
    B = MB()
    top = max(t[1] for t in tiers)
    area_ = max(t[2].area for t in tiers)
    fm = fac or facade_for(key, top, area_, shop)
    r = random.Random(shash(key) & 0xffffffff)
    for z0, z1, pg in tiers:
        for p in polys(shapely.geometry.polygon.orient(pg.buffer(0), 1.0)):
            for ring in [p.exterior] + list(p.interiors):
                wall_uv_quads(B, fm, ring, ground + z0 - (0.4 if z0 < 0.5 else 0.0), ground + z1, ground)
            # stone belt course over the shop fronts and a projecting cornice at the top (not on glass towers)
            if pitch > 0: hip_roof(B, p, ground + z1, pitch, r); continue
            if "curtain" not in fm.name and z1 - z0 > 5:
                bands = [(z1 - 0.7, z1 - 0.1, 0.32)]
                if z0 < 0.5 and z1 > 7: bands.append((4.3, 4.6, 0.14))
                for b0, b1, out_ in bands:
                    ob = p.buffer(out_, join_style=2)
                    for q in polys(ob):
                        cs = list(q.exterior.coords)
                        for (ax, ay), (bx, by) in zip(cs, cs[1:]):
                            B.add(CAP, [(ax, ay, ground + b0), (bx, by, ground + b0), (bx, by, ground + b1), (ax, ay, ground + b1)], [[0, 1, 2, 3]])
                        for t in tris(q.difference(p)):
                            B.add(CAP, [(x, y, ground + b1) for x, y in t], [[0, 1, 2]])
                            B.add(CAP, [(x, y, ground + b0) for x, y in t], [[0, 2, 1]])
            if z0 < 0.5:
                cs = list(p.exterior.coords)
                for (ax, ay), (bx, by) in zip(cs, cs[1:]):
                    if math.hypot(bx - ax, by - ay) > 5: GWALL.append((ax, ay, bx, by, ground))
            # flat roof + parapet cap + rooftop units
            for t in tris(p):
                B.add(ROOF if r.random() < 0.6 else ROOF_GRAVEL, [(x, y, ground + z1 - 0.05) for x, y in t], [[0, 1, 2]])
            rim = p.difference(p.buffer(-0.35))
            for q in polys(rim):
                for t in tris(q): B.add(CAP, [(x, y, ground + z1 + 0.6) for x, y in t], [[0, 1, 2]])
                for ring in [q.exterior] + list(q.interiors):
                    cs = list(ring.coords)
                    for (ax, ay), (bx, by) in zip(cs, cs[1:]):
                        B.add(CAP, [(ax, ay, ground + z1), (bx, by, ground + z1), (bx, by, ground + z1 + 0.6), (ax, ay, ground + z1 + 0.6)], [[0, 1, 2, 3]])
            if p.area > 150 and z1 > 6:
                inner = p.buffer(-3.0)
                for _ in range(min(6, int(p.area / 400) + 1)):
                    if inner.is_empty: break
                    minx, miny, maxx, maxy = inner.bounds
                    cx, cy = r.uniform(minx, maxx), r.uniform(miny, maxy)
                    if not Point(cx, cy).within(inner): continue
                    w, d, hh = r.uniform(1.5, 4), r.uniform(1.5, 3), r.uniform(1.2, 2.5)
                    zb = ground + z1
                    V = [(cx - w, cy - d, zb), (cx + w, cy - d, zb), (cx + w, cy + d, zb), (cx - w, cy + d, zb)]
                    V += [(x, y, zb + hh) for x, y, _ in V]
                    B.add(HVAC, V, [[0, 3, 2, 1], [4, 5, 6, 7], [0, 1, 5, 4], [1, 2, 6, 5], [2, 3, 7, 6], [3, 0, 4, 7]])
    B.done("b_" + key, "buildings")


# ------------------------------------------------------------------ houses (residential tiles: East Toledo and on)
# A light house: real walls, gable / hip roof, porch, foundation, chimney as geometry (a few hundred faces), siding laps,
# trim and windows in the shader. Classified from the footprint and the LiDAR eave height.
SIDINGS = [((0.82, 0.82, 0.78), "white"), ((0.6, 0.6, 0.57), "grey"), ((0.68, 0.62, 0.5), "beige"), ((0.75, 0.7, 0.48), "yellow"),
           ((0.5, 0.58, 0.62), "blue"), ((0.42, 0.5, 0.4), "green"), ((0.42, 0.33, 0.25), "brown"), ((0.55, 0.53, 0.5), "taupe")]
HFAC = {}


def house_mat(r):
    if r.random() < 0.15:
        k = ("brick", 0)
        if k not in HFAC: HFAC[k] = facade_mat("house_brick", "red_brick_03", (0.85, 0.8, 0.78), 2.0, 2.6, 2.75, 0.75, shop=False,
                                               win_u=(0.33, 0.67), win_v=(0.2, 0.78), lap=0.0)
        return HFAC[k]
    i = r.randrange(len(SIDINGS)); k = ("sid", i)
    if k not in HFAC:
        HFAC[k] = facade_mat("house_" + SIDINGS[i][1], "", SIDINGS[i][0], 1.0, 2.6, 2.75, 0.75, shop=False,
                             win_u=(0.33, 0.67), win_v=(0.2, 0.78), lap=0.18)
    return HFAC[k]


SHINGLE = plain_mat("shingles", "grey_roof_01", (0.55, 0.53, 0.52), 0.9, 0.0, 3.0)
SILO_FAC = plain_mat("silo_concrete", "concrete_wall_008", (0.8, 0.78, 0.73), 0.85, 0.0, 4.0)
SHINGLE_B = plain_mat("shingles_brown", "grey_roof_01", (0.5, 0.38, 0.3), 0.9, 0.0, 3.0)
TRIM = plain_mat("trim", "", (0.78, 0.78, 0.75), 0.6, 0.0, 1.0)
FOUND = plain_mat("foundation", "concrete_wall_008", (0.6, 0.58, 0.55), 0.9, 0.0, 1.5)
CHIM = plain_mat("chimney", "red_brick_03", (0.8, 0.75, 0.72), 0.9, 0.0, 1.5)
DOOR = plain_mat("door", "", (0.15, 0.08, 0.05), 0.5, 0.0, 1.0)
GARAGE_DOOR = plain_mat("garage_door", "", (0.7, 0.7, 0.68), 0.5, 0.2, 1.0)
for _m in (SHINGLE, SHINGLE_B, TRIM, FOUND, GARAGE_DOOR):
    pass
ROAD_LINES = [LineString(r_["pts"]) for r_ in D["roads"] if r_["tags"].get("highway") in W_ and r_["tags"].get("highway") != "service"]
from shapely.strtree import STRtree as _STR
ROAD_T = _STR(ROAD_LINES)


def orient_rect(pg):
    r = pg.minimum_rotated_rectangle
    cs = list(r.exterior.coords)[:4]
    e0 = (cs[1][0] - cs[0][0], cs[1][1] - cs[0][1]); e1 = (cs[2][0] - cs[1][0], cs[2][1] - cs[1][1])
    l0, l1 = math.hypot(*e0), math.hypot(*e1)
    if l0 < l1: e0, e1, l0, l1 = e1, e0, l1, l0
    c = r.centroid
    return (c.x, c.y), (e0[0] / l0, e0[1] / l0), (e1[0] / l1, e1[1] / l1), l0 / 2, l1 / 2


def hbox(B, m, c, u, v, hu, hv, z0, z1, top=True):
    P = lambda a, b, z: (c[0] + u[0] * a + v[0] * b, c[1] + u[1] * a + v[1] * b, z)
    V = [P(-hu, -hv, z0), P(hu, -hv, z0), P(hu, hv, z0), P(-hu, hv, z0), P(-hu, -hv, z1), P(hu, -hv, z1), P(hu, hv, z1), P(-hu, hv, z1)]
    F = [[0, 1, 5, 4], [1, 2, 6, 5], [2, 3, 7, 6], [3, 0, 4, 7]] + ([[4, 5, 6, 7]] if top else [])
    B.add(m, V, F)


def house(key, pg, L_, ground):
    r = random.Random(shash(key))
    c, u, v, hu, hv = orient_rect(pg)
    # front: the side looking at the nearest street
    best = None
    for ax_, hl, ho in ((u, hu, hv), (v, hv, hu), ((-u[0], -u[1]), hu, hv), ((-v[0], -v[1]), hv, hu)):
        q = Point(c[0] + ax_[0] * (hl + 5), c[1] + ax_[1] * (hl + 5))
        i = ROAD_T.nearest(q); d = ROAD_LINES[int(i)].distance(q) if i is not None else 99
        if best is None or d < best[0]: best = (d, ax_, hl, ho)
    _, n, hd, hw = best
    t = (-n[1], n[0])
    eave = max(2.9, min(6.2, float(L_.get("eave", 4.6)))) if L_.get("eave") else (5.6 if hd * hw > 40 else 3.2)
    h_top = min(float(L_.get("h", eave + 2.4)), eave + 4.5)      # canopy over the roof inflates the LiDAR top
    flat = L_.get("roof") == "flat" or h_top - eave < 0.6
    rise = 0.0 if flat else max(1.4, min(h_top - eave, hw * 1.05))
    wm = house_mat(r)
    B = MB()
    base = ground
    # walls (UV: metres along the wall, height above the ground), with the gable ends carried up into the roof
    P = lambda a, b, z: (c[0] + n[0] * a + t[0] * b, c[1] + n[1] * a + t[1] * b, z)
    corners = [P(hd, -hw, 0), P(hd, hw, 0), P(-hd, hw, 0), P(-hd, -hw, 0)]      # front-right ... clockwise seen from above?
    ring = corners + [corners[0]]
    run = 0.0
    side_gable = (not flat) and r.random() < 0.25 and hw > hd * 0.9   # ridge parallel to the street on some
    for k, (a_, b_) in enumerate(zip(ring, ring[1:])):
        L = math.hypot(b_[0] - a_[0], b_[1] - a_[1])
        z0, z1 = base - 0.3, base + eave
        quad = [(a_[0], a_[1], z0), (b_[0], b_[1], z0), (b_[0], b_[1], z1), (a_[0], a_[1], z1)]
        uvs = [(run, -0.3), (run + L, -0.3), (run + L, eave), (run, eave)]
        B.add(wm, quad, [[0, 1, 2, 3]], [uvs])
        gable_wall = (k in (0, 2)) if not side_gable else (k in (1, 3))
        if not flat and gable_wall:
            mx, my = (a_[0] + b_[0]) / 2, (a_[1] + b_[1]) / 2
            B.add(wm, [(a_[0], a_[1], z1), (b_[0], b_[1], z1), (mx, my, z1 + rise - 0.15)], [[0, 1, 2]],
                  [[(run, eave), (run + L, eave), (run + L / 2, eave + rise - 0.15)]])
        run += L
    # make sure the walls face outward
    # foundation band, slightly proud of the wall
    hbox(B, FOUND, c, n, t, hd + 0.03, hw + 0.03, base - 0.3, base + 0.55, top=False)
    # roof
    rm = SHINGLE if r.random() < 0.65 else SHINGLE_B
    ov = 0.35; ze = base + eave
    if flat:
        hbox(B, ROOF, c, n, t, hd + 0.05, hw + 0.05, ze, ze + 0.15)
    else:
        if side_gable:
            A, Bv, ha, hb = t, n, hw, hd           # ridge along the street
        else:
            A, Bv, ha, hb = n, t, hd, hw           # ridge front to back (East Toledo's usual front gable)
        Q = lambda a, b, z: (c[0] + A[0] * a + Bv[0] * b, c[1] + A[1] * a + Bv[1] * b, z)
        hip = r.random() < 0.12
        e = [Q(-ha - ov, -hb - ov, ze - 0.12), Q(ha + ov, -hb - ov, ze - 0.12), Q(ha + ov, hb + ov, ze - 0.12), Q(-ha - ov, hb + ov, ze - 0.12)]
        if hip:
            rl = max(ha - hb, 0.2)
            r0, r1 = Q(-rl, 0, ze + rise), Q(rl, 0, ze + rise)
            B.add(rm, e + [r0, r1], [[0, 1, 5, 4], [2, 3, 4, 5], [1, 2, 5], [3, 0, 4]])
        else:
            r0, r1 = Q(-ha - ov, 0, ze + rise), Q(ha + ov, 0, ze + rise)
            B.add(rm, e + [r0, r1], [[0, 1, 5, 4], [2, 3, 4, 5]])
            B.add(rm, [(x, y, z - 0.06) for x, y, z in e + [r0, r1]], [[4, 5, 1, 0], [5, 4, 3, 2]])     # underside (soffit)
        # fascia boards along the eaves
        for a_, b_ in ((e[0], e[1]), (e[2], e[3])):
            B.add(TRIM, [a_, b_, (b_[0], b_[1], b_[2] - 0.18), (a_[0], a_[1], a_[2] - 0.18)], [[0, 1, 2, 3]])
    if r.random() < 0.35 and not flat:          # brick chimney through the roof
        cx_, cy_ = c[0] + t[0] * hw * r.choice((-0.6, 0.6)) - n[0] * hd * 0.3, c[1] + t[1] * hw * r.choice((-0.6, 0.6)) - n[1] * hd * 0.3
        hbox(B, CHIM, (cx_, cy_), n, t, 0.3, 0.35, ze, ze + rise + 0.9)
    # front door + porch (deck, posts, roof, steps, railing)
    fc = (c[0] + n[0] * hd, c[1] + n[1] * hd)
    dpos = r.uniform(-hw * 0.4, hw * 0.4)
    hbox(B, DOOR, (fc[0] + t[0] * dpos + n[0] * 0.03, fc[1] + t[1] * dpos + n[1] * 0.03), n, t, 0.03, 0.46, base + 0.75, base + 2.8)
    if r.random() < 0.8 and hw > 2.5:
        pw = min(hw - 0.2, r.uniform(2.2, hw)); pd = r.uniform(1.8, 2.6)
        pc = (fc[0] + n[0] * pd / 2, fc[1] + n[1] * pd / 2)
        hbox(B, FOUND if r.random() < 0.5 else TRIM, pc, n, t, pd / 2, pw, base - 0.2, base + 0.72)
        for k in range(3):
            sc = (fc[0] + n[0] * (pd + 0.15 + k * 0.28), fc[1] + n[1] * (pd + 0.15 + k * 0.28))
            hbox(B, FOUND, (sc[0] + t[0] * dpos * 0.5, sc[1] + t[1] * dpos * 0.5), n, t, 0.14, 0.6, base - 0.2, base + 0.72 - 0.2 * (k + 1))
        for e_ in (-1, 1):
            q = (fc[0] + n[0] * (pd - 0.15) + t[0] * e_ * (pw - 0.15), fc[1] + n[1] * (pd - 0.15) + t[1] * e_ * (pw - 0.15))
            hbox(B, TRIM, q, n, t, 0.08, 0.08, base + 0.72, base + 3.0)
            rq = (fc[0] + n[0] * (pd - 0.1) + t[0] * e_ * pw * 0.6, fc[1] + n[1] * (pd - 0.1) + t[1] * e_ * pw * 0.6)
            hbox(B, TRIM, rq, n, t, 0.03, pw * 0.36, base + 1.55, base + 1.62)
            hbox(B, TRIM, rq, n, t, 0.03, pw * 0.36, base + 0.8, base + 0.86)
        hbox(B, rm, pc, n, t, pd / 2 + 0.2, pw + 0.2, base + 3.0, base + 3.12)
    B.done("h_" + key, "houses")


def garage(key, pg, L_, ground):
    r = random.Random(shash(key))
    c, u, v, hu, hv = orient_rect(pg)
    B = MB(); wm = house_mat(r); h = 2.7
    P = lambda a, b, z: (c[0] + u[0] * a + v[0] * b, c[1] + u[1] * a + v[1] * b, z)
    cs = [P(-hu, -hv, 0), P(hu, -hv, 0), P(hu, hv, 0), P(-hu, hv, 0)]; run = 0
    for a_, b_ in zip(cs, cs[1:] + cs[:1]):
        L = math.hypot(b_[0] - a_[0], b_[1] - a_[1])
        B.add(FOUND if r.random() < 0.3 else wm, [(a_[0], a_[1], ground - 0.2), (b_[0], b_[1], ground - 0.2), (b_[0], b_[1], ground + h), (a_[0], a_[1], ground + h)],
              [[0, 1, 2, 3]], [[(run, 3), (run + L, 3), (run + L, 3), (run, 3)]]); run += L      # v=3 keeps windows off garages
    hbox(B, GARAGE_DOOR, P(0, -hv - 0.02, 0)[:2], u, v, min(hu - 0.3, 1.25), 0.02, ground, ground + 2.1, top=False)
    Q = lambda a, b, z: (c[0] + u[0] * a + v[0] * b, c[1] + u[1] * a + v[1] * b, z)
    rise = 1.0; e = [Q(-hu - 0.2, -hv - 0.2, ground + h), Q(hu + 0.2, -hv - 0.2, ground + h), Q(hu + 0.2, hv + 0.2, ground + h), Q(-hu - 0.2, hv + 0.2, ground + h)]
    B.add(SHINGLE, e + [Q(-hu - 0.2, 0, ground + h + rise), Q(hu + 0.2, 0, ground + h + rise)], [[0, 1, 5, 4], [2, 3, 4, 5]])
    B.add(wm, [Q(-hu, -hv, ground + h), Q(-hu, hv, ground + h), Q(-hu, 0, ground + h + rise)], [[0, 1, 2]], [[(0, 3), (1, 3), (0.5, 3)]])
    B.add(wm, [Q(hu, -hv, ground + h), Q(hu, hv, ground + h), Q(hu, 0, ground + h + rise)], [[0, 2, 1]], [[(0, 3), (0.5, 3), (1, 3)]])
    B.done("g_" + key, "houses")


def kind_of(b, pg, L_):
    """house / garage / block from the footprint, OSM tag and LiDAR"""
    tag = b["tags"].get("building", "yes")
    h = float(L_.get("h", 6.0)); A = pg.area
    if tag in ("garage", "shed", "carport") or (A < 55 and h < 5.5): return "garage"
    if tag in ("house", "detached", "semidetached_house", "residential", "bungalow") and A < 450: return "house"
    luc = b["tags"].get("c:luc", ""); ccls = b["tags"].get("c:cls", "")
    if (luc[:1] == "5" or ccls == "R") and A < 650 and tag not in ("garage", "shed", "apartments"): return "house"   # county: residential parcel
    if luc and luc[:1] != "5" and ccls and ccls != "R": return "block"
    if tag in ("yes",) and A < 300 and h < 12.5: return "house"
    # LiDAR height over a house is often the tree canopy above it: trust the eave on small footprints
    if tag in ("yes", "house", "residential", "detached") and A < 330 and float(L_.get("eave", 99)) < 7.5: return "house"
    return "block"


exec(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "houses.py")).read())      # real houses

nb = 0
nhouse = 0
BLOCKS = []        # non-house buildings (dumpsters go behind these, not beside houses)
for key, e in EXACT.items():
    if key in rep_keys: continue
    tiers = []
    for t_ in e["tiers"]:
        z0, z1, w = t_[:3]
        g = wkt.loads(w)
        if g.is_empty or not g.intersects(area): continue
        tiers.append((z0, z1, g))
    if not tiers: continue
    fp = unary_union([t[2] for t in tiers])
    if not area.contains(fp.centroid): continue
    if fp.centroid.within(rep_u): continue
    ground = float(e.get("ground", DATUM)) - DATUM
    building(key, tiers, ground); BLOCKS.append(unary_union([t[2] for t in tiers]))
    foot_all.append(fp); nb += 1
exact_u = unary_union([wkt.loads(t[2]) for e in EXACT.values() for t in e["tiers"]])
import glob as _g0
STADIUM_BLD = {i for _f in _g0.glob(os.path.join(os.path.dirname(os.path.abspath(__file__)), "landmarks", "*_*.json"))
               for i in json.load(open(_f)).get("replaces_buildings", [])}     # drawn by stadiums.py instead
_CAMPUS_U = unary_union([Polygon(bb_["poly"], bb_.get("holes", [])).buffer(2.0) if "poly" in bb_ else Point(*bb_["circle"][:2]).buffer(bb_["circle"][2] + 2)
                         for _f in _g0.glob(os.path.join(os.path.dirname(os.path.abspath(__file__)), "landmarks", "*_campus.json"))
                         for bb_ in json.load(open(_f))["blocks"]]
                        + [Polygon(json.load(open(_f))["site"]) for _f in _g0.glob(os.path.join(os.path.dirname(os.path.abspath(__file__)), "landmarks", "*_campus.json"))
                           if json.load(open(_f)).get("site")])          # anything under a hand-built school (or on its cleared site) is replaced by it
def _stadium_outline0(S):            # footprint of a hand-built stadium (general buildings on its stands are skipped)
    T = S.get("track") or {}; R = T.get("inner_radius", 27) + T.get("lanes", 6) * T.get("lane_w", 1.22) + 3
    ya = T.get("straight", 100) / 2 + R
    ks = [S[k][e] for k in ("home_stands", "visitor_stands") if S.get(k) for e in ("front", "back")] + ([S["press_box"]["x0"], S["press_box"]["x1"]] if S.get("press_box") else [])
    if "frame" in S:
        o = S["frame"]["origin"]; u = S["frame"]["axis"]; n = math.hypot(*u); u = (u[0] / n, u[1] / n); r = (u[1], -u[0])
        xs_ = [-R, R] + ks; q = [(min(xs_) - 1, -ya), (max(xs_) + 1, -ya), (max(xs_) + 1, ya), (min(xs_) - 1, ya)]
        return Polygon([(o[0] + x * r[0] + y * u[0], o[1] + x * r[1] + y * u[1]) for x, y in q])
    cx_, cy_ = S["field_centre"]; xs_ = [cx_ - R, cx_ + R] + ks
    return sbox(min(xs_) - 1, cy_ - ya, max(xs_) + 1, cy_ + ya)
_STAD_U = unary_union([_stadium_outline0(json.load(open(_f))) for _f in _g0.glob(os.path.join(os.path.dirname(os.path.abspath(__file__)), "landmarks", "*_stadium.json"))])
exec(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "tanks.py")).read())         # silos / storage tanks
exec(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "weiler.py")).read())        # Weiler Homes rows
SIGN_BLD = []
for b in D["buildings"]:
    if b["id"] in rep_keys or b["id"] in EXACT or b["id"] in STADIUM_BLD: continue
    _c0 = Polygon(b["ring"]).buffer(0).centroid
    if not _CAMPUS_U.is_empty and _c0.within(_CAMPUS_U): continue
    if not _STAD_U.is_empty and _c0.within(_STAD_U): continue
    pg = Polygon(b["ring"]).buffer(0)
    if pg.is_empty or not area.contains(pg.centroid): continue      # tiles: each building belongs to the tile holding its centre
    if pg.is_empty or not pg.intersects(area) or pg.centroid.within(rep_u) or pg.centroid.within(exact_u): continue
    L_ = b.get("lidar", {})
    h = max(3.5, float(L_.get("h", 8.0)))
    ground = float(L_.get("g", DATUM + TZ(pg.centroid.x, pg.centroid.y))) - DATUM
    if is_tank(b): tank(b, pg, h, ground); foot_all.append(pg); nb += 1; continue
    if is_weiler_row(pg, L_): weiler_building(b, pg, L_, ground); foot_all.append(pg); nb += 1; continue
    k_ = kind_of(b, pg, L_)
    if k_ == "house": real_house(b, pg, L_, ground); nhouse += 1
    elif k_ == "garage": garage(b["id"], pg, L_, ground); nhouse += 1
    else:
        if b.get("blook"): BLOOK[b["id"]] = b["blook"]
        SIGN_BLD.append((b, pg, ground, float(L_.get("eave", h))))      # business signs (bizsigns.py)
        try: st_ = float(b["tags"].get("c:stories") or 0)
        except ValueError: st_ = 0
        if st_ and h > st_ * 4.6 + 4: h = st_ * 4.2 + 1.2          # county storeys over a canopy-inflated LiDAR top
        # shop fronts only where there are shops: commercial parcels (county land use 4xx), OSM shops / retail,
        # the downtown core; apartments, public housing (Weiler Homes), schools, churches, industry get windows
        tg = b["tags"]; luc = tg.get("c:luc", "")
        shop = (luc[:1] == "4" or tg.get("shop") or tg.get("building") in ("retail", "commercial", "supermarket")
                or tg.get("amenity") in ("restaurant", "fast_food", "bar", "cafe", "pharmacy", "bank") or CORE_T.contains(pg.centroid))
        if tg.get("building") in ("apartments", "residential", "school", "church", "industrial", "warehouse", "hospital") or luc[:1] in ("5", "3", "6"):
            shop = bool(luc[:1] == "4" or tg.get("shop"))
        # grain elevators / silo banks: a scalloped outline of many arcs and tall (no windows, bare stained concrete)
        if h > 18 and len(b["ring"]) > 60 and pg.length > 1.12 * pg.convex_hull.length:
            building(b["id"], [(0.0, h, pg)], ground, False, fac=SILO_FAC); BLOCKS.append(pg); foot_all.append(pg); nb += 1; continue
        eave_ = float(L_.get("eave", h))   # LiDAR shows a pitched roof (apartments, condos, offices outside the core)
        if not shop and 3.0 < eave_ < 12 and h - eave_ > 1.2 and not CORE_T.contains(pg.centroid) and pg.area < 4000 \
                and pg.area / max(1.0, pg.minimum_rotated_rectangle.area) > 0.8:
            building(b["id"], [(0.0, eave_, pg)], ground, False, pitch=h - eave_); NPITCH[0] += 1
        else:
            building(b["id"], [(0.0, h, pg)], ground, bool(shop))
        BLOCKS.append(pg)
    foot_all.append(pg); nb += 1
HB.done("houses", "houses")
TK.done("tanks", "buildings")
WB_MB.done("weiler_rows", "buildings")
print("buildings", nb, "of them houses / garages", nhouse, "house parts", NPARTS[0], "pitched blocks", NPITCH[0])
_CAMPUS_B = unary_union([Polygon(bb_["poly"], bb_.get("holes", [])).buffer(0) if "poly" in bb_ else Point(*bb_["circle"][:2]).buffer(bb_["circle"][2])
                         for _f in _g0.glob(os.path.join(os.path.dirname(os.path.abspath(__file__)), "landmarks", "*_campus.json"))
                         for bb_ in json.load(open(_f))["blocks"]])
foot = unary_union(foot_all + ([_CAMPUS_B.intersection(area.buffer(50))] if not _CAMPUS_B.is_empty else []))   # hand-built schools count as buildings (no trees / clutter inside)

# ground layers, cut against each other
MAT_ASPH = plain_mat("asphalt", "asphalt_02", (0.8, 0.8, 0.8), 0.9, 0.0, 3.0)
MAT_SIDE = plain_mat("sidewalk", "concrete_pavement", (0.78, 0.76, 0.72), 0.85, 0.0, 1.8)
MAT_GRASS = patchy(plain_mat("grass", "grass_ground", (0.5, 0.74, 0.36), 0.9, 0.0, 2.5, bump=1.6))   # patchy lawns, not one flat carpet
MAT_LOT = plain_mat("lot", "asphalt_04", (0.75, 0.75, 0.75), 0.9, 0.0, 3.0)
MAT_PLAZA = plain_mat("plaza", "brushed_concrete", (0.95, 0.93, 0.9), 0.8, 0.0, 2.5)
MAT_WATER = bpy.data.materials.new("maumee"); MAT_WATER.use_nodes = True
# Lake Erie's western basin and the Maumee are silty: olive-brown seen from above, never a clear blue mirror
# (OSIP aerial). Wind chop: long swells (~8 m) plus short ripples, so the sky reflection breaks up (2026-12-02).
wb = MAT_WATER.node_tree.nodes["Principled BSDF"]; wb.inputs["Base Color"].default_value = (0.085, 0.075, 0.042, 1)
wb.inputs["Roughness"].default_value = 0.05; wb.inputs["IOR"].default_value = 1.333
_wN, _wL = MAT_WATER.node_tree.nodes, MAT_WATER.node_tree.links
_wtc = _wN.new("ShaderNodeTexCoord")
_wsw = _wN.new("ShaderNodeTexWave"); _wsw.wave_profile = "SIN"; _wsw.inputs["Scale"].default_value = 0.12
_wsw.inputs["Distortion"].default_value = 14.0; _wsw.inputs["Detail"].default_value = 3.0; _wL.new(_wtc.outputs["Object"], _wsw.inputs["Vector"])
wn = _wN.new("ShaderNodeTexNoise"); wn.inputs["Scale"].default_value = 1.6; wn.inputs["Detail"].default_value = 8; _wL.new(_wtc.outputs["Object"], wn.inputs["Vector"])
_wb1 = _wN.new("ShaderNodeBump"); _wb1.inputs["Strength"].default_value = 0.35; _wb1.inputs["Distance"].default_value = 0.3
_wL.new(_wsw.outputs["Fac"], _wb1.inputs["Height"])
wbp = _wN.new("ShaderNodeBump"); wbp.inputs["Strength"].default_value = 0.25
_wL.new(wn.outputs["Fac"], wbp.inputs["Height"]); _wL.new(_wb1.outputs["Normal"], wbp.inputs["Normal"]); _wL.new(wbp.outputs["Normal"], wb.inputs["Normal"])

water_g = water.difference(roads)
road_g2 = roads.difference(water)
side_u = unary_union(side_g).intersection(area).difference(roads).difference(foot).difference(water)
lot_g = parking.intersection(area).difference(roads).difference(foot).difference(side_u)
plaza_g = plaza.intersection(area).difference(roads).difference(foot)
park_g = parks.intersection(area).difference(roads).difference(foot).difference(side_u).difference(lot_g)
rest = area.difference(roads).difference(foot).difference(water).difference(side_u).difference(lot_g).difference(plaza_g)
# swimming pools (pools.py): OSM / aerial pools and backyard pools; in-ground decks are cut out of the lawns, parks and lots
import importlib.util as _iu
_ps = _iu.spec_from_file_location("gc_pools", os.path.join(os.path.dirname(os.path.abspath(__file__)), "pools.py")); PLm = _iu.module_from_spec(_ps); _ps.loader.exec_module(PLm)
_sp = os.path.join(os.path.dirname(os.path.abspath(AREA)), "study.json")
POOL_SITES = ([s_ for s_ in PLm.pool_sites(D, json.load(open(_sp)).get("trees", []) if os.path.exists(_sp) else [], (X0, Y0, X1, Y1))
               if area.contains(s_["poly"].centroid) and not s_["poly"].intersects(water)] if PIECE != "ring" else [])
_pcut = unary_union([s_["poly"].buffer(1.3, join_style=2) for s_ in POOL_SITES if s_["kind"] == "inground"] or [Polygon()])
rest = rest.difference(_pcut); park_g = park_g.difference(_pcut); lot_g = lot_g.difference(_pcut)
# big water (the Maumee, the lake) flat at the lake's level; creek and river reaches at their own level (rivers.py)
_wbig = [q for q in polys(water_g) if q.area >= 200000.0]; _wsmall = [q for q in polys(water_g) if q.area < 200000.0]
if _wbig: drape("water", unary_union(_wbig), MAT_WATER, "ground", flat=WATER_Z)
if _wsmall: drape("water_river", unary_union(_wsmall), MAT_WATER, "ground", flat=RIVER_Z)
if POOL_SITES: PLm.build_pool_object(bpy, POOL_SITES, TZ, coll("ground")); print("pools", len(POOL_SITES))
exec(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "shore.py")).read())         # riprap on lake / river shores
if PIECE == "ring":     # a skirt of ring ground tucked 6 m under the city's edge, just below it: no crack at the seam
    from shapely.affinity import translate as _str
    _sk = sbox(X0, Y0, X1, Y1).intersection(_str(CORE, RSHIFT, 0)).intersection(_str(LAND.difference(CORE), RSHIFT, 0).buffer(6))
    if not _sk.is_empty: drape("ring_skirt", _sk, plain_mat("ring_skirt", "grass_ground", (0.45, 0.55, 0.3), 0.95, 0.0, 3.0), "ground", dz=-0.12, cell=8.0)
exec(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "sea.py")).read())           # Lake Erie to the horizon round the island
# a soil underlay a little below everything: hairline cracks between the separately draped ground layers showed the
# sky through them (a thin blue line along the walks, 2026-12-02)
_UL = area.difference(water).difference(_pcut); _UN = _UL.intersection(roads.buffer(8.0))   # (no underlay inside pool basins)   # underlay: whatever shows through gaps
drape("underlay", _UL.difference(_UN), patchy(plain_mat("underlay", "gravel_ground_01", (0.42, 0.38, 0.33), 1.0, 0.0, 2.0, bump=1.2), (0.6, 0.55, 0.5), (1.15, 1.08, 0.95), 0.15, 0.8), "ground", dz=-0.15, cell=16.0)   # gravel and dirt in yards and lots
drape("underlay_road", _UN, patchy(plain_mat("underlay_road", "asphalt_04", (0.62, 0.62, 0.6), 0.92, 0.0, 3.0), (0.8, 0.8, 0.8), (1.1, 1.08, 1.04), 0.12, 0.6), "ground", dz=-0.15, cell=16.0)   # old asphalt beside streets (aprons, wide spots)
drape("roads", road_g2, MAT_ASPH, "ground", dz=0.0)
drape("sidewalks", side_u, MAT_SIDE, "ground", dz=0.15)
drape("lots", lot_g, MAT_LOT, "ground", dz=0.02)
drape("plazas", plaza_g, MAT_PLAZA, "ground", dz=0.12)
# sports: artificial-turf and grass fields with their lines, a running track round stadium fields, courts, bleachers
SP = MB(); NOGRASS = []
MAT_TURF = plain_mat("turf", "", (0.035, 0.062, 0.04), 0.75, 0.0, 1.0)
_tn = MAT_TURF.node_tree; _tc = _tn.nodes.new("ShaderNodeTexCoord"); _mp = _tn.nodes.new("ShaderNodeMapping"); _mp.inputs["Scale"].default_value = (0.2, 0.2, 0.2)
_tn.links.new(_tc.outputs["Object"], _mp.inputs["Vector"]); _wv = _tn.nodes.new("ShaderNodeTexWave"); _wv.wave_profile = "SAW"
_tn.links.new(_mp.outputs["Vector"], _wv.inputs["Vector"]); _wv.inputs["Scale"].default_value = 1.0
_rp = _tn.nodes.new("ShaderNodeValToRGB"); _rp.color_ramp.elements[0].color = (0.016, 0.04, 0.019, 1); _rp.color_ramp.elements[1].color = (0.024, 0.054, 0.026, 1)   # darker, greyer: matches the 2026 aerial
_tn.links.new(_wv.outputs["Fac"], _rp.inputs["Fac"]); _tn.links.new(_rp.outputs["Color"], _tn.nodes["Principled BSDF"].inputs["Base Color"])
MAT_TRACK = plain_mat("track_rubber", "", (0.16, 0.035, 0.02), 0.95, 0.0, 1.0)
for _m in (MAT_TURF, MAT_TRACK):          # matte: turf fibres and rubber granules barely reflect (sun glare made them pastel)
    _b = _m.node_tree.nodes["Principled BSDF"]; _b.inputs["Roughness"].default_value = 0.97
    if "Specular IOR Level" in _b.inputs: _b.inputs["Specular IOR Level"].default_value = 0.15
MAT_COURT = plain_mat("court", "concrete_pavement", (0.6, 0.6, 0.58), 0.8, 0.0, 2.0)
MAT_LINE = plain_mat("field_line", "", (0.85, 0.85, 0.83), 0.7, 0.0, 1.0)
MAT_ALU = plain_mat("bleacher_alu", "", (0.6, 0.62, 0.63), 0.35, 0.9, 1.0)
PRESS_GLASS = glass("press_glass", (0.05, 0.06, 0.07), 0.05)


def _rect_frame(pg):
    r = pg.minimum_rotated_rectangle; cs = list(r.exterior.coords)[:4]
    e0 = (cs[1][0] - cs[0][0], cs[1][1] - cs[0][1]); e1 = (cs[2][0] - cs[1][0], cs[2][1] - cs[1][1])
    l0, l1 = math.hypot(*e0), math.hypot(*e1)
    if l0 < l1: e0, e1, l0, l1 = e1, e0, l1, l0
    return (r.centroid.x, r.centroid.y), (e0[0] / l0, e0[1] / l0), (e1[0] / l1, e1[1] / l1), l0 / 2, l1 / 2


def _flat(m, geom, dz, cell=4.0):
    """Drape a flat surface on the terrain. Big pieces are cut on a 4 m grid first: one triangle across a whole field
    is a plane between its corners, and the turf, lines and paint (each its own plane) then cut through each other."""
    for q in polys(geom):
        x0_, y0_, x1_, y1_ = q.bounds
        if max(x1_ - x0_, y1_ - y0_) <= cell: pieces = [q]
        else:
            pieces = []
            for gx in range(int(math.floor(x0_ / cell)), int(math.ceil(x1_ / cell))):
                for gy in range(int(math.floor(y0_ / cell)), int(math.ceil(y1_ / cell))):
                    c_ = sbox(gx * cell, gy * cell, (gx + 1) * cell, (gy + 1) * cell)
                    if c_.intersects(q): pieces += polys(q.intersection(c_))
        for q_ in pieces:
            for t in tris(q_): SP.add(m, [(x, y, TZ(x, y) + dz) for x, y in t], [[0, 1, 2]])


def _line(c, u, v, a0, b0, a1, b1, w, dz=0.135):
    P = lambda a, b: (c[0] + u[0] * a + v[0] * b, c[1] + u[1] * a + v[1] * b)
    seg = LineString([P(a0, b0), P(a1, b1)]).buffer(w / 2, cap_style="flat")
    _flat(MAT_LINE, seg, dz)


exec(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "stadiums.py")).read())     # hand-measured stadiums
exec(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "campus.py")).read())       # hand-built school campuses
exec(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "fields.py")).read())       # their diamonds, courts, practice fields
exec(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "arena.py")).read())        # indoor arena bowls (The Glasshouse)
exec(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "ships.py")).read())        # museum ships (Great Lakes museum)
exec(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "ballpark.py")).read())     # hand-built ballparks
for a_ in D["areas"]:
    tg = a_["tags"]
    if tg.get("leisure") not in ("pitch", "track"): continue
    if a_["id"] in SKIP_PITCH and DONE_STADIUMS: continue
    pg = Polygon(a_["ring"]).buffer(0)
    if pg.is_empty or not area.intersects(pg) or pg.area < 50: continue
    sport = tg.get("sport", ""); surf = tg.get("surface", "")
    if tg.get("leisure") == "track":
        _flat(MAT_TRACK, pg.intersection(area), 0.125); NOGRASS.append(pg); continue
    if sport in ("basketball", "tennis") or surf in ("concrete", "asphalt"):
        _flat(MAT_COURT, pg.intersection(area), 0.125); NOGRASS.append(pg)
        c, u, v, hu, hv = _rect_frame(pg)
        for a0 in (-hu, hu): _line(c, u, v, a0, -hv, a0, hv, 0.06)
        for b0 in (-hv, hv): _line(c, u, v, -hu, b0, hu, b0, 0.06)
        _line(c, u, v, 0, -hv, 0, hv, 0.06)
        continue
    if "american_football" in sport or "soccer" in sport:
        c, u, v, hu, hv = _rect_frame(pg)
        if surf == "artificial_turf": _flat(MAT_TURF, pg.intersection(area), 0.125); NOGRASS.append(pg)
        if "american_football" in sport and hu > 40:
            L = min(hu - 1, 54.86); W = min(hv - 1, 24.4)            # 120 yd x 53.3 yd
            for b0 in (-W, W): _line(c, u, v, -L, b0, L, b0, 0.12)
            for k in range(-12, 13):                                 # goal lines, every 5 yd, end lines
                a0 = k * 4.572
                if abs(a0) <= L + 0.01: _line(c, u, v, a0, -W, a0, W, 0.1 if k % 2 else 0.12)
            for k in range(-50, 51):                                 # 1-yd hash ticks
                a0 = k * 0.9144
                if abs(a0) < 45.72 and k % 5:
                    for b0 in (-W + 0.3, -6.2, 6.2, W - 0.3): _line(c, u, v, a0, b0 - 0.3, a0, b0 + 0.3, 0.1)
            if "athletics" in " ".join(q_["tags"].get("sport", "") for q_ in D["areas"] if q_["tags"].get("leisure") == "stadium" and Polygon(q_["ring"]).buffer(0).contains(pg.centroid)):
                inner = sbox(-L - 2, -W - 3, L + 2, W + 3)
                # 400 m-style oval: straights along the field, semicircle ends, 8 lanes of 1.22 m
                R0 = W + 5.0; S = L
                def oval(R):
                    pts = [(S + R * math.cos(t), R * math.sin(t)) for t in np.linspace(-math.pi / 2, math.pi / 2, 24)]
                    pts += [(-S + R * math.cos(t), R * math.sin(t)) for t in np.linspace(math.pi / 2, 3 * math.pi / 2, 24)]
                    return Polygon([(c[0] + u[0] * a + v[0] * b, c[1] + u[1] * a + v[1] * b) for a, b in pts])
                ring_ = oval(R0 + 8 * 1.22 + 0.5).difference(oval(R0))
                _flat(MAT_TRACK, ring_.intersection(area), 0.13); NOGRASS.append(ring_)
                for k in range(1, 9):
                    lr = oval(R0 + k * 1.22).exterior.buffer(0.025)
                    _flat(MAT_LINE, lr.intersection(area), 0.135)
                # home and visitor bleachers along the straights, a press box on top of the home side
                for side, rows in ((1, 12), (-1, 6)):
                    b_in = R0 + 8 * 1.22 + 2.0
                    for rr in range(rows):
                        bb = b_in + rr * 0.75; hgt = 0.45 + rr * 0.4
                        P = lambda a, b: (c[0] + u[0] * a + v[0] * b, c[1] + u[1] * a + v[1] * b)
                        q0, q1, q2, q3 = P(-30, side * bb), P(30, side * bb), P(30, side * (bb + 0.75)), P(-30, side * (bb + 0.75))
                        zb = TZ(*c)
                        V = [(q[0], q[1], zb + hgt - 0.05) for q in (q0, q1, q2, q3)] + [(q[0], q[1], zb + hgt) for q in (q0, q1, q2, q3)]
                        SP.add(MAT_ALU, V, [[0, 3, 2, 1], [4, 5, 6, 7], [0, 1, 5, 4], [1, 2, 6, 5], [2, 3, 7, 6], [3, 0, 4, 7]])
                    if side == 1:
                        bb = b_in + rows * 0.75; zb = TZ(*c) + 0.45 + rows * 0.4
                        P = lambda a, b: (c[0] + u[0] * a + v[0] * b, c[1] + u[1] * a + v[1] * b)
                        q = [P(-8, bb), P(8, bb), P(8, bb + 3.5), P(-8, bb + 3.5)]
                        V = [(x, y, zb) for x, y in q] + [(x, y, zb + 2.8) for x, y in q]
                        SP.add(TRIM, V, [[0, 3, 2, 1], [4, 5, 6, 7], [0, 1, 5, 4], [1, 2, 6, 5], [2, 3, 7, 6], [3, 0, 4, 7]])
                        V2 = [(x, y, zb + 1.2) for x, y in q[:2]] + [(x, y, zb + 2.4) for x, y in reversed(q[:2])]
                        SP.add(PRESS_GLASS, [(x + v[0] * -0.02, y + v[1] * -0.02, z) for x, y, z in V2], [[0, 1, 2, 3]])
SP.done("sports", "ground")
exec(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "bridges.py")).read())       # hand-built bridges (Skyway ...)
exec(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "rails.py")).read())         # railways: ballast, ties, rails, crossings
exec(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "countryside.py")).read())   # farms, ponds, barns, landfills ... outside the city limits
exec(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "golf.py")).read())          # golf courses from the OSM golf tags
# landfills (OSM landuse=landfill, e.g. Hoffman Road in the city): rough meadow cap on the LiDAR mounds, no mown lawn
_lf = unary_union([Polygon(a["ring"]).buffer(0) for a in D["areas"] if a["tags"].get("landuse") == "landfill"] or [Polygon()])
_lf = _lf.intersection(rest).difference(roads.buffer(1.5))
if not _lf.is_empty:
    MAT_LANDFILL = plain_mat("landfill_cap", "grass_ground", (0.36, 0.52, 0.24), 0.95, 0.0, 4.0)
    drape("landfill", _lf, MAT_LANDFILL, "ground", dz=0.1); NOGRASS.append(_lf)
NOGRASS_U = unary_union(NOGRASS) if NOGRASS else Polygon()
rest = rest.difference(NOGRASS_U).difference(SHORE_BAND).difference(roads.buffer(1.1 if PIECE == "ring" else 0.16, join_style=2))   # lawns stop at the curb's concrete top (country roads: at the gravel shoulder)
# street level (2026-12-05): between the curb and a big building's face (shops, offices, apartment blocks: footprint over
# 400 m2) a thin strip of lawn is really paved walk, as downtown and on commercial streets
if PIECE != "ring":
    _bigf = unary_union([q for q in _BP if q.area > 400]) if _BP else Polygon()
    _pave = rest.intersection(roads.buffer(7.0)).intersection(_bigf.buffer(5.0)) if not _bigf.is_empty else Polygon()
    if not _bigf.is_empty:     # downtown core: walks run from the curb all the way to the building face
        _pave = _pave.union(rest.intersection(CORE_T).intersection(roads.buffer(9.0)).intersection(_bigf.buffer(14.0)))
    if not _pave.is_empty and _pave.area > 1:
        drape("walk_fill", _pave, MAT_SIDE, "ground", dz=0.15); rest = rest.difference(_pave)
drape("grass", rest, MAT_GRASS, "ground", dz=0.1)
exec(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "lawn3d.py")).read())   # 3D grass blades near any camera
# bridges and overpasses not built by hand (bridges.py): a deck between the road heights at its ends, with fascia,
# girders, parapets (jersey barriers on highways, parapet + rail on streets), lane paint, multi-column bents every
# ~30 m where the gap below is over 4 m (kept off the roads underneath), and abutment walls where the ends stand high

# ------------------------------------------------------------------ street life: curbs, paint, crosswalks, lamps, parked cars, props
MAT_CURB = plain_mat("curb", "concrete_pavement", (0.85, 0.83, 0.8), 0.8, 0.0, 1.0)
MAT_PAINT_Y = plain_mat("paint_yellow", "", (0.75, 0.55, 0.08), 0.7, 0.0, 1.0)
MAT_PAINT_W = plain_mat("paint_white", "", (0.6, 0.6, 0.58), 0.7, 0.0, 1.0)
MAT_POLE = plain_mat("lamp_pole", "", (0.03, 0.035, 0.04), 0.5, 0.8, 1.0)
exec(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "overpasses.py")).read())
CB = MB()
from shapely.geometry.polygon import orient as _orient
for p in (polys(roads.difference(water.buffer(2))) if PIECE != "ring" else []):   # the curb runs along the road edge (tree lawns sit behind it); country roads have none
    for ring in [(_rg := _orient(p, 1.0)).exterior] + list(_rg.interiors):   # road on the left of every ring: outward is right
        cs = list(ring.coords)
        for (ax, ay), (bx, by) in zip(cs, cs[1:]):
            L = math.hypot(bx - ax, by - ay)
            if L < 0.05: continue
            za, zb = TZ(ax, ay), TZ(bx, by)
            CB.add(MAT_CURB, [(ax, ay, za - 0.1), (bx, by, zb - 0.1), (bx, by, zb + 0.15), (ax, ay, za + 0.15)], [[0, 1, 2, 3]])

CB.done("curbs", "ground")
# the curb's 16 cm concrete top, draped like the lawns so it meets them (street level, 2026-12-05: the face alone read as
# a black line from eye level, and lawns lapped over a top built from the road's own heights)
_ct = roads.buffer(0.16, join_style=2).difference(roads).difference(water.buffer(2)).difference(side_u)
if PIECE == "ring":     # country roads: no curbs, a worn gravel shoulder instead
    _sh = roads.buffer(1.1, join_style=2).difference(roads).difference(water.buffer(2))
    if not _sh.is_empty: drape("shoulder", _sh, patchy(plain_mat("shoulder", "gravel_ground_01", (0.62, 0.58, 0.52), 1.0, 0.0, 1.5, bump=1.0), (0.75, 0.72, 0.68), (1.1, 1.05, 0.95), 0.2, 1.2), "ground", dz=0.06)
elif not _ct.is_empty: drape("curb_top", _ct, MAT_CURB, "ground", dz=0.15)


def strip(B, m, ls, off, width, dash=None, gap=None, dz=0.03):
    """a painted line offset sideways from a road centreline (dashed if dash/gap given)"""
    try:
        o = ls.parallel_offset(abs(off), "left" if off >= 0 else "right") if off else ls
    except Exception:
        return
    for line in getattr(o, "geoms", [o]):
        if line.is_empty or line.length < 1: continue
        L = line.length; d = 0.0
        while d < L:
            e = min(L, d + (dash or L))
            seg = shapely.ops.substring(line, d, e) if hasattr(shapely, "ops") else None
            seg = seg or __import__("shapely.ops", fromlist=["substring"]).substring(line, d, e)
            g = seg.buffer(width / 2, cap_style="flat").intersection(roads)
            for q in polys(g):
                for t in tris(q): B.add(m, [(x, y, TZ(x, y) + dz) for x, y in t], [[0, 1, 2]])
            d = e + (gap or L)


import shapely.ops
PB = MB()
named = []
for r in D["roads"]:
    hw = r["tags"].get("highway")
    if hw not in W_ or r["tags"].get("bridge") or r["tags"].get("layer", "0") not in ("0", ""): continue
    ls = LineString(r["pts"])
    if not ls.intersects(area): continue
    w = W_[hw]
    if hw in ("service", "living_street"): continue
    named.append((ls, w, hw))
    if r["tags"].get("oneway") == "yes":
        if w >= 12: strip(PB, MAT_PAINT_W, ls, 0, 0.12, 3.0, 9.0)
    elif hw not in ("residential", "unclassified"):       # side streets carry no centre line (real Toledo / suburbs)
        strip(PB, MAT_PAINT_Y, ls, 0.12, 0.1); strip(PB, MAT_PAINT_Y, ls, -0.12, 0.1)
        if w >= 14: strip(PB, MAT_PAINT_W, ls, w / 4, 0.12, 3.0, 9.0); strip(PB, MAT_PAINT_W, ls, -w / 4, 0.12, 3.0, 9.0)
# suburbs vs the city: painted crosswalks, curbside parking and litter follow the real pattern (owner, 2026-12-02:
# "look like real life as close as we can"): marked crosswalks only where an arterial meets another through street,
# fewer cars at the curb and far less litter outside the Toledo city limits
from shapely.geometry import shape as _shape
_LIM = prep(_shape(json.load(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "source_data", "toledo_city_limits.geojson")))))
def in_city(x, y): return _LIM.contains(Point(x, y))
ART = ("primary", "secondary", "trunk", "primary_link", "secondary_link")
# crosswalks: ladder stripes across the approaches of intersections of an arterial with another through street
xs = set(); XP = []
for i, (a, wa, _) in enumerate(named):
    for b, wb_, _ in named[i + 1:]:
        if not a.intersects(b): continue
        _ha = [h_ for l_, w_, h_ in named if l_ is a][0]; _hb = [h_ for l_, w_, h_ in named if l_ is b][0]
        if not (_ha in ART or _hb in ART or (_ha == "tertiary" and _hb == "tertiary") or sbox(-150, -520, 520, 470).intersects(a.intersection(b))): continue
        for pt in getattr(a.intersection(b), "geoms", [a.intersection(b)]):
            if pt.geom_type != "Point": continue
            k = (round(pt.x / 6), round(pt.y / 6))
            if k in xs: continue
            xs.add(k); XP.append((pt, a, wa, b, wb_))
            for ls, w, wo in ((a, wa, wb_), (b, wb_, wa)):
                d0 = ls.project(pt)
                for sgn in (-1, 1):
                    d = d0 + sgn * (wo / 2 + 2.2)
                    if d < 0 or d > ls.length: continue
                    c = ls.interpolate(d); c2 = ls.interpolate(min(ls.length, d + 0.5)) if sgn > 0 else ls.interpolate(max(0, d - 0.5))
                    dx, dy = c2.x - c.x, c2.y - c.y; n = math.hypot(dx, dy) or 1; dx, dy = dx / n, dy / n
                    nx, ny = -dy, dx
                    k2 = int(w / 1.2)
                    for j in range(k2):
                        o = -w / 2 + 0.6 + j * 1.2
                        cx, cy = c.x + nx * o, c.y + ny * o
                        V = [(cx + nx * s1 + dx * s2, cy + ny * s1 + dy * s2) for s1, s2 in ((-0.3, -1.5), (0.3, -1.5), (0.3, 1.5), (-0.3, 1.5))]
                        PB.add(MAT_PAINT_W, [(x, y, TZ(x, y) + 0.035) for x, y in V], [[0, 1, 2, 3]])
PB.done("road_paint", "ground")
print("intersections", len(xs))

# lamp: black steel pole, curved arm, LED head (downtown Toledo style), one collection instanced along the curbs
lc = bpy.data.collections.new("src_lamp")


def prim(kind, loc, scale, m, rot=(0, 0, 0)):
    if kind == "cyl": bpy.ops.mesh.primitive_cylinder_add(vertices=10, location=loc, rotation=rot)
    else: bpy.ops.mesh.primitive_cube_add(location=loc, rotation=rot)
    o = bpy.context.active_object; o.scale = scale; o.data.materials.append(m)
    for uc in list(o.users_collection): uc.objects.unlink(o)
    lc.objects.link(o); return o


MAT_LED = bpy.data.materials.new("led"); MAT_LED.use_nodes = True
MAT_LED.node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value = (0.9, 0.9, 0.85, 1)
prim("cyl", (0, 0, 4.5), (0.09, 0.09, 4.5), MAT_POLE)
prim("cyl", (0, 0, 0.4), (0.16, 0.16, 0.4), MAT_POLE)
prim("cyl", (0.9, 0, 8.85), (0.045, 0.045, 0.95), MAT_POLE, (0, math.radians(80), 0))
prim("cube", (1.85, 0, 8.95), (0.38, 0.17, 0.06), MAT_POLE)
prim("cube", (1.85, 0, 8.88), (0.3, 0.12, 0.012), MAT_LED)
# parked cars: the fleet models, nose-to-tail along the kerb of through streets
fleet = []
PAINTS = [(0.24, (0.8, 0.8, 0.78)), (0.2, (0.015, 0.015, 0.017)), (0.17, (0.18, 0.19, 0.2)), (0.14, (0.5, 0.51, 0.52)),
          (0.1, (0.025, 0.06, 0.18)), (0.08, (0.35, 0.02, 0.02)), (0.04, (0.05, 0.12, 0.06)), (0.03, (0.36, 0.3, 0.22))]
PM = {}


def paint_mat(rgb):
    if rgb not in PM:
        m = bpy.data.materials.new("carpaint"); m.use_nodes = True; b = m.node_tree.nodes["Principled BSDF"]
        b.inputs["Base Color"].default_value = (*rgb, 1); b.inputs["Roughness"].default_value = 0.35
        b.inputs["Metallic"].default_value = 0.35; b.inputs["Coat Weight"].default_value = 1.0; b.inputs["Coat Roughness"].default_value = 0.05
        PM[rgb] = m
    return PM[rgb]


# the photocar fleet (owner 2026-12-08): map versions from map_cars.py in WORK/photoreal/lib, linked; each parked copy
# picks its own paint and dirt (Object Info Random), so no paint copies. A stable weighted set of 24 models per build
# (all 99 at once ran a dense cell out of 8 GB). GC_OLD_FLEET=1 (or no fleet_map.json) keeps the old glbs below.
_FM = os.path.join(WORK, "photoreal", "lib", "fleet_map.json")
if os.path.exists(_FM) and not os.environ.get("GC_OLD_FLEET"):
    import random as _r, zlib as _z
    _meta = json.load(open(_FM)); _rng = _r.Random(_z.crc32(("set" + os.path.basename(os.path.dirname(AREA))).encode())); _pool = dict(_meta); _set = {}
    for _m in [q for q in _meta if q.startswith("overmark")][:4]: _set[_m] = _meta[_m]
    while len(_set) < 24 and _pool:
        _m = _rng.choices(list(_pool), weights=[max(v["share"], 1e-4) for v in _pool.values()])[0]; _set[_m] = _pool.pop(_m)
    for _m, _v in _set.items():
        _n = "src_fleet_" + _m
        with bpy.data.libraries.load(os.path.join(WORK, "photoreal", "lib", _n + ".blend"), link=True) as (_s, _d): _d.collections = [_n]
        fleet.append((_d.collections[0], 0.0, _v["L"], max(_v["share"], 1e-4)))
for f in (sorted(os.listdir(os.path.join(REPO, "assets", "models", "fleet"))) if not fleet else []):
    if not f.endswith(".glb"): continue
    before = set(bpy.data.objects)
    bpy.ops.import_scene.gltf(filepath=os.path.join(REPO, "assets", "models", "fleet", f))
    new = [o for o in bpy.data.objects if o not in before]
    c = bpy.data.collections.new("src_" + f[:-4])
    for o in new:
        for uc in list(o.users_collection): uc.objects.unlink(o)
        c.objects.link(o)
    pts = [o.matrix_world @ Vector(q) for o in new if o.type == "MESH" for q in o.bound_box]
    ex, ey = max(p.x for p in pts) - min(p.x for p in pts), max(p.y for p in pts) - min(p.y for p in pts)
    # the game tints "paint" per car; here each model gets copies in real-world colour shares (white/black/grey/silver lead)
    for pr, rgb in PAINTS:
        cc = bpy.data.collections.new(c.name + "_%d" % len(fleet))
        for o in c.objects:
            o2 = o.copy()                  # shares the mesh; the paint is swapped per object (object-linked slot)
            if o.type == "MESH":
                for i, ms in enumerate(o.data.materials):
                    if ms and ms.name.split(".")[0] == "paint":
                        o2.material_slots[i].link = "OBJECT"; o2.material_slots[i].material = paint_mat(rgb)
            cc.objects.link(o2)
        for o2 in cc.objects:          # keep the parent links inside the copy
            if o2.parent is not None and o2.parent.name in c.objects:
                pass
        fleet.append((cc, 0.0 if ex > ey else math.pi / 2, max(ex, ey), pr))
nl = ncar = 0
from shapely.prepared import prep
from shapely.strtree import STRtree
ROADS_P = prep(roads.buffer(0.5)); FOOT_P = prep(foot); WATER_P = prep(water); SIDE_P = prep(side_u.buffer(0.05))
# the business core: decorative black acorn lanterns, parking meters (owner 2026-11-28: "streetlights, trash cans, fire
# hydrants, parking meters, accurate bus stops, trees")
CORE = sbox(-150, -520, 520, 470)
CORE_P = prep(CORE)
ASSET = os.path.join(WORK, "photoreal", "assets", "model")


def src_coll(name):
    c = bpy.data.collections.new("src_" + name); return c


def into(c, o):
    for uc in list(o.users_collection): uc.objects.unlink(o)
    c.objects.link(o); return o


def p2(c, kind, loc, scale, m, rot=(0, 0, 0), verts=12):
    if kind == "cyl": bpy.ops.mesh.primitive_cylinder_add(vertices=verts, location=loc, rotation=rot)
    elif kind == "cone": bpy.ops.mesh.primitive_cone_add(vertices=verts, location=loc, rotation=rot)
    elif kind == "sph": bpy.ops.mesh.primitive_uv_sphere_add(segments=16, ring_count=8, location=loc, rotation=rot)
    else: bpy.ops.mesh.primitive_cube_add(location=loc, rotation=rot)
    o = bpy.context.active_object; o.scale = scale; o.data.materials.append(m)
    bpy.ops.object.shade_smooth() if kind in ("cyl", "sph", "cone") else None
    return into(c, o)


def gltf_coll(name, fit=None):
    """a Poly Haven model as a source collection; fit = target height (m) to rescale to"""
    before = set(bpy.data.objects)
    bpy.ops.import_scene.gltf(filepath=os.path.join(ASSET, name, name + ".gltf"))
    new = [o for o in bpy.data.objects if o not in before]
    c = src_coll(name)
    for o in new: into(c, o)
    zs = [(o.matrix_world @ Vector(q)).z for o in new if o.type == "MESH" for q in o.bound_box]
    h = (max(zs) - min(zs)) if zs else 1.0
    if fit:
        for o in new:
            if o.parent is None: o.scale = tuple(v * fit / h for v in o.scale)
        h = fit
    return c, h


MAT_IRON = plain_mat("cast_iron", "", (0.012, 0.013, 0.014), 0.45, 0.7, 1.0)
MAT_GALV = plain_mat("galvanized", "", (0.5, 0.52, 0.53), 0.4, 0.9, 1.0)
MAT_GLOBE = bpy.data.materials.new("globe"); MAT_GLOBE.use_nodes = True
_g = MAT_GLOBE.node_tree.nodes["Principled BSDF"]; _g.inputs["Base Color"].default_value = (0.92, 0.9, 0.84, 1)
_g.inputs["Roughness"].default_value = 0.25; _g.inputs["Transmission Weight"].default_value = 0.6
MAT_METER = plain_mat("meter_head", "", (0.07, 0.075, 0.08), 0.35, 0.6, 1.0)
MAT_SCREEN = plain_mat("meter_glass", "", (0.15, 0.2, 0.18), 0.05, 0.0, 1.0)
MAT_GRATE = plain_mat("tree_grate", "", (0.02, 0.02, 0.02), 0.6, 0.8, 1.0)
MAT_SHELTER_GLASS = glass("shelter_glass", (0.25, 0.28, 0.28), 0.08)

# acorn lantern (black fluted post, round glass lantern, finial) for the core streets
acorn = src_coll("acorn")
p2(acorn, "cyl", (0, 0, 0.45), (0.2, 0.2, 0.45), MAT_IRON, verts=16)
p2(acorn, "cyl", (0, 0, 2.3), (0.075, 0.075, 1.5), MAT_IRON, verts=16)
p2(acorn, "cyl", (0, 0, 3.85), (0.14, 0.14, 0.06), MAT_IRON, verts=16)
p2(acorn, "sph", (0, 0, 4.25), (0.24, 0.24, 0.36), MAT_GLOBE)
p2(acorn, "cone", (0, 0, 4.66), (0.2, 0.2, 0.12), MAT_IRON, verts=16)
p2(acorn, "sph", (0, 0, 4.82), (0.04, 0.04, 0.06), MAT_IRON)
# single-space parking meter (grey head with display, coin slot, on a 1 m post)
meter = src_coll("meter")
p2(meter, "cyl", (0, 0, 0.55), (0.035, 0.035, 0.55), MAT_GALV, verts=8)
p2(meter, "cube", (0, 0, 1.25), (0.11, 0.08, 0.17), MAT_METER)
p2(meter, "cube", (0, -0.081, 1.3), (0.07, 0.002, 0.06), MAT_SCREEN)
p2(meter, "sph", (0, 0, 1.43), (0.11, 0.08, 0.05), MAT_METER)
# tree grate (square cast iron)
grate = src_coll("grate")
p2(grate, "cube", (0, 0, 0.01), (0.75, 0.75, 0.012), MAT_GRATE)

# FARTA bus stop sign (in-game name for the real transit authority, owner 2026-11-28): sign face drawn here
from PIL import Image, ImageDraw, ImageFont
SIGN = os.path.join(WORK, "photoreal", "assets", "signs"); os.makedirs(SIGN, exist_ok=True)
sp = os.path.join(SIGN, "farta_stop.png")
if not os.path.exists(sp):
    im = Image.new("RGB", (300, 400), (16, 58, 140)); dr = ImageDraw.Draw(im)
    try:
        fb = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", 74)
        fs = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", 34)
    except Exception:
        fb = fs = ImageFont.load_default()
    dr.rectangle([0, 0, 300, 120], fill=(245, 245, 240)); dr.text((150, 62), "FARTA", font=fb, fill=(16, 58, 140), anchor="mm")
    dr.rounded_rectangle([90, 150, 210, 250], 14, fill=(245, 245, 240))              # bus pictogram
    dr.rectangle([106, 166, 194, 204], fill=(16, 58, 140)); dr.ellipse([108, 232, 130, 254], fill=(16, 58, 140)); dr.ellipse([170, 232, 192, 254], fill=(16, 58, 140))
    dr.text((150, 300), "BUS STOP", font=fs, fill=(245, 245, 240), anchor="mm")
    dr.text((150, 352), "FARTA.ORG", font=fs, fill=(250, 200, 40), anchor="mm")
    im.save(sp)
MAT_SIGN = bpy.data.materials.new("farta_sign"); MAT_SIGN.use_nodes = True
_t = MAT_SIGN.node_tree.nodes.new("ShaderNodeTexImage"); _t.image = img(sp)
MAT_SIGN.node_tree.links.new(_t.outputs["Color"], MAT_SIGN.node_tree.nodes["Principled BSDF"].inputs["Base Color"])
MAT_SIGN.node_tree.nodes["Principled BSDF"].inputs["Roughness"].default_value = 0.4


def sign_face(c, x, y, z, w, h, mtl, flip=False):
    """a vertical textured quad in the x-z plane (facing -y, or +y when flip)"""
    yy = y - 0.006 if not flip else y + 0.006
    V = [(x - w / 2, yy, z - h / 2), (x + w / 2, yy, z - h / 2), (x + w / 2, yy, z + h / 2), (x - w / 2, yy, z + h / 2)]
    me = bpy.data.meshes.new("sign"); me.from_pydata(V, [], [[0, 1, 2, 3] if not flip else [1, 0, 3, 2]]); me.update()
    uv = me.uv_layers.new(name="UVMap")
    for li, q in zip(me.polygons[0].loop_indices, ([(0, 0), (1, 0), (1, 1), (0, 1)] if not flip else [(0, 0), (1, 0), (1, 1), (0, 1)])):
        uv.data[li].uv = q
    me.materials.append(mtl); o = bpy.data.objects.new("sign", me); c.objects.link(o); return o


stop_sign = src_coll("farta_sign")
p2(stop_sign, "cyl", (0, 0, 1.6), (0.035, 0.035, 1.6), MAT_GALV, verts=8)
p2(stop_sign, "cube", (0, 0, 2.6), (0.23, 0.005, 0.3), MAT_GALV)
sign_face(stop_sign, 0, 0, 2.6, 0.45, 0.6, MAT_SIGN); sign_face(stop_sign, 0, 0, 2.6, 0.45, 0.6, MAT_SIGN, flip=True)
bench_c, _ = gltf_coll("painted_wooden_bench")
can_c, _ = gltf_coll("metal_trash_can", fit=0.95)
hyd_c, _ = gltf_coll("fire_hydrant", fit=0.8)
box_c, _ = gltf_coll("utility_box_01", fit=1.3)
# FARTA shelter: dark steel frame, glass back and side panels, flat roof, bench inside, route map panel
shelter = src_coll("farta_shelter")
for sx in (-1.9, 1.9):
    for sy in (-0.7, 0.7): p2(shelter, "cube", (sx, sy, 1.2), (0.05, 0.05, 1.2), MAT_IRON)
p2(shelter, "cube", (0, 0, 2.45), (2.05, 0.85, 0.06), MAT_IRON)
p2(shelter, "cube", (0, 0.7, 1.25), (1.85, 0.01, 1.0), MAT_SHELTER_GLASS)
for sx in (-1.9, 1.9): p2(shelter, "cube", (sx, 0.1, 1.25), (0.01, 0.55, 1.0), MAT_SHELTER_GLASS)
sign_face(shelter, 1.4, 0.69, 1.3, 0.8, 1.06, MAT_SIGN)
for o in list(bench_c.objects):
    o2 = o.copy(); shelter.objects.link(o2)
    if o2.parent is None: o2.location = (o.location.x - 0.4, o.location.y + 0.35, o.location.z)


def put(c, x, y, rot, name, col="street", s=1.0, z=None):
    e = bpy.data.objects.new(name, None); e.instance_type = "COLLECTION"; e.instance_collection = c
    e.location = (x, y, TZ(x, y) + 0.15 if z is None else z); e.rotation_euler = (0, 0, rot); e.scale = (s, s, s)
    coll(col).objects.link(e); return e


def on_walk(x, y):
    q = Point(x, y)
    return SIDE_P.contains(q) and not FOOT_P.contains(q) and not ROADS_P.contains(q)


exec(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "trains.py")).read())        # parked freight cars on the tracks
exec(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "bizsigns.py")).read())      # business signs (owner's sign names)
# campus path furniture queued by campus.py ("props"): low park lamps, benches, bins along paved walks
if globals().get("CAMPUS_PROPS"):
    park_lamp = src_coll("park_lamp")
    p2(park_lamp, "cyl", (0, 0, 0.25), (0.1, 0.1, 0.25), MAT_POLE, verts=8)
    p2(park_lamp, "cyl", (0, 0, 2.0), (0.05, 0.05, 1.8), MAT_POLE, verts=8)
    p2(park_lamp, "cube", (0, 0, 3.95), (0.15, 0.15, 0.2), MAT_LED)
    p2(park_lamp, "cube", (0, 0, 4.2), (0.22, 0.22, 0.04), MAT_POLE)
    print("campus props", len(CAMPUS_PROPS))
    FL_OM = [q for q in fleet if "overmark" in q[0].name] or fleet
    for kind, x, y, rot in CAMPUS_PROPS:
        if kind in ("overmark", "fleet"):                  # lot cars: the Overmark model for plant output, the weighted fleet for staff lots
            c, rot0, L, _ = rng.choice(FL_OM) if kind == "overmark" else rng.choices(fleet, weights=[q[3] for q in fleet])[0]
            e = bpy.data.objects.new("lotcar", None); e.instance_type = "COLLECTION"; e.instance_collection = c
            e.location = (x, y, TZ(x, y)); e.rotation_euler = (0, 0, rot - rot0); coll("cars").objects.link(e)
        else: put({"lamp": park_lamp, "bench": bench_c, "can": can_c, "streetlamp": lc}[kind], x, y, rot, "cp_" + kind)


# bus stop zones: no parking and no meters within 15 m of a stop (the bus pulls in there)
STOPS = json.load(open(os.path.join(WORK, "photoreal", "transit_stops.json")))
STOP_Z = prep(unary_union([Point(*st["p"]).buffer(15) for st in STOPS if X0 - 20 <= st["p"][0] <= X1 + 20 and Y0 - 20 <= st["p"][1] <= Y1 + 20] or [Polygon()]))
# lamps at the kerb: acorns every 24 m in the core, cobra heads every 36 m elsewhere (arms reach over the road)
nmeter = 0
# outside the core: wooden utility poles (one side of the street, ~38 m apart) carrying the wires and a cobra head
MAT_WOOD = plain_mat("pole_wood", "", (0.2, 0.15, 0.1), 0.9, 0.0, 1.0)
dirt(MAT_WOOD, 3.0, 0.4, 0.7, 0.6, (0.09, 0.08, 0.07), stretch=(10, 10, 0.3)) if "dirt" in globals() else None
wpole = src_coll("wood_pole" if PIECE != "ring" else "wood_pole_bare")   # country roads: the same poles with no street light
p2(wpole, "cyl", (0, 0, 5.4), (0.14, 0.14, 5.4), MAT_WOOD, verts=10)
p2(wpole, "cube", (0, 0, 10.0), (0.05, 1.1, 0.05), MAT_WOOD)                 # crossarm
for yy in (-0.95, 0.0, 0.95): p2(wpole, "cyl", (0, yy, 10.12), (0.04, 0.04, 0.08), MAT_GALV, verts=6)   # insulators
p2(wpole, "cyl", (0.35, 0.3, 8.6), (0.3, 0.3, 0.45), MAT_GALV, verts=10)    # pole-top transformer can (some poles)
if PIECE != "ring":
    p2(wpole, "cyl", (0.9, 0, 7.9), (0.04, 0.04, 0.95), MAT_POLE, (0, math.radians(80), 0))
    p2(wpole, "cube", (1.85, 0, 8.0), (0.38, 0.17, 0.06), MAT_POLE)
    p2(wpole, "cube", (1.85, 0, 7.93), (0.3, 0.12, 0.012), MAT_LED)
WIRES = []
for ls, w, hw in named:
    res_side = 1 if shash((round(ls.coords[0][0]), round(ls.coords[0][1]))) % 2 else -1     # poles on one side only
    for sgn in (-1, 1):
        res_off = w / 2 + (1.3 if hw in ("residential", "unclassified", "tertiary") else 1.0)
        try: kerb = ls.parallel_offset(res_off, "left" if sgn > 0 else "right")
        except Exception: continue
        for line in getattr(kerb, "geoms", [kerb]):
            d = rng.uniform(4, 14); prev = None
            while d < line.length:
                pt = line.interpolate(d)
                core = CORE_P.contains(pt)
                okg = Point(pt).within(area) and not FOOT_P.contains(Point(pt)) and not ROADS_P.contains(Point(pt)) and not WATER_P.contains(Point(pt))
                if okg and (core or sgn == res_side) and clear_of_cams(pt.x, pt.y, 3.0):
                    tow = ls.interpolate(ls.project(pt)); rot = math.atan2(tow.y - pt.y, tow.x - pt.x)
                    if core: put(acorn, pt.x, pt.y, rot, "lamp")
                    else:
                        put(wpole, pt.x, pt.y, rot, "utility_pole", z=TZ(pt.x, pt.y))
                        if prev is not None and math.hypot(pt.x - prev[0], pt.y - prev[1]) < 60:
                            WIRES.append((prev, (pt.x, pt.y, TZ(pt.x, pt.y)), rot))
                        prev = (pt.x, pt.y, TZ(pt.x, pt.y))
                    nl += 1
                elif not okg: prev = None
                d += 24 if core else 38
# sagging wires between neighbouring poles (three conductors on the crossarm)
if WIRES:
    cu = bpy.data.curves.new("wires", "CURVE"); cu.dimensions = "3D"; cu.bevel_depth = 0.008; cu.bevel_resolution = 0
    for (ax, ay, az), (bx, by, bz), rot in WIRES:
        ox, oy = -math.sin(rot), math.cos(rot)      # crossarm axis (pole local y)
        for k, yy in enumerate((-0.95, 0.0, 0.95)):
            sp = cu.splines.new("POLY"); sp.points.add(4)
            for j in range(5):
                f = j / 4; sag = 4 * f * (1 - f) * (0.55 + 0.05 * k)
                x = ax + (bx - ax) * f + ox * yy; y = ay + (by - ay) * f + oy * yy; z = az + (bz - az) * f + 10.2 - sag
                sp.points[j].co = (x, y, z, 1)
    wo = bpy.data.objects.new("wires", cu); wo.data.materials.append(MAT_POLE); coll("street").objects.link(wo)
print("wire spans", len(WIRES))
NEAR_HOMES = prep(foot.buffer(60)) if not foot.is_empty else None   # no curbside parking on open country roads
NEAR_FRONT = prep(foot.buffer(28)) if not foot.is_empty else None   # arterials: only where buildings front the street (2026-12-02:
                                                                  # cars were parked along wooded stretches of Suder Ave)
for ls, w, hw in named:
    for sgn in (-1, 1):
        # meters: one per parking space on core streets, at the kerb
        if CORE.intersects(ls) and hw not in ("motorway", "trunk", "motorway_link", "trunk_link"):
            try: kerb = ls.parallel_offset(w / 2 + 0.7, "left" if sgn > 0 else "right")
            except Exception: kerb = None
            for line in getattr(kerb, "geoms", [kerb]) if kerb is not None else []:
                d = rng.uniform(6, 10)
                while d < line.length:
                    pt = line.interpolate(d)
                    if CORE_P.contains(pt) and on_walk(pt.x, pt.y) and not STOP_Z.contains(pt):
                        tow = ls.interpolate(ls.project(pt))
                        put(meter, pt.x, pt.y, math.atan2(tow.y - pt.y, tow.x - pt.x) - math.pi / 2, "meter", s=0.8); nmeter += 1
                    d += 6.8
        if hw in ("motorway", "trunk", "motorway_link", "trunk_link"): continue
        if hw in ("primary", "primary_link") and not CORE_T.contains(ls.centroid) and not shopfront_street(ls, w): continue   # no parking on arterials
        try: lane = ls.parallel_offset(w / 2 - 1.2, "left" if sgn > 0 else "right")
        except Exception: continue
        for line in getattr(lane, "geoms", [lane]):
            d = rng.uniform(4, 12)
            while d < line.length:
                pt = line.interpolate(d)
                busy = any(Point(pt).distance(o) < (wo / 2 + 9) for o, wo, _ in named if o is not ls and o.distance(pt) < 40)
                if rng.random() < (0.55 if (hw not in ('residential', 'unclassified') or CORE_P.contains(pt)) else (0.3 if in_city(pt.x, pt.y) else 0.08)) and not busy and NEAR_HOMES is not None and NEAR_HOMES.contains(pt) and (hw in ('residential', 'unclassified') or CORE_P.contains(pt) or NEAR_FRONT.contains(pt)) and clear_of_cams(pt.x, pt.y, 6.0) and not STOP_Z.contains(pt) and Point(pt).within(roads) and not Point(pt).within(water):
                    c, rot0, L, _ = rng.choices(fleet, weights=[q[3] for q in fleet])[0]
                    q = line.interpolate(min(line.length, d + 1)); ang = math.atan2(q.y - pt.y, q.x - pt.x)
                    e = bpy.data.objects.new("car", None); e.instance_type = "COLLECTION"; e.instance_collection = c
                    e.location = (pt.x, pt.y, TZ(pt.x, pt.y)); e.rotation_euler = (0, 0, ang - rot0)
                    coll("cars").objects.link(e); ncar += 1
                d += 6.8
print("lamps", nl, "meters", nmeter, "parked cars", ncar)

# corners of every intersection: litter bins, hydrants (real OSM ones first), signal / utility cabinets
LAT0, LON0, R = 41.6528, -83.5379, 6378137.0
CL = math.cos(math.radians(LAT0))
osm_h = []
ptsf = os.path.join(WORK, "photoreal", "dt_points.json")
if os.path.exists(ptsf):
    for e in json.load(open(ptsf))["elements"]:
        if e.get("tags", {}).get("emergency") == "fire_hydrant":
            osm_h.append(((e["lon"] - LON0) * math.pi / 180 * R * CL, (e["lat"] - LAT0) * math.pi / 180 * R))
nh = ncan = 0
for x, y in osm_h:
    if X0 <= x <= X1 and Y0 <= y <= Y1: put(hyd_c, x, y, rng.uniform(0, 6.28), "hydrant"); nh += 1
for pt, a, wa, b, wb_ in XP:
    da = a.interpolate(min(a.length, a.project(pt) + 1)); dax, day = da.x - pt.x, da.y - pt.y; n = math.hypot(dax, day) or 1; dax, day = dax / n, day / n
    db = b.interpolate(min(b.length, b.project(pt) + 1)); dbx, dby = db.x - pt.x, db.y - pt.y; n = math.hypot(dbx, dby) or 1; dbx, dby = dbx / n, dby / n
    corners = []
    for sa in (-1, 1):
        for sb in (-1, 1):
            cx = pt.x + sa * dax * (wb_ / 2 + 1.6) + sb * dbx * (wa / 2 + 1.6)
            cy = pt.y + sa * day * (wb_ / 2 + 1.6) + sb * dby * (wa / 2 + 1.6)
            if on_walk(cx, cy): corners.append((cx, cy))
    rng.shuffle(corners)
    for i, (cx, cy) in enumerate(corners):
        if (i < 2 and CORE_P.contains(Point(cx, cy)) or i < 1) and not STOP_Z.contains(Point(cx, cy)):
            put(can_c, cx, cy, rng.uniform(0, 6.28), "litter_bin"); ncan += 1
        elif i == 2 and not any(math.hypot(cx - hx, cy - hy) < 70 for hx, hy in osm_h):
            put(hyd_c, cx, cy, rng.uniform(0, 6.28), "hydrant"); nh += 1
        elif i == 3 and rng.random() < 0.5:
            put(box_c, cx, cy, math.atan2(pt.y - cy, pt.x - cx), "signal_cabinet")
print("hydrants", nh, "litter bins", ncan)

# FARTA stops at their real positions (public GTFS feed, tools/photoreal/fetch_transit.py): sign at the kerb, a shelter
# at the downtown hub and on the busy core streets, bench, bin
road_lines = [n_[0] for n_ in named]; RT = STRtree(road_lines)
nst = nsh = 0
for st in STOPS:
    x, y = st["p"]
    if not (X0 <= x <= X1 and Y0 <= y <= Y1): continue
    i = RT.nearest(Point(x, y)); ls, w, hw = named[int(i)]
    t = ls.interpolate(ls.project(Point(x, y)))
    nx, ny = x - t.x, y - t.y; n = math.hypot(nx, ny)
    if n < 0.01: continue
    nx, ny = nx / n, ny / n
    face = math.atan2(-ny, -nx)          # the sign / shelter opening looks at the road
    sx, sy = t.x + nx * (w / 2 + 0.6), t.y + ny * (w / 2 + 0.6)
    put(stop_sign, sx, sy, face - math.pi / 2, "farta_stop"); nst += 1
    big = st["name"].upper().startswith("HUB") or (CORE_P.contains(Point(x, y)) and shash(st["id"]) % 3 == 0)
    hx, hy = t.x + nx * (w / 2 + 2.4), t.y + ny * (w / 2 + 2.4)
    if big and on_walk(hx, hy):
        put(shelter, hx, hy, face + math.pi / 2, "farta_shelter"); nsh += 1
    else:
        bx, by = sx + nx * 1.2 + ny * 1.8, sy + ny * 1.2 - nx * 1.8
        if on_walk(bx, by): put(bench_c, bx, by, face + math.pi / 2, "bench")
    cx, cy = sx - ny * 2.5, sy + nx * 2.5
    if on_walk(cx, cy): put(can_c, cx, cy, rng.uniform(0, 6.28), "litter_bin")
print("FARTA stops", nst, "shelters", nsh)

# trees: LiDAR positions, heights and crown widths. Ohio mix (owner: "make everything photo real"): procedural maples,
# oaks and elms / ashes, spruces and white pines for the yard and windbreak conifers (narrow tall crowns), all grown
# in broadleaf.py; Poly Haven tree_small_02 for some small trees; sidewalk trees get a cast-iron grate
TT = json.load(open(os.path.join(WORK, "lidar", "trees.json")))["trees"]
TT = TT + [(t[0], t[1], t[2], t[2] * 0.8) for t in globals().get("CS_TREES", [])]   # countryside tree lines, woodlots, yards
TT = [t for t in TT if PIECE == "full" or _CP.contains(Point(t[0], t[1]))]          # condensed map: kept land only
exec(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "broadleaf.py")).read())     # BROADLEAF variants
small_tree = gltf_coll("tree_small_02") if os.path.exists(os.path.join(ASSET, "tree_small_02", "tree_small_02.gltf")) else None
conifers = [(c_, th_) for c_, th_, k_ in CONIFERS]       # procedural spruces and white pines (Poly Haven's are 7-17 M tris)
BL_KIND = {}
for c_, th_, wr_, k_ in BROADLEAF: BL_KIND.setdefault(k_, []).append((c_, th_, wr_))


def pick_tree(x, y, h, d):
    """(collection, model height, xy stretch) for a LiDAR crown"""
    r = shash((round(x), round(y))) % 100; r2 = shash((round(y), round(x), 7)) % 100
    ratio = d / max(h, 0.1)
    if conifers and (r < 8 or (h > 7 and ratio < 0.5 and r < 45)):
        c_, th_ = conifers[r2 % len(conifers)]; return c_, th_, 1.0
    if small_tree and h < 5.5 and r < 50: return small_tree[0], small_tree[1], 1.0
    kind = "maple" if r2 < 45 else "oak" if r2 < 70 else "elm"
    if kind == "oak" and h < 6: kind = "maple"
    c_, th_, wr_ = min(BL_KIND[kind], key=lambda v: abs(v[2] - ratio) + 0.02 * ((r + v[1] * 10) % 3))
    return c_, th_, max(0.8, min(1.25, ratio / wr_)) if d > 0 else 1.0


nt = ng = 0
for x, y, h, d in TT:
    if not (X0 <= x <= X1 and Y0 <= y <= Y1): continue
    if FOOT_P.contains(Point(x, y)) or WATER_P.contains(Point(x, y)) or ROADS_P.contains(Point(x, y)): continue
    if globals().get("CS_FOOT_P") and CS_FOOT_P.contains(Point(x, y)): continue
    if any(sf_.contains(Point(x, y)) for sf_ in STADIUM_FOOT): continue          # LiDAR "trees" on stands / light towers
    c, th, sw = pick_tree(x, y, h, d)
    s = max(0.35, min(2.8, h / th))
    if not clear_of_cams(x, y, 3.5): continue
    e_ = put(c, x, y, rng.uniform(0, 6.28), "tree", col="trees", s=s, z=TZ(x, y) + 0.05); e_.scale = (s * sw, s * sw, s); nt += 1
    if SIDE_P.contains(Point(x, y)):
        put(grate, x, y, math.atan2(*reversed((1, 0))), "grate", col="street", z=TZ(x, y) + 0.16); ng += 1
print("trees", nt, "grates", ng)

# ------------------------------------------------------------------ dirt pass (owner: "make it dirtier")
sys.path.insert(0, os.path.dirname(__file__))


def dirt(mtl, scale, lo, hi, amount, tint, zmask=None, stretch=None):
    nt_ = mtl.node_tree; N, Lk = nt_.nodes, nt_.links; b = N["Principled BSDF"]
    if not b.inputs["Base Color"].links: return
    src_ = b.inputs["Base Color"].links[0].from_socket
    geo = N.new("ShaderNodeNewGeometry"); nz = N.new("ShaderNodeTexNoise"); nz.inputs["Scale"].default_value = scale; nz.inputs["Detail"].default_value = 8
    if stretch:
        mp = N.new("ShaderNodeMapping"); mp.inputs["Scale"].default_value = stretch; Lk.new(geo.outputs["Position"], mp.inputs["Vector"]); Lk.new(mp.outputs["Vector"], nz.inputs["Vector"])
    else:
        Lk.new(geo.outputs["Position"], nz.inputs["Vector"])
    mr = N.new("ShaderNodeMapRange"); mr.inputs["From Min"].default_value = lo; mr.inputs["From Max"].default_value = hi
    Lk.new(nz.outputs["Fac"], mr.inputs["Value"])
    am = N.new("ShaderNodeMath"); am.operation = "MULTIPLY"; am.inputs[1].default_value = amount; Lk.new(mr.outputs["Result"], am.inputs[0])
    mx = N.new("ShaderNodeMix"); mx.data_type = "RGBA"; Lk.new(am.outputs[0], mx.inputs["Factor"])
    Lk.new(src_, mx.inputs["A"]); mx.inputs["B"].default_value = (*tint, 1); Lk.new(mx.outputs["Result"], b.inputs["Base Color"])


for mm in list(FAC.values()) + [M[k] for k in M if not k.startswith("glass")] + list(HWALL.values()):
    dirt(mm, 1.0, 0.5, 0.68, 0.4, (0.17, 0.14, 0.11), stretch=(12, 12, 0.25))      # rain streaks
    dirt(mm, 0.6, 0.4, 0.7, 0.45, (0.2, 0.17, 0.14))                                  # soot, blotches
for mm, s, a, t in ((MAT_ASPH, 0.7, 0.85, (0.015, 0.015, 0.015)), (MAT_SIDE, 1.0, 0.7, (0.07, 0.065, 0.06)),
                    (MAT_LOT, 0.7, 0.85, (0.02, 0.02, 0.02)), (MAT_PLAZA, 0.8, 0.6, (0.1, 0.09, 0.08))):
    dirt(mm, s, 0.55, 0.66, a, t)                                                    # oil, gum, stains
dirt(MAT_PAINT_W, 0.9, 0.4, 0.7, 0.75, (0.12, 0.12, 0.11)); dirt(MAT_PAINT_Y, 0.9, 0.45, 0.7, 0.6, (0.12, 0.11, 0.09))
for mm in list(HTRIM.values()) + list(HROOF.values()): dirt(mm, 1.5, 0.5, 0.7, 0.4, (0.16, 0.14, 0.12))
dirt(MAT_GRASS, 0.09, 0.57, 0.7, 0.45, (0.16, 0.13, 0.08))                             # worn patches (bare soil; the paler
# tan read as snow from the air, 2026-12-02)
if not _lf.is_empty: dirt(MAT_LANDFILL, 0.02, 0.6, 0.75, 0.8, (0.14, 0.12, 0.08))   # landfill: raw soil where the cap is thin
dirt(MAT_SIDE, 0.3, 0.35, 0.6, 0.5, (0.42, 0.4, 0.36))
if "MAT_BCON" in globals():                                                        # photoreal bridges: streaked, weathered
    for mm in (MAT_BCON, MAT_BPIER):
        dirt(mm, 1.0, 0.5, 0.68, 0.45, (0.2, 0.18, 0.15), stretch=(14, 14, 0.2))
        dirt(mm, 0.5, 0.4, 0.7, 0.4, (0.25, 0.23, 0.2))
    dirt(MAT_BPAINT_W, 0.9, 0.4, 0.7, 0.75, (0.12, 0.12, 0.11)); dirt(MAT_BPAINT_Y, 0.9, 0.45, 0.7, 0.6, (0.12, 0.11, 0.09))
if "MAT_BALLAST" in globals():                                                     # railways: rust-stained ballast, grimy ties
    dirt(MAT_BALLAST, 0.8, 0.45, 0.7, 0.55, (0.3, 0.2, 0.13)); dirt(MAT_TIE, 0.5, 0.4, 0.7, 0.5, (0.12, 0.1, 0.08))
if "MAT_TANKW" in globals():
    dirt(MAT_TANKW, 1.0, 0.5, 0.68, 0.45, (0.25, 0.22, 0.18), stretch=(12, 12, 0.25))
if "MAT_ARCH" in globals():                                                        # old concrete arches: streaks, river grime
    dirt(MAT_ARCH, 1.0, 0.5, 0.68, 0.5, (0.2, 0.18, 0.15), stretch=(14, 14, 0.2))
    dirt(MAT_ARCH, 0.5, 0.4, 0.7, 0.45, (0.24, 0.22, 0.18))
    dirt(MAT_BSTEEL, 1.2, 0.5, 0.68, 0.4, (0.2, 0.11, 0.05), stretch=(10, 10, 0.25))
if "MAT_VSTEEL" in globals():
    dirt(MAT_VSTEEL, 1.0, 0.45, 0.7, 0.5, (0.18, 0.09, 0.04), stretch=(10, 10, 0.25))
    dirt(MAT_RUIN, 0.6, 0.35, 0.7, 0.8, (0.14, 0.13, 0.1)); dirt(MAT_RUIN, 1.5, 0.45, 0.7, 0.6, (0.08, 0.1, 0.06), stretch=(8, 8, 0.4))
if "MAT_CRAIG" in globals():
    dirt(MAT_CRAIG, 1.2, 0.5, 0.68, 0.5, (0.22, 0.12, 0.06), stretch=(10, 10, 0.25))
if "MAT_AWB" in globals():                                                         # old painted steel: rust streaks, grime
    dirt(MAT_AWB, 1.2, 0.5, 0.68, 0.5, (0.22, 0.12, 0.06), stretch=(10, 10, 0.25))
    dirt(MAT_AWB, 0.7, 0.45, 0.7, 0.35, (0.16, 0.15, 0.13))

# ------------------------------------------------------------------ trash and grit (owner 2026-11-28: "add realistic trash and
# shi to give it more realism and look less flat"): litter piled against walls and curbs, gutter leaves and butts, dumpsters
# in the alleys, bag piles, manholes, storm drains with puddles, asphalt patches, graffiti, gum on the sidewalks
def flat_mat(name, rgb, rough=0.7, metal=0.0, transm=0.0):
    m = bpy.data.materials.new(name); m.use_nodes = True; b = m.node_tree.nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value = (*rgb, 1); b.inputs["Roughness"].default_value = rough; b.inputs["Metallic"].default_value = metal
    if transm: b.inputs["Transmission Weight"].default_value = transm
    return m


LM = {k: flat_mat(k, *v) for k, v in {
    "paper": ((0.78, 0.77, 0.72), 0.85), "newsprint": ((0.5, 0.49, 0.46), 0.9), "kraft": ((0.42, 0.3, 0.17), 0.85),
    "cup_white": ((0.82, 0.82, 0.8), 0.4), "cup_red": ((0.55, 0.04, 0.04), 0.35), "can_red": ((0.5, 0.04, 0.04), 0.3, 0.8),
    "can_blue": ((0.03, 0.08, 0.35), 0.3, 0.8), "can_silver": ((0.6, 0.6, 0.6), 0.25, 1.0), "bottle_green": ((0.05, 0.2, 0.06), 0.05, 0.0, 0.8),
    "bottle_brown": ((0.2, 0.08, 0.02), 0.05, 0.0, 0.8), "plastic": ((0.8, 0.82, 0.85), 0.1, 0.0, 0.9), "butt": ((0.78, 0.62, 0.38), 0.8),
    "leaf_brown": ((0.22, 0.12, 0.04), 0.8), "leaf_yellow": ((0.45, 0.3, 0.05), 0.8), "bag_black": ((0.012, 0.012, 0.014), 0.25),
    "bag_white": ((0.6, 0.6, 0.58), 0.35), "dumpster_green": ((0.03, 0.12, 0.05), 0.55, 0.3), "dumpster_blue": ((0.02, 0.06, 0.2), 0.55, 0.3),
    "lid_black": ((0.015, 0.015, 0.015), 0.5), "manhole": ((0.04, 0.035, 0.03), 0.5, 0.7), "drain": ((0.02, 0.02, 0.02), 0.5, 0.7),
    "patch": ((0.1, 0.1, 0.097), 0.8), "puddle": ((0.02, 0.02, 0.02), 0.02), "grime": ((0.03, 0.028, 0.022), 0.6), "stain": ((0.05, 0.045, 0.035), 0.5)}.items()}
dirt(LM["dumpster_green"], 2.0, 0.4, 0.7, 0.8, (0.2, 0.1, 0.04)); dirt(LM["dumpster_blue"], 2.0, 0.4, 0.7, 0.8, (0.2, 0.1, 0.04))
dirt(LM["manhole"], 4.0, 0.4, 0.7, 0.6, (0.15, 0.07, 0.03))
dirt(LM["patch"], 0.8, 0.5, 0.7, 0.5, (0.02, 0.02, 0.02))
# the manhole and drain faces get a cast pattern from the bump of a brick/checker texture
for k, sc in (("manhole", 14.0), ("drain", 18.0)):
    nt_ = LM[k].node_tree; ck = nt_.nodes.new("ShaderNodeTexChecker"); ck.inputs["Scale"].default_value = sc
    bpn = nt_.nodes.new("ShaderNodeBump"); bpn.inputs["Distance"].default_value = 0.01
    nt_.links.new(ck.outputs["Fac"], bpn.inputs["Height"]); nt_.links.new(bpn.outputs["Normal"], nt_.nodes["Principled BSDF"].inputs["Normal"])
for k in ("grime", "stain"):
    nt_ = LM[k].node_tree; nz = nt_.nodes.new("ShaderNodeTexNoise"); nz.inputs["Scale"].default_value = 2.5; nz.inputs["Detail"].default_value = 6
    mr = nt_.nodes.new("ShaderNodeMapRange"); mr.inputs["From Min"].default_value = 0.35; mr.inputs["From Max"].default_value = 0.6
    mr.inputs["To Max"].default_value = 0.95
    nt_.links.new(nz.outputs["Fac"], mr.inputs["Value"]); nt_.links.new(mr.outputs["Result"], nt_.nodes["Principled BSDF"].inputs["Alpha"])
LB = MB()
# fine clutter is heavy (hundreds of thousands of pieces): when rendering, it is only built near the cameras
# (detail_r metres, default 300); without cameras (full build for conversion) it is built everywhere
CAMS = [tuple(map(float, c.split(":")[0].split(",")[:2])) for c in OPT.get("cam", "").split(";") if c]
DR = float(OPT.get("detail_r", 300))


def NEAR(x, y):
    return not CAMS or any((x - cx) ** 2 + (y - cy) ** 2 < DR * DR for cx, cy in CAMS)


NEAR_G = unary_union([Point(cx, cy).buffer(DR) for cx, cy in CAMS]) if CAMS else area


def lbox(m, x, y, a, hx, hy, z0, z1):
    ca, sa = math.cos(a), math.sin(a)
    V = [(x + ca * u - sa * v, y + sa * u + ca * v) for u, v in ((-hx, -hy), (hx, -hy), (hx, hy), (-hx, hy))]
    V = [(px, py, z0) for px, py in V] + [(px, py, z1) for px, py in V]
    LB.add(LM[m], V, [[0, 3, 2, 1], [4, 5, 6, 7], [0, 1, 5, 4], [1, 2, 6, 5], [2, 3, 7, 6], [3, 0, 4, 7]])


def lcyl(m, x, y, a, r, L, z, n=8, upright=False):
    """a can / bottle / cup / butt: lying on its side along angle a (or standing)"""
    ca, sa = math.cos(a), math.sin(a); V = []; F = []
    for end in (-L / 2, L / 2):
        for i in range(n):
            t = 2 * math.pi * i / n; u, w = r * math.cos(t), r * math.sin(t)
            if upright: V.append((x + u, y + w, z + L / 2 + end))
            else: V.append((x + ca * end - sa * u, y + sa * end + ca * u, z + r + w))
    for i in range(n):
        j = (i + 1) % n; F.append([i, j, n + j, n + i])
    F.append(list(range(n - 1, -1, -1))); F.append(list(range(n, 2 * n)))
    LB.add(LM[m], V, F)


def lcrumple(m, x, y, r, z):
    """crumpled paper / plastic: a jittered octahedron-ish ball, squashed"""
    pts = [(1, 0, 0), (-1, 0, 0), (0, 1, 0), (0, -1, 0), (0, 0, 1), (0, 0, -1), (0.6, 0.6, 0.5), (-0.6, -0.6, 0.5), (0.6, -0.6, -0.4), (-0.6, 0.6, -0.4)]
    V = [(x + r * px * rng.uniform(0.6, 1.3), y + r * py * rng.uniform(0.6, 1.3), z + r * 0.7 + r * 0.7 * pz * rng.uniform(0.5, 1.2)) for px, py, pz in pts]
    F = [[0, 2, 4], [2, 1, 4], [1, 3, 4], [3, 0, 4], [2, 0, 5], [1, 2, 5], [3, 1, 5], [0, 3, 5]]
    LB.add(LM[m], V, F)


def lflat(m, x, y, a, hx, hy, z, curl=0.01):
    ca, sa = math.cos(a), math.sin(a)
    V = [(x + ca * u - sa * v, y + sa * u + ca * v, z + (curl if (u > 0) == (v > 0) else 0.002)) for u, v in ((-hx, -hy), (hx, -hy), (hx, hy), (-hx, hy))]
    LB.add(LM[m], V, [[0, 1, 2, 3]])


def litter(x, y, z, kind=None):
    if not in_city(x, y) and rng.random() < 0.85: return              # suburbs are kept far cleaner
    if not NEAR(x, y): return
    a = rng.uniform(0, 6.28)
    k = kind or rng.choices(["paper", "news", "cup", "can", "bottle", "butt", "leaf", "bag", "wrapper"],
                            [14, 5, 8, 7, 4, 20, 18, 4, 10])[0]
    if k == "paper": lcrumple(rng.choice(["paper", "paper", "kraft"]), x, y, rng.uniform(0.03, 0.06), z)
    elif k == "news": lflat("newsprint", x, y, a, rng.uniform(0.15, 0.28), rng.uniform(0.12, 0.2), z + 0.003, 0.03)
    elif k == "cup": lcyl(rng.choice(["cup_white", "cup_white", "cup_red"]), x, y, a, 0.042, 0.11, z)
    elif k == "can": lcyl(rng.choice(["can_red", "can_blue", "can_silver"]), x, y, a, 0.033, 0.12, z)
    elif k == "bottle": lcyl(rng.choice(["bottle_green", "bottle_brown", "plastic"]), x, y, a, 0.035, 0.24, z)
    elif k == "butt": lcyl("butt", x, y, a, 0.004, 0.03, z, n=5)
    elif k == "leaf": lflat(rng.choice(["leaf_brown", "leaf_brown", "leaf_yellow"]), x, y, a, 0.04, 0.025, z + 0.002, 0.008)
    elif k == "bag": lcrumple(rng.choice(["plastic", "bag_white"]), x, y, rng.uniform(0.07, 0.12), z)
    else: lflat(rng.choice(["paper", "kraft", "cup_red"]), x, y, a, 0.06, 0.04, z + 0.004, 0.012)


nlit = 0; _CORE_LIT = prep(CORE_T.buffer(900))
# along every sidewalk edge: the building side and the curb side collect the most
for pgk in polys(side_u.intersection(NEAR_G)):
    for ring in [pgk.exterior] + list(pgk.interiors):
        Lr = ring.length; d = 0.0
        core_ = True
        while d < Lr:
            d += rng.expovariate(1 / (0.55 if core_ else 4.0))      # residential walks: an odd piece, not a dotted line
            q = ring.interpolate(d % Lr); core_ = _CORE_LIT.contains(q)
            ox, oy = rng.uniform(-0.45, 0.45), rng.uniform(-0.45, 0.45)
            if not SIDE_P.contains(Point(q.x + ox, q.y + oy)): continue
            litter(q.x + ox, q.y + oy, TZ(q.x, q.y) + 0.15, None if core_ else rng.choice(["leaf", "leaf", "leaf", "butt", "wrapper", "cup"])); nlit += 1
            if rng.random() < (0.15 if core_ else 0.03):          # a little drift of butts / leaves / wrappers
                for _ in range(rng.randint(8, 25)):
                    px, py = q.x + ox + rng.gauss(0, 0.35), q.y + oy + rng.gauss(0, 0.35)
                    if SIDE_P.contains(Point(px, py)): litter(px, py, TZ(px, py) + 0.15, rng.choice(["butt", "butt", "leaf", "wrapper"])); nlit += 1
    # loose scatter across the open sidewalk, gum and butts mostly
    for _ in range(int(pgk.area * 0.012)):
        minx, miny, maxx, maxy = pgk.bounds; px, py = rng.uniform(minx, maxx), rng.uniform(miny, maxy)
        if SIDE_P.contains(Point(px, py)): litter(px, py, TZ(px, py) + 0.15, rng.choice(["butt", "butt", "leaf", "wrapper", "paper"])); nlit += 1
SB = MB()
for pgk in polys(side_u.intersection(NEAR_G)):
    for t in tris(pgk.difference(pgk.buffer(-0.35)).intersection(foot.buffer(0.4))):
        SB.add(LM["grime"], [(x, y, TZ(x, y) + 0.17) for x, y in t], [[0, 1, 2]])
    for _ in range(int(pgk.area * 0.15)):
        minx, miny, maxx, maxy = pgk.bounds; px, py = rng.uniform(minx, maxx), rng.uniform(miny, maxy)
        blob = shapely.affinity.scale(Point(px, py).buffer(rng.uniform(0.15, 0.7), 5), rng.uniform(0.6, 1.6), rng.uniform(0.6, 1.6)).intersection(pgk)
        for qq in polys(blob):
            for t in tris(qq): SB.add(LM["stain"], [(x, y, TZ(x, y) + 0.168) for x, y in t], [[0, 1, 2]])
SB.done("sidewalk_grime", "ground")
# gutters: leaves, butts, cups, cans pushed against the curb, plus a dark wet grime strip
GB = MB(); CORE_NEAR = prep(CORE_T.buffer(900))
for pgk in polys(roads.intersection(NEAR_G)):
    for ring in [pgk.exterior] + list(pgk.interiors):
        Lr = ring.length; d = 0.0
        core_ = CORE_NEAR.contains(ring.interpolate(0))       # dense gutter trash downtown; residential gutters are mostly
        while d < Lr:                                         # leaves with an odd cup or wrapper (it read as a dotted line)
            d += rng.expovariate(1 / (0.3 if core_ else 2.2))
            q = ring.interpolate(d % Lr); core_ = CORE_NEAR.contains(q)
            ox, oy = rng.uniform(-0.3, 0.3), rng.uniform(-0.3, 0.3)
            if not ROADS_P.contains(Point(q.x + ox, q.y + oy)): continue
            litter(q.x + ox, q.y + oy, TZ(q.x, q.y) + 0.033, rng.choices(["leaf", "butt", "paper", "cup", "can", "wrapper", "bottle"], [40, 20, 10, 6, 6, 12, 3] if core_ else [75, 8, 4, 2, 2, 6, 1])[0]); nlit += 1
        strip_ = ring.buffer(0.45, cap_style="flat").intersection(pgk)
        for q in polys(strip_):
            if not CORE_T.buffer(900).contains(q.centroid): continue     # grime only in and around downtown (it read as a black band on residential streets)
            for t in tris(q): GB.add(LM["grime"], [(x, y, TZ(x, y) + 0.03) for x, y in t], [[0, 1, 2]])
GB.done("gutter_grime", "ground")
dirt(LM["grime"], 1.5, 0.35, 0.65, 1.0, (0.12, 0.11, 0.09))
print("litter pieces", nlit)

# alleys and lots: dumpsters (green or blue, rusty, lids half open) with bags and boxes around them
dump = []
for col_ in ("dumpster_green", "dumpster_blue"):
    c = src_coll(col_)
    p2(c, "cube", (0, 0, 0.7), (0.95, 0.6, 0.55), LM[col_])
    p2(c, "cube", (0, -0.1, 1.33), (0.97, 0.62, 0.03), LM["lid_black"], rot=(math.radians(-8), 0, 0))
    for sx in (-0.8, 0.8):
        for sy in (-0.45, 0.45): p2(c, "cyl", (sx, sy, 0.08), (0.08, 0.08, 0.04), LM["lid_black"], rot=(math.radians(90), 0, 0))
    p2(c, "cube", (1.0, 0, 0.9), (0.05, 0.4, 0.04), LM[col_])
    dump.append(c)
BLK_T = STRtree(BLOCKS) if BLOCKS else None
bag_c, _ = gltf_coll("trashbag"); cbox_c, cbh = gltf_coll("cardboard_box_01")
nd = 0
for r in D["roads"]:
    if r["tags"].get("highway") != "service" or r["tags"].get("service") in ("driveway", "drive-through", "emergency_access"): continue
    ls = LineString(r["pts"])
    if not ls.intersects(area): continue
    d = rng.uniform(5, 25)
    while d < ls.length:
        sgn = rng.choice((-1, 1)); q = ls.interpolate(d); q2 = ls.interpolate(min(ls.length, d + 1))
        ax_, ay_ = q2.x - q.x, q2.y - q.y; n = math.hypot(ax_, ay_) or 1; ax_, ay_ = ax_ / n, ay_ / n
        alley = r["tags"].get("service") == "alley"
        off = 2.0 if alley else 4.4
        px, py = q.x - ay_ * sgn * off, q.y + ax_ * sgn * off
        biz = BLK_T is not None and any(BLOCKS[int(k)].distance(Point(px, py)) < 25 for k in BLK_T.query(Point(px, py).buffer(25)))
        if biz and NEAR(px, py) and area.contains(Point(px, py)) and not FOOT_P.contains(Point(px, py)) and (alley or not ROADS_P.contains(Point(px, py))) and not WATER_P.contains(Point(px, py)):
            ang = math.atan2(ay_, ax_)
            put(rng.choice(dump), px, py, ang, "dumpster", z=TZ(px, py)); nd += 1
            for _ in range(rng.randint(1, 6)):
                bx, by = px + rng.gauss(0, 1.0), py + rng.gauss(0, 1.0)
                put(bag_c, bx, by, rng.uniform(0, 6.28), "trash_bag", s=rng.uniform(0.8, 1.15), z=TZ(bx, by))
            for _ in range(rng.randint(0, 3)):
                bx, by = px + rng.gauss(0, 1.3), py + rng.gauss(0, 1.3)
                put(cbox_c, bx, by, rng.uniform(0, 6.28), "box", s=rng.uniform(0.35, 0.6) / max(cbh, 0.1), z=TZ(bx, by))
            for _ in range(rng.randint(6, 20)):
                litter(px + rng.gauss(0, 1.8), py + rng.gauss(0, 1.8), TZ(px, py) + 0.005); nlit += 1
        d += rng.uniform(30, 70)
# bag piles out front for pickup, against the shop walls on the core streets
nbag = 0
for ax, ay, bx, by, g in GWALL:
    if rng.random() > 0.05 or not NEAR(ax, ay): continue
    t = rng.uniform(0.2, 0.8); x, y = ax + (bx - ax) * t, ay + (by - ay) * t
    L = math.hypot(bx - ax, by - ay); nx, ny = (by - ay) / L, -(bx - ax) / L
    for _ in range(rng.randint(2, 7)):
        px, py = x + nx * rng.uniform(0.4, 1.1) + (bx - ax) / L * rng.gauss(0, 0.7), y + ny * rng.uniform(0.4, 1.1) + (by - ay) / L * rng.gauss(0, 0.7)
        if on_walk(px, py): put(bag_c, px, py, rng.uniform(0, 6.28), "trash_bag", s=rng.uniform(0.8, 1.15)); nbag += 1
print("dumpsters", nd, "bags out front", nbag)

_RZ_DG = None
def road_z(x, y):
    """height of the draped road mesh at x, y (ray cast down onto the "roads" objects); terrain height if missed"""
    global _RZ_DG
    if _RZ_DG is None: bpy.context.view_layer.update(); _RZ_DG = bpy.context.evaluated_depsgraph_get()
    z0 = TZ(x, y)
    hit, loc, _n, _i, ob, _m = bpy.context.scene.ray_cast(_RZ_DG, (x, y, z0 + 3.0), (0, 0, -1), distance=8.0)
    while hit and not ob.name.startswith("roads"):
        hit, loc, _n, _i, ob, _m = bpy.context.scene.ray_cast(_RZ_DG, (x, y, loc.z - 0.001), (0, 0, -1), distance=8.0)
    return loc.z if hit else z0


# road furniture: manholes on the centre lines, storm drains at the curbs with puddles, patched utility cuts
RB = MB()


def disc(m, x, y, r, dz, n=16):
    if not NEAR(x, y): return
    z_ = road_z(x, y) + dz * 0.5          # on the road mesh, not the raw terrain (2026-12-02)
    V = [(x, y, z_)] + [(x + r * math.cos(2 * math.pi * i / n), y + r * math.sin(2 * math.pi * i / n), z_) for i in range(n)]
    RB.add(m, V, [[0, i + 1, (i + 1) % n + 1] for i in range(n)])


def rect(m, x, y, a, hx, hy, dz):
    if not NEAR(x, y): return
    ca, sa = math.cos(a), math.sin(a)
    V = [(x + ca * u - sa * v, y + sa * u + ca * v) for u, v in ((-hx, -hy), (hx, -hy), (hx, hy), (-hx, hy))]
    RB.add(m, [(px, py, road_z(px, py) + dz * 0.5) for px, py in V], [[0, 1, 2, 3]])


nm = ndr = 0
for ls, w, hw in named:
    d = rng.uniform(10, 40)
    while d < ls.length:
        q = ls.interpolate(d)
        if area.contains(q) and ROADS_P.contains(q):
            disc(LM["manhole"], q.x + rng.uniform(-1.5, 1.5), q.y + rng.uniform(-1.5, 1.5), 0.33, 0.035); nm += 1
        d += rng.uniform(45, 90)
    d = rng.uniform(5, 40)
    while d < ls.length:      # utility cut patches across the lanes
        q = ls.interpolate(d); q2 = ls.interpolate(min(ls.length, d + 1)); a = math.atan2(q2.y - q.y, q2.x - q.x)
        off = rng.uniform(-w / 2 + 1.5, w / 2 - 1.5)
        px, py = q.x - math.sin(a) * off, q.y + math.cos(a) * off
        if ROADS_P.contains(Point(px, py)) and NEAR(px, py):       # clipped to the road, draped on the terrain
            aa = a + rng.choice((0, math.pi / 2)); hx_, hy_ = rng.uniform(0.6, 3.0), rng.uniform(0.5, 1.5)
            ca, sa = math.cos(aa), math.sin(aa)
            pq = Polygon([(px + ca * u - sa * v, py + sa * u + ca * v) for u, v in ((-hx_, -hy_), (hx_, -hy_), (hx_, hy_), (-hx_, hy_))]).intersection(roads.buffer(-0.4))
            for qq in polys(pq):     # cut on a 1 m grid and laid on the road mesh itself (the road drape is 16 m
                bx0, by0, bx1, by1 = qq.bounds   # triangles, so terrain heights left patches floating or buried)
                for gx in np.arange(math.floor(bx0), bx1, 1.0):
                    for gy in np.arange(math.floor(by0), by1, 1.0):
                        for q3 in polys(qq.intersection(sbox(gx, gy, gx + 1, gy + 1))):
                            for t in tris(q3): RB.add(LM["patch"], [(x, y, road_z(x, y) + 0.006) for x, y in t], [[0, 1, 2]])
        d += rng.uniform(20, 70)
for pgk in polys(roads):
    ring = pgk.exterior; Lr = ring.length; d = rng.uniform(0, 30)
    while d < Lr:
        q = ring.interpolate(d); q2 = ring.interpolate((d + 1) % Lr); a = math.atan2(q2.y - q.y, q2.x - q.x)
        px, py = q.x - math.sin(a) * 0.3, q.y + math.cos(a) * 0.3
        if not ROADS_P.contains(Point(px, py)): px, py = q.x + math.sin(a) * 0.3, q.y - math.cos(a) * 0.3
        if ROADS_P.contains(Point(px, py)) and area.contains(Point(px, py)):
            rect(LM["drain"], px, py, a, 0.45, 0.22, 0.036); ndr += 1
            if rng.random() < 0.45:      # standing water at the drain
                # a lumpy puddle stretched along the gutter (a clump of uneven blobs, not one clean ellipse)
                _L = rng.uniform(1.2, 3.6); _bl = []
                for _i in range(rng.randint(4, 8)):
                    _t = rng.uniform(-_L / 2, _L / 2); _w = rng.uniform(0.2, 0.75) * (1 - 0.6 * abs(_t) / _L)
                    _bl.append(Point(px + math.cos(a) * _t - math.sin(a) * rng.uniform(-0.25, 0.35), py + math.sin(a) * _t + math.cos(a) * rng.uniform(-0.25, 0.35)).buffer(_w, 5))
                pud = unary_union(_bl).buffer(0.08).buffer(-0.08).intersection(roads)
                for qq in polys(pud):
                    for t in tris(qq): RB.add(LM["puddle"], [(x, y, TZ(x, y) + 0.032) for x, y in t], [[0, 1, 2]])
        d += rng.uniform(40, 80)
RB.done("road_bits", "ground")
LB.done("litter", "litter")
print("manholes", nm, "drains", ndr)

# graffiti tags on blank ground-floor walls (original scribbles drawn here, nothing copied)
GD = os.path.join(WORK, "photoreal", "assets", "graffiti"); os.makedirs(GD, exist_ok=True)
gmats = []
for i in range(8):
    f = os.path.join(GD, "tag_%d.png" % i)
    if not os.path.exists(f):
        gr = random.Random(100 + i); W_i, H_i = 512, 256
        im = Image.new("RGBA", (W_i, H_i), (0, 0, 0, 0)); dr = ImageDraw.Draw(im)
        colr = gr.choice([(20, 20, 20), (200, 30, 40), (40, 90, 200), (230, 200, 40), (240, 240, 240), (120, 40, 160), (30, 150, 60)])
        x = 30
        for _ in range(gr.randint(4, 7)):           # letter-like strokes, a fat outline style for some
            pts = [(x + gr.randint(-10, 50), gr.randint(40, 210)) for _ in range(gr.randint(3, 6))]
            wdt = gr.randint(6, 18)
            if i % 3 == 0: dr.line(pts, fill=(255, 255, 255, 255), width=wdt + 10, joint="curve")
            dr.line(pts, fill=(*colr, 255), width=wdt, joint="curve")
            x += gr.randint(55, 85)
        dr.line([(25, gr.randint(200, 235)), (x, gr.randint(190, 235))], fill=(*colr, 230), width=5)    # underline swoosh
        for _ in range(40):           # overspray dots
            px, py = gr.randint(0, W_i), gr.randint(0, H_i); dr.ellipse([px, py, px + 2, py + 2], fill=(*colr, 160))
        im.save(f)
    m = bpy.data.materials.new("graffiti_%d" % i); m.use_nodes = True; nt_ = m.node_tree
    tx = nt_.nodes.new("ShaderNodeTexImage"); tx.image = img(f); bsdf = nt_.nodes["Principled BSDF"]
    nt_.links.new(tx.outputs["Color"], bsdf.inputs["Base Color"]); nt_.links.new(tx.outputs["Alpha"], bsdf.inputs["Alpha"])
    bsdf.inputs["Roughness"].default_value = 0.8
    gmats.append(m)
GG = MB(); ng = 0
for ax, ay, bx, by, g in GWALL:
    if rng.random() > 0.09 or not NEAR(ax, ay): continue
    L = math.hypot(bx - ax, by - ay); ux, uy = (bx - ax) / L, (by - ay) / L; nx, ny = uy, -ux
    w = rng.uniform(1.6, min(4.5, L - 0.5)); t0 = rng.uniform(0.2, L - w - 0.2); z0 = g + rng.uniform(0.3, 0.9); h = w * 0.5
    x0, y0 = ax + ux * t0 + nx * 0.03, ay + uy * t0 + ny * 0.03
    V = [(x0, y0, z0), (x0 + ux * w, y0 + uy * w, z0), (x0 + ux * w, y0 + uy * w, z0 + h), (x0, y0, z0 + h)]
    GG.add(rng.choice(gmats), V, [[0, 1, 2, 3]], [[(0, 0), (1, 0), (1, 1), (0, 1)]]); ng += 1
GG.done("graffiti", "buildings")
print("graffiti", ng)

# ------------------------------------------------------------------ 3D grass (owner 2026-11-28: "add 3d grass on grass areas so it
# looks more genuine"): real blades as hair strands on every lawn within grass_r of a render camera (default 50 m; all
# lawns at once would be tens of millions of blades). Mown city lawn: 5-9 cm, dense, uneven colour, thin and patchy where
# worn, taller ragged tufts along the sidewalk and wall edges where the mower misses.
GR = float(OPT.get("grass_r", 50))
if CAMS and OPT.get("grass", "1") != "0":
    near_g = unary_union([Point(cx, cy).buffer(GR) for cx, cy in CAMS])
    lawn = rest.intersection(near_g)
    gm = bpy.data.materials.new("grass_blade"); gm.use_nodes = True
    gN, gL = gm.node_tree.nodes, gm.node_tree.links
    gb = gN["Principled BSDF"]; gb.inputs["Roughness"].default_value = 0.5
    if "Subsurface Weight" in gb.inputs: gb.inputs["Subsurface Weight"].default_value = 0.15
    hi = gN.new("ShaderNodeHairInfo"); rp = gN.new("ShaderNodeValToRGB")         # dark at the root, lighter at the tip
    rp.color_ramp.elements[0].color = (0.02, 0.045, 0.01, 1); rp.color_ramp.elements[1].color = (0.16, 0.26, 0.05, 1)
    gL.new(hi.outputs["Intercept"], rp.inputs["Fac"])
    rnd = gN.new("ShaderNodeValToRGB")                                              # per-blade variation, some straw-dead blades
    E = rnd.color_ramp.elements; E[0].position = 0.0; E[0].color = (0.75, 0.85, 0.7, 1)
    e = E.new(0.8); e.color = (1.05, 1.0, 0.9, 1); E[-1].position = 0.92; E[-1].color = (2.2, 1.6, 0.8, 1)
    gL.new(hi.outputs["Random"], rnd.inputs["Fac"])
    gg = gN.new("ShaderNodeNewGeometry"); gnz = gN.new("ShaderNodeTexNoise"); gnz.inputs["Scale"].default_value = 0.2; gnz.inputs["Detail"].default_value = 6
    gL.new(gg.outputs["Position"], gnz.inputs["Vector"])
    grp = gN.new("ShaderNodeValToRGB"); grp.color_ramp.elements[0].position = 0.35; grp.color_ramp.elements[0].color = (0.85, 0.72, 0.42, 1)
    grp.color_ramp.elements[1].position = 0.55; grp.color_ramp.elements[1].color = (1.0, 1.0, 1.0, 1)
    gL.new(gnz.outputs["Fac"], grp.inputs["Fac"])
    m1 = gN.new("ShaderNodeMix"); m1.data_type = "RGBA"; m1.blend_type = "MULTIPLY"; m1.inputs["Factor"].default_value = 1
    gL.new(rp.outputs["Color"], m1.inputs["A"]); gL.new(rnd.outputs["Color"], m1.inputs["B"])
    m2 = gN.new("ShaderNodeMix"); m2.data_type = "RGBA"; m2.blend_type = "MULTIPLY"; m2.inputs["Factor"].default_value = 1
    gL.new(m1.outputs["Result"], m2.inputs["A"]); gL.new(grp.outputs["Color"], m2.inputs["B"]); gL.new(m2.outputs["Result"], gb.inputs["Base Color"])

    # blades are real triangles, built once into a few 1 m tiles and instanced over the lawns (instances share the
    # mesh, so a lawn costs almost nothing; Blender hair cost ~2 GB per 800k strands and ran this machine out of memory)
    def grass_tile(name, n, h0, h1, w, lean, seed):
        gr_ = random.Random(seed); V = []; F = []; C = []
        for _ in range(n):
            x, y = gr_.uniform(-0.5, 0.5), gr_.uniform(-0.5, 0.5); h = gr_.uniform(h0, h1)
            a = gr_.uniform(0, 6.28); ca, sa = math.cos(a), math.sin(a)
            bend = gr_.uniform(0.1, lean) * h; ba = gr_.uniform(0, 6.28); bx, by = math.cos(ba) * bend, math.sin(ba) * bend
            ww = w * gr_.uniform(0.7, 1.3); o = len(V)
            V += [(x - ca * ww, y - sa * ww, 0.0), (x + ca * ww, y + sa * ww, 0.0),
                  (x - ca * ww * 0.6 + bx * 0.35, y - sa * ww * 0.6 + by * 0.35, h * 0.55),
                  (x + ca * ww * 0.6 + bx * 0.35, y + sa * ww * 0.6 + by * 0.35, h * 0.55),
                  (x + bx, y + by, h * gr_.uniform(0.92, 1.0))]
            F += [[o, o + 1, o + 3, o + 2], [o + 2, o + 3, o + 4]]
            C.append(gr_.random())
        me = bpy.data.meshes.new(name); me.from_pydata(V, [], F); me.update()
        at = me.attributes.new("blade_rand", "FLOAT", "FACE")
        for i in range(len(F)): at.data[i].value = C[i // 2]
        me.materials.append(gm)
        o = bpy.data.objects.new(name, me); c = src_coll(name); c.objects.link(o); return c

    # blade material: dark root -> lighter tip (object z), per-blade tint and some dead straw blades, patchy at metre scale
    for nd in list(gN):
        if nd.type not in ("BSDF_PRINCIPLED", "OUTPUT_MATERIAL"): gN.remove(nd)
    tc = gN.new("ShaderNodeTexCoord"); sx = gN.new("ShaderNodeSeparateXYZ"); gL.new(tc.outputs["Object"], sx.inputs[0])
    hz = gN.new("ShaderNodeMath"); hz.operation = "MULTIPLY"; hz.inputs[1].default_value = 12.0; hz.use_clamp = True; gL.new(sx.outputs["Z"], hz.inputs[0])
    rp = gN.new("ShaderNodeValToRGB"); rp.color_ramp.elements[0].color = (0.02, 0.04, 0.008, 1); rp.color_ramp.elements[1].color = (0.17, 0.27, 0.05, 1)
    gL.new(hz.outputs[0], rp.inputs["Fac"])
    att = gN.new("ShaderNodeAttribute"); att.attribute_name = "blade_rand"
    rnd = gN.new("ShaderNodeValToRGB"); E = rnd.color_ramp.elements; E[0].position = 0.0; E[0].color = (0.7, 0.82, 0.65, 1)
    e = E.new(0.85); e.color = (1.05, 1.0, 0.9, 1); E[-1].position = 0.93; E[-1].color = (2.4, 1.7, 0.8, 1)
    gL.new(att.outputs["Fac"], rnd.inputs["Fac"])
    gg = gN.new("ShaderNodeNewGeometry"); gnz = gN.new("ShaderNodeTexNoise"); gnz.inputs["Scale"].default_value = 0.25; gnz.inputs["Detail"].default_value = 6
    gL.new(gg.outputs["Position"], gnz.inputs["Vector"])
    grp = gN.new("ShaderNodeValToRGB"); grp.color_ramp.elements[0].position = 0.35; grp.color_ramp.elements[0].color = (0.9, 0.75, 0.45, 1)
    grp.color_ramp.elements[1].position = 0.55; grp.color_ramp.elements[1].color = (1.0, 1.0, 1.0, 1)
    gL.new(gnz.outputs["Fac"], grp.inputs["Fac"])
    m1 = gN.new("ShaderNodeMix"); m1.data_type = "RGBA"; m1.blend_type = "MULTIPLY"; m1.inputs["Factor"].default_value = 1
    gL.new(rp.outputs["Color"], m1.inputs["A"]); gL.new(rnd.outputs["Color"], m1.inputs["B"])
    m2 = gN.new("ShaderNodeMix"); m2.data_type = "RGBA"; m2.blend_type = "MULTIPLY"; m2.inputs["Factor"].default_value = 1
    gL.new(m1.outputs["Result"], m2.inputs["A"]); gL.new(grp.outputs["Color"], m2.inputs["B"]); gL.new(m2.outputs["Result"], gb.inputs["Base Color"])
    gb.inputs["Roughness"].default_value = 0.45
    if "Subsurface Weight" in gb.inputs: gb.inputs["Subsurface Weight"].default_value = 0.0
    if "Transmission Weight" in gb.inputs: gb.inputs["Transmission Weight"].default_value = 0.1

    tiles = [grass_tile("grass_tile_%d" % i, 650, 0.045, 0.095, 0.0022, 0.35, 7 + i) for i in range(3)]
    thin = [grass_tile("grass_thin_%d" % i, 260, 0.03, 0.07, 0.0022, 0.3, 17 + i) for i in range(2)]
    tufts = [grass_tile("grass_tuft_%d" % i, 220, 0.1, 0.28, 0.003, 0.6, 27 + i) for i in range(2)]
    LP = prep(lawn.buffer(-0.4)); edge_zone = prep(lawn.buffer(-0.4).difference(lawn.buffer(-1.0)))
    wear = bpy.data.textures.new("wear", "CLOUDS")     # only used for its value: worn / thin patches
    nb_ = 0
    for q in polys(lawn):
        minx, miny, maxx, maxy = q.bounds
        for gx in np.arange(math.floor(minx), maxx + 1, 0.9):
            for gy in np.arange(math.floor(miny), maxy + 1, 0.9):
                x, y = gx + rng.uniform(-0.2, 0.2), gy + rng.uniform(-0.2, 0.2)
                if not LP.contains(Point(x, y)): continue
                w_ = 0.5 + 0.5 * math.sin(x * 0.37 + math.sin(y * 0.21) * 2.1) * math.cos(y * 0.29 + math.sin(x * 0.17) * 1.7)
                c = rng.choice(thin) if w_ < 0.22 else rng.choice(tiles)
                e = put(c, x, y, rng.choice((0, 1.5708, 3.1416, 4.7124)) + rng.uniform(-0.3, 0.3), "grass", col="grass3d",
                        s=rng.uniform(0.9, 1.15), z=TZ(x, y) + 0.1)
                nb_ += len(c.objects[0].data.polygons) // 2
                if edge_zone.contains(Point(x, y)) and rng.random() < 0.6:
                    put(rng.choice(tufts), x, y, rng.uniform(0, 6.28), "grass_tuft", col="grass3d", s=rng.uniform(0.6, 0.9), z=TZ(x, y) + 0.1)
    print("grass blades ~", nb_)

exec(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "crops3d.py")).read())       # 3D crops in the fields near the cameras

# ------------------------------------------------------------------ sky, sun, save, render
w = bpy.data.worlds.new("sky"); SC.world = w; w.use_nodes = True
env = w.node_tree.nodes.new("ShaderNodeTexEnvironment")
env.image = img(os.path.join(WORK, "photoreal", "assets", "hdri", "kloofendal_48d_partly_cloudy_puresky", "kloofendal_48d_partly_cloudy_puresky.hdr"))
w.node_tree.links.new(env.outputs["Color"], w.node_tree.nodes["Background"].inputs["Color"])
sun = bpy.data.lights.new("sun", "SUN"); sun.energy = 3.2; sun.angle = math.radians(1.0); sun.color = (1.0, 0.96, 0.9)
so = bpy.data.objects.new("sun", sun); SC.collection.objects.link(so)
so.rotation_euler = (math.radians(90 - float(OPT.get("sun_el", 40))), 0, math.radians(float(OPT.get("sun_az", 150))))
# cameras and render settings go into the saved .blend; the render then runs in a fresh process (os.execv below), so
# none of the build's Python data (map geometry, LiDAR, DEM, lists) sits in memory next to Cycles' copy of the scene
VIEWS = []
for RENDER, CAM in zip(OPT.get("render", "").split(";") if OPT.get("norender") != "1" else [], OPT.get("cam", "").split(";")):   # several views: ";"-separated
    if not RENDER or not CAM: continue
    (px, py, pz), (tx, ty, tz) = [tuple(map(float, q.split(","))) for q in CAM.split(":")]
    if OPT.get("cam_ground") == "1":        # camera heights given above the local ground
        pz += TZ(px, py); tz += TZ(tx, ty)
    cd = bpy.data.cameras.new("cam"); cd.lens = float(OPT.get("lens", 28)); cd.clip_end = 80000
    co = bpy.data.objects.new("cam_%d" % len(VIEWS), cd); SC.collection.objects.link(co); co.location = (px, py, pz)
    co.rotation_euler = (Vector((tx, ty, tz)) - Vector((px, py, pz))).to_track_quat("-Z", "Y").to_euler()
    VIEWS.append((co.name, RENDER))
SC.render.engine = "CYCLES"; SC.cycles.device = "CPU"; SC.cycles.samples = int(OPT.get("samples", 64))
SC.cycles.use_denoising = True
SC.cycles.max_bounces = 4; SC.cycles.diffuse_bounces = 2; SC.cycles.glossy_bounces = 2; SC.cycles.tile_size = 256
rx, ry = map(int, OPT.get("res", "1280x720").split("x")); SC.render.resolution_x, SC.render.resolution_y = rx, ry
SC.view_settings.view_transform = "AgX"
SC.render.use_simplify = True; SC.cycles.texture_limit_render = OPT.get("tex_limit", "1024")   # memory: 7 GB machine
bpy.context.scene["gc_piece"] = PIECE; bpy.context.scene["gc_offset"] = list(PIECE_OFF)   # applied when the map is assembled
bpy.context.preferences.filepaths.save_version = 0   # no .blend1 backups (they doubled the work folder to 15 GB)
bpy.ops.wm.save_as_mainfile(filepath=OUT)
if OPT.get("cell_out"): exec(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "slim.py")).read())   # slim cell for the map
print("saved", OUT)
if VIEWS:
    sys.stdout.flush()
    rs = os.path.join(os.path.dirname(os.path.abspath(__file__)), "render_views.py")
    os.execv(sys.executable, [sys.executable, rs, OUT, json.dumps(VIEWS)])

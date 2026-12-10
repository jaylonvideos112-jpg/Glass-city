"""Business signs on the photoreal map (exec'd by build_downtown after its buildings and roads).

Owner, 2026-12-10 ("Go", after every business got a sign name): each named business from the 2026-12-09 survey
(source_data/business_survey.json, plan metres, real positions) that stands in this area gets its in-game name
(source_data/business_signs.json, made by sign_name.py) on its building, facing the street:

  * wall sign over the shop front: a lit cabinet (coloured face, light letters) or channel letters on a dark raceway,
    at storefront height on one-storey buildings, under the parapet on taller ones; several businesses in one strip
    building each get their own sign over their own stretch of wall;
  * pylon sign by the road for gas stations, fast food, car dealers, hotels / motels, supermarkets and malls:
    two steel posts on a footing and a cabinet 5-8 m up, set back from the road edge, never on the road or a building.

Chains share one look (colour, font, style picked by a stable hash of the sign name), so every Fastway looks the same.
Text is drawn with PIL into WORK/photoreal/signs/<hash>.png. No real logos or trade dress are copied: colours and fonts
come from a fixed palette by hash, not from the real brands.
"""
import hashlib
from shapely.ops import nearest_points
from PIL import Image as _SI, ImageDraw as _SD, ImageFont as _SF

_SRC = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "source_data")
_SIGNDIR = os.path.join(WORK, "photoreal", "signs"); os.makedirs(_SIGNDIR, exist_ok=True)
_SURV = json.load(open(os.path.join(_SRC, "business_survey.json")))
_SIGNS = json.load(open(os.path.join(_SRC, "business_signs.json")))["signs"]
_GF = "/usr/share/fonts/truetype/google-fonts/"
_FONTS = [f for f in (_GF + "ofl/anton/Anton-Regular.ttf", _GF + "ofl/archivoblack/ArchivoBlack-Regular.ttf",
                      _GF + "ofl/firasans/FiraSans-Black.ttf", _GF + "ofl/firasans/FiraSans-BoldItalic.ttf",
                      _GF + "Poppins-Bold.ttf", _GF + "Poppins-BoldItalic.ttf", _GF + "ofl/firasans/FiraSans-ExtraBold.ttf",
                      "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", "/usr/share/fonts/truetype/dejavu/DejaVuSerif-Bold.ttf") if os.path.exists(f)] or [None]
# face / letter colours (sign-shop staples; not any brand's colours)
_PAL = [((176, 28, 32), (255, 248, 236)), ((20, 54, 128), (255, 255, 255)), ((246, 246, 240), (178, 24, 30)),
        ((246, 246, 240), (22, 62, 140)), ((18, 110, 60), (255, 250, 235)), ((250, 196, 30), (40, 30, 20)),
        ((32, 32, 34), (250, 200, 40)), ((120, 24, 90), (255, 240, 250)), ((232, 106, 22), (255, 255, 255)),
        ((246, 246, 240), (20, 20, 20)), ((10, 120, 140), (255, 255, 255)), ((90, 50, 30), (250, 230, 190))]
POLE_CATS = ("amenity:fuel", "amenity:fast_food", "shop:car", "tourism:hotel", "tourism:motel", "shop:supermarket", "shop:mall",
             "amenity:car_wash", "shop:car_repair", "shop:tyres")


def _h(s, k=0): return int(hashlib.md5((s + "|%d" % k).encode()).hexdigest()[:8], 16)


def _sign_tex(text, w_m, h_m, style):
    """RGBA texture: style 'box' = coloured face with letters, 'letters' = letters only (alpha) for a raceway"""
    key = "%08x" % _h(text + style + "%.1f" % (w_m / h_m))
    path = os.path.join(_SIGNDIR, key + ".png")
    face, ink = _PAL[_h(text, 1) % len(_PAL)]
    if not os.path.exists(path):
        H = 160; W = max(240, min(2400, int(H * w_m / h_m)))
        im = _SI.new("RGBA", (W, H), face + (255,) if style == "box" else (0, 0, 0, 0)); dr = _SD.Draw(im)
        fp = _FONTS[_h(text, 2) % len(_FONTS)]
        size = int(H * 0.72)
        while True:
            fnt = _SF.truetype(fp, size) if fp else _SF.load_default()
            bb = dr.textbbox((0, 0), text, font=fnt)
            if (bb[2] - bb[0] <= W * 0.9 and bb[3] - bb[1] <= H * 0.78) or size < 14: break
            size = int(size * 0.92)
        col = ink if style == "box" else (face if face != (246, 246, 240) else ink)
        if style == "box":
            dr.rectangle([4, 4, W - 5, H - 5], outline=tuple(int(c * 0.7) for c in face), width=6)
        dr.text((W / 2, H / 2), text, font=fnt, fill=col + (255,), anchor="mm")
        im.save(path)
    return path, face


_SMAT = {}


def _sign_mat(path, glow):
    if path in _SMAT: return _SMAT[path]
    m = bpy.data.materials.new("sign_" + os.path.basename(path)[:8]); m.use_nodes = True
    nt = m.node_tree; b = nt.nodes["Principled BSDF"]
    t = nt.nodes.new("ShaderNodeTexImage"); t.image = img(path); t.interpolation = "Cubic"
    nt.links.new(t.outputs["Color"], b.inputs["Base Color"]); nt.links.new(t.outputs["Alpha"], b.inputs["Alpha"])
    b.inputs["Roughness"].default_value = 0.35
    if "Emission Color" in b.inputs:              # backlit plastic face: a faint glow even by day
        nt.links.new(t.outputs["Color"], b.inputs["Emission Color"]); b.inputs["Emission Strength"].default_value = glow
    try: m.blend_method = "CLIP"
    except Exception: pass
    _SMAT[path] = m; return m


def _quad(c, cx, cy, w, z0, z1, mtl, nrm, off=0.0):
    """vertical textured quad centred on (cx, cy), w wide, facing plan normal nrm (text reads left to right from there)"""
    rx, ry = -nrm[1], nrm[0]                                   # viewer's right when looking at the face
    p0 = (cx - rx * w / 2, cy - ry * w / 2); p1 = (cx + rx * w / 2, cy + ry * w / 2)
    ox, oy = nrm[0] * off, nrm[1] * off
    V = [(p0[0] + ox, p0[1] + oy, z0), (p1[0] + ox, p1[1] + oy, z0), (p1[0] + ox, p1[1] + oy, z1), (p0[0] + ox, p0[1] + oy, z1)]
    me = bpy.data.meshes.new("signface"); me.from_pydata(V, [], [[0, 1, 2, 3]]); me.update()
    uv = me.uv_layers.new(name="UVMap")
    for li, q in zip(me.polygons[0].loop_indices, [(0, 0), (1, 0), (1, 1), (0, 1)]): uv.data[li].uv = q
    me.materials.append(mtl); o = bpy.data.objects.new("signface", me); c.objects.link(o); return o


def _box(c, cx, cy, cz, sx, sy, sz, ang, mtl):
    o = p2(c, "cube", (cx, cy, cz), (sx, sy, sz), mtl); o.rotation_euler = (0, 0, ang); return o


MAT_RACEWAY = plain_mat("sign_raceway", "", (0.05, 0.05, 0.055), 0.5, 0.6, 1.0)
MAT_SIGNCASE = plain_mat("sign_case", "", (0.62, 0.63, 0.64), 0.35, 0.85, 1.0)
SIGNS = coll("signs") if "coll" in globals() else bpy.context.scene.collection
def _pylon(x, y, text, rn):
    global npole
    if True:
        dx, dy = rn.x - x, rn.y - y; dl = math.hypot(dx, dy) or 1
        for back in (2.5, 4.0, 6.0, 8.5, 11.0, 14.0):
            px, py = rn.x - dx / dl * back, rn.y - dy / dl * back
            pt = Point(px, py)
            if not ROADS_P.contains(pt) and not FOOT_P.contains(pt) and not pt.buffer(0.6).intersects(roads): break
        else:
            return
        gz = TZ(px, py); H_ = 5.5 + (_h(text, 4) % 3) * 1.0; pw = max(2.4, min(4.2, len(text) * 0.26)); ph = pw * 0.42
        pa = math.atan2(-dx, dy)                                   # cabinet face points along the road both ways
        vx, vy = math.cos(pa), math.sin(pa)
        for s_ in (-1, 1):
            p2(SIGNS, "cube", (px + vx * s_ * pw * 0.38, py + vy * s_ * pw * 0.38, gz + H_ / 2), (0.09, 0.09, H_ / 2), MAT_SIGNCASE)
        p2(SIGNS, "cyl", (px, py, gz + 0.12), (pw * 0.3, pw * 0.3, 0.15), MAT_SIDE, verts=12)
        _box(SIGNS, px, py, gz + H_ + ph / 2, pw / 2 + 0.06, 0.22, ph / 2 + 0.06, pa, MAT_SIGNCASE)
        ptex, _ = _sign_tex(text, pw, ph, "box")
        pm = _sign_mat(ptex, 0.6)
        n1 = (-vy, vx)
        _quad(SIGNS, px, py, pw, gz + H_, gz + H_ + ph, pm, n1, 0.23)
        _quad(SIGNS, px, py, pw, gz + H_, gz + H_ + ph, pm, (-n1[0], -n1[1]), 0.23)
        npole += 1; PYLONS.append((px, py, text))


nwall = npole = 0; PYLONS = []
_bld_tree = STRtree([s_[1] for s_ in SIGN_BLD]) if SIGN_BLD else None
_used = {}
for v in _SURV:
    x, y = v["x"], v["y"]
    if not area.buffer(-2).contains(Point(x, y)): continue
    text = _SIGNS.get(v["name"])
    if not text or text in ("Band Room", "Choir Room", "Weight Room", "Cafeteria", "Orchestra Room"): continue
    q = Point(x, y)
    # the building: the one the point is in, else the nearest within 15 m
    best = None
    if _bld_tree is not None:
        for i in _bld_tree.query(q.buffer(15)):
            b_, pg_, g_, eave_ = SIGN_BLD[int(i)]
            d_ = pg_.distance(q)
            if d_ < 15 and (best is None or d_ < best[0]): best = (d_, b_, pg_, g_, eave_)
    if best is None:
        if v["cat"] in POLE_CATS and not roads.is_empty: _pylon(x, y, text, nearest_points(roads, q)[0])
        continue
    _, b_, pg_, g_, eave_ = best
    # facade: the outside edge facing the nearest road, nearest the business
    rn = nearest_points(roads, q)[0] if not roads.is_empty else None
    ring = list(pg_.exterior.coords); ccw = pg_.exterior.is_ccw
    cand = None
    for a_, c_ in zip(ring, ring[1:]):
        ex, ey = c_[0] - a_[0], c_[1] - a_[1]; L_ = math.hypot(ex, ey)
        if L_ < 3.0: continue
        nx, ny = (ey / L_, -ex / L_) if ccw else (-ey / L_, ex / L_)              # outward normal
        mx, my = (a_[0] + c_[0]) / 2, (a_[1] + c_[1]) / 2
        face = 1.0
        if rn is not None:
            tx, ty = rn.x - mx, rn.y - my; tl = math.hypot(tx, ty) or 1
            face = (nx * tx + ny * ty) / tl
        t_ = max(0.0, min(1.0, ((x - a_[0]) * ex + (y - a_[1]) * ey) / (L_ * L_)))
        dist = math.hypot(a_[0] + ex * t_ - x, a_[1] + ey * t_ - y)
        score = face * 2.0 - dist / 25.0 + min(L_, 20) / 40.0
        if cand is None or score > cand[0]: cand = (score, a_, (ex / L_, ey / L_), L_, (nx, ny), t_)
    if cand is None: continue
    _, a_, (ux, uy), L_, (nx, ny), t_ = cand
    # one sign per business: spread several signs on one wall apart
    slot = _used.setdefault((b_["id"], round(a_[0], 1), round(a_[1], 1)), [])
    sh = 1.25 if eave_ < 6 else 1.5
    sw = min(L_ * 0.85, max(3.0, min(16.0, len(text) * sh * 0.6)))
    cpos = max(sw / 2 + 0.3, min(L_ - sw / 2 - 0.3, t_ * L_))
    for _p in slot:
        if abs(cpos - _p) < sw: cpos = _p + sw + 0.6 if _p + sw * 1.5 + 0.6 < L_ else cpos
    if any(abs(cpos - _p) < sw * 0.8 for _p in slot): continue
    slot.append(cpos)
    style = "box" if _h(text, 3) % 2 else "letters"
    path, face = _sign_tex(text, sw, sh, style)
    mtl = _sign_mat(path, 0.6 if style == "box" else 1.2)
    zc = g_ + (min(eave_ - 0.9, 4.1) if eave_ < 9 else min(eave_ - 1.2, 9.0))
    zc = max(g_ + 2.9, zc)
    cx, cy = a_[0] + ux * cpos, a_[1] + uy * cpos
    ang = math.atan2(uy, ux)
    if style == "box":
        _box(SIGNS, cx + nx * 0.12, cy + ny * 0.12, zc, sw / 2, 0.11, sh / 2 + 0.03, ang, MAT_SIGNCASE)
        _quad(SIGNS, cx, cy, sw, zc - sh / 2, zc + sh / 2, mtl, (nx, ny), 0.24)
    else:
        _box(SIGNS, cx + nx * 0.07, cy + ny * 0.07, zc - sh * 0.05, sw * 0.47, 0.06, sh * 0.16, ang, MAT_RACEWAY)
        _quad(SIGNS, cx, cy, sw, zc - sh / 2, zc + sh / 2, mtl, (nx, ny), 0.15)
    nwall += 1
    if v["cat"] in POLE_CATS and rn is not None: _pylon(x, y, text, rn)
print("business signs: wall", nwall, "pylon", npole, [(round(a), round(b), t) for a, b, t in PYLONS][:12])

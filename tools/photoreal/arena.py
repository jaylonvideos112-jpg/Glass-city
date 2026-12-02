"""Indoor arena bowls (the inside of The Glasshouse, real Huntington Center), exec'd by build_downtown.py after
campus.py (shares its globals: SP sports batch, TZ, tris, plain_mat, glass, CAMPUSES). A campus JSON with an "arena"
key gets, inside its walls:
  "arena": {"centre": [x, y], "dir": [dx, dy] (rink length axis), "rink": [61, 26] (m), "corner_r": 8.5,
            "rows": 20, "row_d": 0.85, "row_h": 0.42, "aisle": 1.6 (gap boards -> first row), "inner": plan polygon the
            bowl must stay inside (the walls less the concourse), "seat": "#rrggbb", "suites": {"n": 22, "depth": 4.2},
            "board_z": 15.5 (scoreboard bottom above the floor), "lights": n}
Built: concrete event floor, the hockey rink (white ice, red centre and goal lines, blue lines, centre and face-off
circles and dots, creases), dasher boards with a yellow kick plate and white caps, see-through glass (taller behind the
goals), two goals, team benches and penalty boxes; the seating bowl as stepped rows (concrete treads, risers, a strip of
seat backs and cushions in the seat colour) following the rounded rink outline and clipped to the building, vomitory
gaps, the concourse floor at the top, the suite / club ring (glass fronts, lit rooms) along both sides above the bowl,
a centre-hung four-sided video board with LED faces, catwalk trusses, and area lights under the roof (there is no
daylight inside). Seat colour, suite count and the board size follow published figures where they exist (8,000 seats,
22 suites); the rest is estimated."""
from shapely.geometry import Polygon as _AP, Point as _APt, LineString as _AL, box as _Abox
import shapely.affinity as _Aaff


def _arena_mats(seat):
    return {"floor": plain_mat("ar_floor", "brushed_concrete", (0.55, 0.55, 0.54), 0.8, 0.0, 3.0),
            "ice": plain_mat("ar_ice", "", (0.88, 0.92, 0.95), 0.12, 0.0, 1.0),
            "red": plain_mat("ar_red", "", (0.7, 0.04, 0.04), 0.3, 0.0, 1.0),
            "blue": plain_mat("ar_blue", "", (0.03, 0.12, 0.55), 0.3, 0.0, 1.0),
            "crease": plain_mat("ar_crease", "", (0.35, 0.55, 0.85), 0.3, 0.0, 1.0),
            "board": plain_mat("ar_board", "", (0.92, 0.92, 0.9), 0.4, 0.0, 1.0),
            "kick": plain_mat("ar_kick", "", (0.85, 0.7, 0.05), 0.5, 0.0, 1.0),
            "glass": glass("ar_glass", (0.6, 0.65, 0.66), 0.02),
            "sglass": glass("ar_suite_glass", (0.05, 0.06, 0.065), 0.03),
            "net": plain_mat("ar_net", "", (0.9, 0.9, 0.9), 0.8, 0.0, 1.0),
            "tread": plain_mat("ar_tread", "concrete_pavement", (0.42, 0.42, 0.41), 0.7, 0.0, 1.5),
            "seat": plain_mat("ar_seat", "leather_white", tuple(min(1.0, c_ * 1.9) for c_ in _hexlin(seat)), 0.45, 0.0, 0.5, bump=0.35),
            "rail": plain_mat("ar_rail", "", (0.6, 0.62, 0.64), 0.3, 0.9, 1.0),
            "dark": plain_mat("ar_dark", "", (0.04, 0.04, 0.045), 0.6, 0.3, 1.0),
            "suite": plain_mat("ar_suite", "", (0.55, 0.5, 0.44), 0.8, 0.0, 1.0),
            "led": _led_mat(),
            "maple": _uv_mat("ar_maple", "laminate_floor", (1.02, 0.93, 0.8), 0.35, 0.45, coat=0.55),
            "paint": _uv_mat("ar_paint", "laminate_floor", (0.05, 0.14, 0.75), 0.4, 0.45, coat=0.55),
            "liner": plain_mat("ar_liner", "concrete_block_wall", (0.62, 0.62, 0.6), 0.85, 0.0, 2.0),
            "ceiling": plain_mat("ar_ceiling", "", (0.015, 0.015, 0.017), 0.8, 0.2, 1.0),
            "line": plain_mat("ar_line", "", (0.93, 0.93, 0.92), 0.35, 0.0, 1.0),
            "pad": plain_mat("ar_pad", "leather_white", (0.02, 0.06, 0.3), 0.6, 0.0, 0.5, bump=0.5),
            "rim": plain_mat("ar_rim", "", (0.62, 0.1, 0.005), 0.3, 0.15, 1.0),
            "rimdark": plain_mat("ar_rimdark", "", (0.04, 0.04, 0.04), 0.5, 0.6, 1.0),
            "cord": plain_mat("ar_cord", "", (0.93, 0.93, 0.92), 0.85, 0.0, 1.0),
            "bglass": _clear_glass("ar_backboard"),
            "cooler": plain_mat("ar_cooler", "", (0.9, 0.9, 0.88), 0.4, 0.0, 1.0),
            "ball": plain_mat("ar_ball", "leather_white", (0.95, 0.38, 0.1), 0.6, 0.0, 0.15, bump=0.8),
            "vomwall": plain_mat("ar_vomwall", "concrete_block_wall", (0.32, 0.33, 0.36), 0.8, 0.0, 1.5),
            "tunnel": plain_mat("ar_tunnel", "", (0.01, 0.01, 0.012), 0.9, 0.0, 1.0),
            "exit": _led_mat(),
            "sofa": plain_mat("ar_sofa", "leather_white", (0.12, 0.12, 0.14), 0.6, 0.0, 0.4, bump=0.5),
            "counter": plain_mat("ar_counter", "white_sandstone_bricks", (0.35, 0.33, 0.32), 0.4, 0.0, 1.5),
            "shutter": plain_mat("ar_shutter", "", (0.6, 0.61, 0.63), 0.35, 0.9, 1.0),
            "warm": _warm_mat(),
            "alum": plain_mat("ar_alum", "", (0.7, 0.72, 0.74), 0.3, 0.9, 1.0),
            "std": plain_mat("ar_std", "", (0.03, 0.03, 0.035), 0.4, 0.7, 1.0),
            "chair": plain_mat("ar_chair", "leather_white", (0.03, 0.06, 0.18), 0.6, 0.0, 0.35, bump=0.6)}


def _uv_mat(name, tex, tint, rough_k, bump=0.6, coat=0.0):
    """textured material read through the mesh UVs (planks follow the court), roughness map scaled by rough_k"""
    m = bpy.data.materials.new(name); m.use_nodes = True; nt_ = m.node_tree; b = nt_.nodes["Principled BSDF"]
    col, rs, nrm = surface(nt_, tex, tint, 1.0, 0.5, 0.0, uv=True, bump=bump)
    mul = nt_.nodes.new("ShaderNodeMath"); mul.operation = "MULTIPLY"; mul.inputs[1].default_value = rough_k
    nt_.links.new(rs, mul.inputs[0]); nt_.links.new(mul.outputs[0], b.inputs["Roughness"])
    nt_.links.new(col, b.inputs["Base Color"])
    if nrm: nt_.links.new(nrm, b.inputs["Normal"])
    if coat: b.inputs["Coat Weight"].default_value = coat; b.inputs["Coat Roughness"].default_value = 0.05
    return m


def _img_emit(name, path, strength=1.2):
    m = bpy.data.materials.new(name); m.use_nodes = True; nt_ = m.node_tree; b = nt_.nodes["Principled BSDF"]
    tx = nt_.nodes.new("ShaderNodeTexImage"); tx.image = bpy.data.images.load(path)
    nt_.links.new(tx.outputs["Color"], b.inputs["Base Color"]); nt_.links.new(tx.outputs["Color"], b.inputs["Emission Color"])
    b.inputs["Emission Strength"].default_value = strength; b.inputs["Roughness"].default_value = 0.4
    return m


def _flat_poly_uv(m, geom, z, c, u, v, scale):
    for p in polys(geom):
        for t in tris(p):
            (ax, ay), (bx, by), (cx_, cy_) = t
            if (bx - ax) * (cy_ - ay) - (by - ay) * (cx_ - ax) < 0: t = [t[0], t[2], t[1]]
            UV = [(((x - c[0]) * u[0] + (y - c[1]) * u[1]) / scale, ((x - c[0]) * v[0] + (y - c[1]) * v[1]) / scale) for x, y in t]
            SP.add(m, [(x, y, z) for x, y in t], [[0, 1, 2]], [UV])


def _clear_glass(name):
    """tempered glass you can see through (backboards)"""
    m = bpy.data.materials.new(name); m.use_nodes = True; b = m.node_tree.nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value = (0.9, 0.96, 0.95, 1); b.inputs["Roughness"].default_value = 0.02
    b.inputs["Transmission Weight"].default_value = 1.0; b.inputs["IOR"].default_value = 1.52
    return m


def _warm_mat():
    m = bpy.data.materials.new("ar_warm_light"); m.use_nodes = True; b = m.node_tree.nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value = (1, 0.9, 0.75, 1); b.inputs["Emission Color"].default_value = (1, 0.88, 0.7, 1)
    b.inputs["Emission Strength"].default_value = 6.0
    return m


def _led_mat():
    m = bpy.data.materials.new("ar_led"); m.use_nodes = True; b = m.node_tree.nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value = (0.02, 0.05, 0.12, 1)
    b.inputs["Emission Color"].default_value = (0.25, 0.45, 0.9, 1); b.inputs["Emission Strength"].default_value = 1.5
    return m


def _flat_poly(m, geom, z):
    for p in polys(geom):
        for t in tris(p):
            (ax, ay), (bx, by), (cx_, cy_) = t
            if (bx - ax) * (cy_ - ay) - (by - ay) * (cx_ - ax) < 0: t = [t[0], t[2], t[1]]
            SP.add(m, [(x, y, z) for x, y in t], [[0, 1, 2]])


def _wall_line(m, pts, z0, z1):
    for (ax, ay), (bx, by) in zip(pts, pts[1:]):
        SP.add(m, [(ax, ay, z0), (bx, by, z0), (bx, by, z1), (ax, ay, z1)], [[0, 1, 2, 3]])


def _rrect(c, u, v, L, W, r):
    """rounded rectangle, length L along u, width W along v, corner radius r (plan polygon)"""
    core = _Abox(-L / 2 + r, -W / 2 + r, L / 2 - r, W / 2 - r).buffer(r, quad_segs=8)
    a = math.degrees(math.atan2(u[1], u[0]))
    return _Aaff.translate(_Aaff.rotate(core, a, origin=(0, 0)), c[0], c[1])


def _on(boundary, pts, tol=0.08):
    """split a coordinate list into runs whose points lie on the given boundary"""
    runs, cur = [], []
    for p in pts:
        if boundary.distance(_APt(p)) < tol: cur.append(p)
        else:
            if len(cur) > 1: runs.append(cur)
            cur = []
    if len(cur) > 1: runs.append(cur)
    return runs


def build_arena(C):
    A = C["arena"]; MA = _arena_mats(A.get("seat", "#1d4fa8"))
    c = A["centre"]; d = A["dir"]; n_ = math.hypot(*d); u = (d[0] / n_, d[1] / n_); v = (-u[1], u[0])
    L, W = A.get("rink", [61.0, 26.0]); R = A.get("corner_r", 8.5)
    G = min(TZ(*_c_poly(b).centroid.coords[0]) for b in C["blocks"])
    inner = _AP(A["inner"]).buffer(0)
    W_ = lambda a, b: (c[0] + u[0] * a + v[0] * b, c[1] + u[1] * a + v[1] * b)
    # event floor across the whole bowl footprint
    _flat_poly(MA["floor"], inner, G + 0.02)
    rink = _rrect(c, u, v, L, W, R)
    CHAIR_FILL[0] = A.get("crowd", 0.0)
    if A.get("mode", "hockey") == "basketball":
        build_court(A, MA, c, u, v, G, W_)
        # basketball set-up: the retractable lower rows roll out over the rink, so the bowl starts at the court
        A2 = dict(A); A2["rows"] = A.get("rows", 20) + 4; A2["aisle"] = 1.2
        _seating(A2, MA, c, u, v, G, W_, _rrect(c, u, v, 38.0, 24.5, 3.0), inner, 38.0, 24.5)
    else:
        build_rink(A, MA, c, u, v, G, W_, rink, L, W, R)
        _seating(A, MA, c, u, v, G, W_, rink, inner, L, W)
    if A.get("crowd", 0.0) > 0 and os.environ.get("GC_NO_CROWD") != "1": _place_crowd(G)


def _line_geom(g, w=0.05):
    return g.buffer(w / 2, cap_style="flat") if g.geom_type in ("LineString", "MultiLineString", "LinearRing") else (g.exterior.buffer(w / 2) if hasattr(g, "exterior") else g.buffer(w / 2))


def _seat_back(m, x, y, s, f, z0, z1, hw=0.225, rake=0.09, bow=0.03, th=0.035):
    """molded seat back: leans back by rake at the top, bowed (curved) across its width, rounded top corners"""
    n = 7; V = []; F = []
    for k in range(n + 1):
        t = -1 + 2 * k / n; a = t * hw * (0.92 if k in (0, n) else 1.0); cb = bow * (1 - t * t)
        for zz, back in ((z0, 0.0), (z1 - (0.03 if k in (0, n) else 0.0), rake)):
            for d in (0.0, -th):
                V.append((x + s[0] * a + f[0] * (d - back + cb), y + s[1] * a + f[1] * (d - back + cb), zz))
    for k in range(n):
        o, q = k * 4, (k + 1) * 4
        F += [[o, q, q + 1, o + 1], [o + 2, o + 3, q + 3, q + 2], [o + 1, q + 1, q + 3, o + 3], [o, o + 2, q + 2, q]]
    F += [[0, 1, 3, 2], [n * 4, n * 4 + 2, n * 4 + 3, n * 4 + 1]]
    SP.add(m, V, F)


def _quad_uv(m, p, n, hw, z0, z1):
    """a picture quad centred on p facing outward normal n (reads the right way round from the front)"""
    r = (-n[1], n[0]); a = (p[0] - r[0] * hw, p[1] - r[1] * hw); b = (p[0] + r[0] * hw, p[1] + r[1] * hw)
    SP.add(m, [(a[0], a[1], z0), (b[0], b[1], z0), (b[0], b[1], z1), (a[0], a[1], z1)], [[0, 1, 2, 3]], [[(0, 0), (1, 0), (1, 1), (0, 1)]])


_BOARD = {}


def _board_images(A):
    """the video board and ribbon pictures: team logo, a pre-game score line, game-night messages (no sponsors:
    real or made-up brand names are the owner's to pick)"""
    if _BOARD: return _BOARD
    from PIL import Image as _I, ImageDraw as _D, ImageFont as _F
    out = os.path.join(WORK, "photoreal", "signs"); os.makedirs(out, exist_ok=True)
    fb = "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"
    lp = os.path.join(REPO, "assets", "logos", A.get("logo", "glasscity_fishmen.png"))
    logo = _I.open(lp).convert("RGBA") if os.path.exists(lp) else None
    def board(w, h, path):
        im = _I.new("RGB", (w, h), (4, 10, 30)); d = _D.Draw(im)
        for y in range(h): d.line([(0, y), (w, y)], fill=(4 + y * 14 // h, 12 + y * 30 // h, 40 + y * 60 // h))
        if logo:
            L_ = logo.resize((int(h * 0.55), int(h * 0.55))); im.paste(L_, ((w - L_.width) // 2, int(h * 0.06)), L_)
        f1 = _F.truetype(fb, int(h * 0.11)); f2 = _F.truetype(fb, int(h * 0.16))
        d.rectangle([0, int(h * 0.66), w, h], fill=(2, 6, 18))
        d.text((w * 0.22, h * 0.7), "FISHMEN", font=f1, fill=(235, 240, 250), anchor="ma")
        d.text((w * 0.78, h * 0.7), "VISITORS", font=f1, fill=(235, 240, 250), anchor="ma")
        d.text((w * 0.22, h * 0.82), "0", font=f2, fill=(255, 200, 40), anchor="ma")
        d.text((w * 0.78, h * 0.82), "0", font=f2, fill=(255, 200, 40), anchor="ma")
        d.text((w * 0.5, h * 0.74), "1ST", font=f1, fill=(200, 210, 230), anchor="ma")
        d.text((w * 0.5, h * 0.86), "12:00", font=f1, fill=(255, 80, 60), anchor="ma")
        im.save(path); return path
    def ribbon(path):
        w, h = 1800, 200; im = _I.new("RGB", (w, h), (8, 30, 110)); d = _D.Draw(im); f = _F.truetype(fb, 96)
        d.text((40, h / 2), "LET'S GO FISH", font=f, fill=(240, 244, 255), anchor="lm")
        d.text((w - 40, h / 2), "GLASS CITY", font=f, fill=(190, 200, 215), anchor="rm")
        im.save(path); return path
    _BOARD["side"] = _img_emit("ar_board_side", board(1320, 800, os.path.join(out, "arena_board_side.png")), 1.6)
    _BOARD["end"] = _img_emit("ar_board_end", board(920, 800, os.path.join(out, "arena_board_end.png")), 1.6)
    _BOARD["ribbon"] = _img_emit("ar_ribbon", ribbon(os.path.join(out, "arena_ribbon.png")), 1.4)
    def under(path):
        w, h = 1400, 260; im = _I.new("RGB", (w, h), (6, 18, 70)); d = _D.Draw(im); f = _F.truetype(fb, 150)
        d.text((w / 2, h / 2), "FISHMEN", font=f, fill=(240, 244, 255), anchor="mm"); im.save(path); return path
    _BOARD["under"] = _img_emit("ar_under", under(os.path.join(out, "arena_under.png")), 1.4)
    return _BOARD


_TEX2 = {}
CROWD_SPOTS = []
CHAIR_FILL = [0.0]                     # (x, y, floor z, facing x, facing y) of every occupied seat / chair


def _crowd_sources():
    """the game's twelve generated townspeople (assets/models/char_[mf]1-6.glb, from the owner's Schoolyard add-on),
    each frozen at frame 30 of its own "sit" mocap clip and baked to one static mesh, so thousands of seated fans
    can be instanced cheaply. Returns [(collection, pelvis xy offset)]"""
    out = []
    keep = set(bpy.data.objects)
    for nm in ["char_m%d" % i for i in range(1, 7)] + ["char_f%d" % i for i in range(1, 7)]:
        p = os.path.join(REPO, "assets", "models", nm + ".glb")
        if not os.path.exists(p): continue
        before = set(bpy.data.objects)
        bpy.ops.import_scene.gltf(filepath=p)
        new = [o for o in bpy.data.objects if o not in before]
        arm = next((o for o in new if o.type == "ARMATURE"), None)
        if arm is None or "sit" not in bpy.data.actions: continue
        if not arm.animation_data: arm.animation_data_create()
        arm.animation_data.action = bpy.data.actions["sit"]
        bpy.context.scene.frame_set(30); bpy.context.view_layer.update()
        pel = arm.matrix_world @ arm.pose.bones["pelvis"].head
        dg = bpy.context.evaluated_depsgraph_get()
        c = bpy.data.collections.new("src_fan_" + nm)
        for o in new:
            if o.type != "MESH" or o.name.startswith("Icosphere"): continue
            ev = o.evaluated_get(dg); me = bpy.data.meshes.new_from_object(ev, preserve_all_data_layers=False, depsgraph=dg)
            me.transform(o.matrix_world)
            ob = bpy.data.objects.new("fan_" + nm + "_" + o.name, me); c.objects.link(ob)
        for o in new:
            for uc in list(o.users_collection): uc.objects.unlink(o)
        out.append((c, (pel.x, pel.y, pel.z)))
    bpy.context.scene.frame_set(1)
    return out


def _place_crowd(G):
    if not CROWD_SPOTS: return
    srcs = _crowd_sources()
    if not srcs: print("crowd: no character models"); return
    holder = bpy.data.collections.new("crowd"); bpy.context.scene.collection.children.link(holder)
    for i, (x, y, z, fx, fy) in enumerate(CROWD_SPOTS):
        h_ = shash((round(x, 2), round(y, 2), 7))
        c, (px, py, pz) = srcs[h_ % len(srcs)]
        rot = math.atan2(fy, fx) - math.pi / 2 + ((h_ >> 8) % 100 - 50) / 50.0 * 0.15
        cr, sr = math.cos(rot), math.sin(rot); sc = 0.96 + ((h_ >> 4) % 9) * 0.01
        ox, oy = cr * px * sc - sr * py * sc, sr * px * sc + cr * py * sc            # put the pelvis over the seat pan
        e = bpy.data.objects.new("fan", None); e.instance_type = "COLLECTION"; e.instance_collection = c
        e.location = (x - ox - fx * 0.05, y - oy - fy * 0.05, z + 0.62 - pz * sc); e.rotation_euler = (0, 0, rot); e.scale = (sc, sc, sc)
        holder.objects.link(e)
    print("crowd", len(CROWD_SPOTS), "fans from", len(srcs), "models")


def _tex_images():
    """small pictures the arena props use: net mesh, backboard markings, shot clock, scorer's table LED face"""
    if _TEX2: return _TEX2
    from PIL import Image as _I, ImageDraw as _D, ImageFont as _F
    out = os.path.join(WORK, "photoreal", "signs"); os.makedirs(out, exist_ok=True)
    fb = "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"
    # net: white nylon diamond mesh on transparent
    im = _I.new("RGBA", (256, 256), (0, 0, 0, 0)); d = _D.Draw(im)
    for k in range(-4, 5):
        d.line([(k * 64, 0), (k * 64 + 256, 256)], fill=(245, 245, 245, 255), width=7)
        d.line([(k * 64 + 256, 0), (k * 64, 256)], fill=(245, 245, 245, 255), width=7)
    im.save(os.path.join(out, "ar_net.png"))
    # backboard: 2 in white border and the 24 x 18 in shooter's square, transparent elsewhere (72 x 42 in board)
    W, H = 1440, 840; im = _I.new("RGBA", (W, H), (0, 0, 0, 0)); d = _D.Draw(im); px = W / 72.0
    d.rectangle([0, 0, W - 1, H - 1], outline=(250, 250, 250, 255), width=int(2 * px))
    sq_l, sq_r = (W - 24 * px) / 2, (W + 24 * px) / 2; sq_b = H - 6 * px; sq_t = sq_b - 18 * px
    d.rectangle([sq_l, sq_t, sq_r, sq_b], outline=(250, 250, 250, 255), width=int(2 * px))
    im.save(os.path.join(out, "ar_backboard.png"))
    # shot clock: red 24 and the game clock in amber on black
    im = _I.new("RGB", (800, 260), (6, 6, 8)); d = _D.Draw(im)
    d.text((140, 130), "24", font=_F.truetype(fb, 200), fill=(255, 40, 30), anchor="mm")
    d.text((560, 130), "12:00", font=_F.truetype(fb, 120), fill=(255, 170, 30), anchor="mm")
    im.save(os.path.join(out, "ar_shotclock.png"))
    # scorer's table face: navy LED with the team name either side of the logo
    im = _I.new("RGB", (2400, 180), (6, 18, 70)); d = _D.Draw(im); f = _F.truetype(fb, 96)
    for x in range(0, 2400, 4): d.line([(x, 0), (x, 180)], fill=(4, 14, 58))
    d.text((600, 90), "GLASS CITY", font=f, fill=(235, 240, 255), anchor="mm"); d.text((1800, 90), "FISHMEN", font=f, fill=(235, 240, 255), anchor="mm")
    lp = os.path.join(REPO, "assets", "logos", "glasscity_fishmen.png")
    if os.path.exists(lp):
        L_ = _I.open(lp).convert("RGBA").resize((170, 170)); im.paste(L_, (1115, 5), L_)
    im.save(os.path.join(out, "ar_table.png"))
    def alpha_mat(name, path, rough=0.5):
        m = bpy.data.materials.new(name); m.use_nodes = True; nt_ = m.node_tree; b = nt_.nodes["Principled BSDF"]
        tx = nt_.nodes.new("ShaderNodeTexImage"); tx.image = bpy.data.images.load(path)
        nt_.links.new(tx.outputs["Color"], b.inputs["Base Color"]); nt_.links.new(tx.outputs["Alpha"], b.inputs["Alpha"])
        b.inputs["Roughness"].default_value = rough
        return m
    _TEX2["net"] = alpha_mat("ar_netmesh", os.path.join(out, "ar_net.png"), 0.8)
    _TEX2["board"] = alpha_mat("ar_bbmark", os.path.join(out, "ar_backboard.png"), 0.3)
    _TEX2["clock"] = _img_emit("ar_shotclock", os.path.join(out, "ar_shotclock.png"), 2.0)
    _TEX2["table"] = _img_emit("ar_tableled", os.path.join(out, "ar_table.png"), 1.5)
    return _TEX2


def _beam(m, p0, p1, side, hw, hh):
    """a straight box beam from p0 to p1 (3D points); side = horizontal unit vector across the beam"""
    dx, dy, dz = p1[0] - p0[0], p1[1] - p0[1], p1[2] - p0[2]; L = math.sqrt(dx * dx + dy * dy + dz * dz) or 1
    a = (dx / L, dy / L, dz / L); sx, sy = side
    up = (a[1] * 0 - a[2] * sy, a[2] * sx - a[0] * 0, a[0] * sy - a[1] * sx)      # a x side
    un = math.sqrt(sum(c_ * c_ for c_ in up)) or 1; up = tuple(c_ / un for c_ in up)
    V = []
    for p in (p0, p1):
        for i, j in ((-1, -1), (1, -1), (1, 1), (-1, 1)):
            V.append((p[0] + sx * hw * i + up[0] * hh * j, p[1] + sy * hw * i + up[1] * hh * j, p[2] + up[2] * hh * j))
    SP.add(m, V, [[0, 1, 2, 3], [4, 7, 6, 5], [0, 4, 5, 1], [1, 5, 6, 2], [2, 6, 7, 3], [3, 7, 4, 0]])


def _tube(m, p0, p1, r, n=8):
    """a round tube from p0 to p1 (3D), n sides, open ends"""
    dx, dy, dz = p1[0] - p0[0], p1[1] - p0[1], p1[2] - p0[2]; L = math.sqrt(dx * dx + dy * dy + dz * dz)
    if L < 1e-6: return
    a = (dx / L, dy / L, dz / L)
    h = (1.0, 0.0, 0.0) if abs(a[0]) < 0.9 else (0.0, 1.0, 0.0)
    e1 = (a[1] * h[2] - a[2] * h[1], a[2] * h[0] - a[0] * h[2], a[0] * h[1] - a[1] * h[0]); l1 = math.sqrt(sum(q * q for q in e1)); e1 = tuple(q / l1 for q in e1)
    e2 = (a[1] * e1[2] - a[2] * e1[1], a[2] * e1[0] - a[0] * e1[2], a[0] * e1[1] - a[1] * e1[0])
    V = []
    for p in (p0, p1):
        for k in range(n):
            t = 2 * math.pi * k / n; c_, s_ = math.cos(t) * r, math.sin(t) * r
            V.append((p[0] + e1[0] * c_ + e2[0] * s_, p[1] + e1[1] * c_ + e2[1] * s_, p[2] + e1[2] * c_ + e2[2] * s_))
    SP.add(m, V, [[k, (k + 1) % n, n + (k + 1) % n, n + k] for k in range(n)])


def _knot(m, p, r):
    """a small knot: an octahedron-ish blob"""
    x, y, z = p
    V = [(x + r, y, z), (x - r, y, z), (x, y + r, z), (x, y - r, z), (x, y, z + r * 0.8), (x, y, z - r * 0.8)]
    SP.add(m, V, [[0, 2, 4], [2, 1, 4], [1, 3, 4], [3, 0, 4], [2, 0, 5], [1, 2, 5], [3, 1, 5], [0, 3, 5]])


def _ring(m, cx, cy, z, r, tube, n=24):
    """a torus-like rim: n short tube segments round a circle"""
    for k in range(n):
        a0, a1 = 2 * math.pi * k / n, 2 * math.pi * (k + 1) / n
        p0 = (cx + r * math.cos(a0), cy + r * math.sin(a0), z); p1 = (cx + r * math.cos(a1), cy + r * math.sin(a1), z)
        am = (a0 + a1) / 2
        _beam(m, p0, p1, (math.cos(am), math.sin(am)), tube, tube)


def _basket(A, MA, W_, u, v, G, s_, hl):
    """a portable arena basket unit, NBA-style: wheeled base with wraparound padding, padded upright, a raked boom out
    over the court, glass backboard 72 x 42 in with its white border and shooter's square, padded bottom and side
    edges, breakaway rim with a flange plate and net hooks, a nylon net, and the shot clock / game clock unit on top"""
    T = _tex_images()
    X = lambda x: s_ * x                                   # court frame: +x toward this baseline
    P3 = lambda x, y, z: (*W_(X(x), y), G + z)
    ex = (s_ * u[0], s_ * u[1])                            # toward the baseline
    board_x = hl - 1.22; bx = hl - 1.575
    # base: wheeled steel carriage under a padded shell (navy pad, team colour)
    _box(MA["pad"], *W_(X(hl + 3.1), 0), u, v, 1.45, 1.05, G + 0.12, G + 1.05)
    _box(MA["pad"], *W_(X(hl + 1.55), 0), u, v, 0.25, 0.95, G + 0.12, G + 0.75)                        # sloped nose (front pad)
    for wx in (hl + 2.0, hl + 4.2):
        for wy in (-0.85, 0.85): _cyl(MA["dark"], *W_(X(wx), wy), 0.09, G + 0.08, G + 0.16, 10)          # casters
    _box(MA["std"], *W_(X(hl + 3.1), 0), u, v, 1.4, 1.0, G + 0.08, G + 0.13)                           # carriage plate
    # upright and raked boom, both padded
    _box(MA["pad"], *W_(X(hl + 2.55), 0), u, v, 0.22, 0.22, G + 1.05, G + 3.25)
    _beam(MA["pad"], P3(hl + 2.55, 0, 3.15), P3(board_x + 0.4, 0, 3.5), (v[0], v[1]), 0.17, 0.17)      # boom (pad wrapped)
    _beam(MA["std"], P3(board_x + 0.4, 0, 3.5), P3(board_x + 0.03, 0, 3.45), (v[0], v[1]), 0.05, 0.05)  # bracket to the board
    _beam(MA["std"], P3(hl + 2.55, 0, 2.2), P3(board_x + 0.45, 0, 3.32), (v[0], v[1]), 0.035, 0.035)    # diagonal brace
    # backboard: tempered glass in a thin aluminium frame, markings decal, padded bottom and lower sides
    gz0, gz1 = 2.9, 3.97
    _box(MA["bglass"], *W_(X(board_x), 0), u, v, 0.012, 0.915, G + gz0, G + gz1)
    _box(MA["alum"], *W_(X(board_x - 0.02), 0), u, v, 0.02, 0.93, G + gz1, G + gz1 + 0.02)
    face = W_(X(board_x - 0.014), 0)
    _quad_uv(T["board"], face, (-ex[0], -ex[1]), 0.915, G + gz0, G + gz1)
    _box(MA["pad"], *W_(X(board_x), 0), u, v, 0.05, 0.95, G + gz0 - 0.07, G + gz0 + 0.03)                # bottom pad
    for sy in (-1, 1): _box(MA["pad"], *W_(X(board_x), sy * 0.94), u, v, 0.05, 0.03, G + gz0, G + gz0 + 0.38)
    # shot clock / game clock unit on top of the board, a face toward each end of the court
    _box(MA["dark"], *W_(X(board_x + 0.05), 0), u, v, 0.12, 0.62, G + gz1 + 0.03, G + gz1 + 0.33)
    _quad_uv(T["clock"], W_(X(board_x - 0.075), 0), (-ex[0], -ex[1]), 0.58, G + gz1 + 0.06, G + gz1 + 0.3)
    _quad_uv(T["clock"], W_(X(board_x + 0.175), 0), ex, 0.58, G + gz1 + 0.06, G + gz1 + 0.3)
    _box(MA["red"], *W_(X(board_x - 0.02), 0), u, v, 0.02, 0.9, G + gz1 + 0.34, G + gz1 + 0.37)          # red light strip
    # breakaway rim (NBA spec): 18 in inside diameter ring of 5/8 in steel rod, 10 ft up, front of the ring 6 in off the
    # glass; a bolted mounting plate on the board, the spring-loaded breakaway housing with its cover, two support
    # braces under the ring, twelve welded net hooks, and a real corded net (12 loops, diamond mesh, tapered)
    cx, cy = W_(X(bx), 0); zr = G + 3.05; R_in = 0.2286; tr = 0.0079
    tb = (-ex[0], -ex[1])                                                           # board -> court direction
    _box(MA["rim"], *W_(X(board_x - 0.018), 0), u, v, 0.008, 0.15, zr - 0.13, zr + 0.06)      # mounting plate
    for a_ in (-0.1, 0.1):
        for z_ in (zr - 0.09, zr + 0.02):
            bx_, by_ = W_(X(board_x - 0.024), a_); _tube(MA["std"], (bx_, by_, z_), (bx_ + tb[0] * 0.012, by_ + tb[1] * 0.012, z_), 0.009, 8)   # bolts
    _box(MA["rim"], *W_(X(board_x - 0.085), 0), u, v, 0.06, 0.085, zr - 0.075, zr + 0.025)     # breakaway housing
    _box(MA["rimdark"], *W_(X(board_x - 0.085), 0), u, v, 0.062, 0.06, zr - 0.08, zr - 0.07)    # spring cover seam
    _box(MA["rim"], *W_(X(board_x - 0.16), 0), u, v, 0.03, 0.06, zr - 0.012, zr + 0.012)       # ring yoke
    for s_ in (-1, 1):                                                              # support braces under the ring
        p0 = (*W_(X(board_x - 0.12), s_ * 0.06), zr - 0.07); p1 = (*W_(X(bx + 0.12), s_ * 0.17), zr - tr)
        _tube(MA["rim"], p0, p1, 0.006, 8)
    n_ = 48
    ring = [(cx + (R_in + tr) * math.cos(2 * math.pi * k / n_), cy + (R_in + tr) * math.sin(2 * math.pi * k / n_), zr) for k in range(n_ + 1)]
    for p0, p1 in zip(ring, ring[1:]): _tube(MA["rim"], p0, p1, tr, 8)
    hooks = []
    for k in range(12):                                                             # net hooks: small loops under the ring
        a = 2 * math.pi * (k + 0.5) / 12; hx, hy = cx + (R_in + tr) * math.cos(a), cy + (R_in + tr) * math.sin(a)
        ca, sa = math.cos(a), math.sin(a); tx, ty = -sa, ca
        loop = [(hx + tx * 0.012 * math.cos(t) + ca * 0.004, hy + ty * 0.012 * math.cos(t) + sa * 0.004, zr - tr - 0.012 - 0.012 * math.sin(t)) for t in [math.pi * q / 6 for q in range(7)]]
        for p0, p1 in zip(loop, loop[1:]): _tube(MA["rim"], p0, p1, 0.0025, 5)
        hooks.append((hx, hy, zr - tr - 0.02))
    # the net, NBA pattern: 12 loops on the hooks; from each loop two cords run down and are knotted to the neighbours'
    # cords, making rows of diamonds that shrink as the net tapers (18 in across at the rim, about 11 in at the bottom,
    # about 18 in long); seven knot rows, a small knot at every crossing, cords sagging slightly between knots, and
    # an open bottom: the last row of diamonds hangs as a zigzag of free loops (no hem)
    levels = [(zr - 0.022, R_in + 0.004), (zr - 0.085, 0.218), (zr - 0.155, 0.203), (zr - 0.23, 0.186), (zr - 0.305, 0.17), (zr - 0.375, 0.156), (zr - 0.44, 0.145), (zr - 0.49, 0.14)]
    pts = []
    for j, (z_, r_) in enumerate(levels):
        off = 0.5 if j % 2 == 0 else 0.0
        pts.append([(cx + r_ * math.cos(2 * math.pi * (k + off) / 12), cy + r_ * math.sin(2 * math.pi * (k + off) / 12), z_) for k in range(12)])
    def cord(p, q):                                                     # a cord with a little sag in the middle
        mid = ((p[0] + q[0]) / 2, (p[1] + q[1]) / 2, (p[2] + q[2]) / 2 - 0.004)
        _tube(MA["cord"], p, mid, 0.0026, 5); _tube(MA["cord"], mid, q, 0.0026, 5)
    for k in range(12):                                                 # loops round the hooks down to the first knots
        hx, hy, hz = hooks[k]; cord((hx, hy, hz + 0.008), pts[0][k])
    for j in range(len(levels) - 1):
        for k in range(12):
            a0 = pts[j][k]
            if j % 2 == 0: b1, b2 = pts[j + 1][k], pts[j + 1][(k + 1) % 12]
            else: b1, b2 = pts[j + 1][k], pts[j + 1][(k - 1) % 12]
            cord(a0, b1); cord(a0, b2)
    for j in range(1, len(levels) - 1):                                 # knots at every crossing
        for p in pts[j]: _knot(MA["cord"], p, 0.0065)


def build_court(A, MA, c, u, v, G, W_):
    """basketball floor (the Fishmen's): maple hardwood with a royal-blue apron and keys, white lines (NBA sizes: 94 x 50 ft,
    16 ft lane, 23 ft 9 in arc, 22 ft corners), the team logo at centre court, stanchion baskets with glass backboards,
    the scorer's table and team chairs on one side, two rows of courtside chairs round the rest"""
    CL, CW = 28.65, 15.24; hl, hw = CL / 2, CW / 2
    P_ = lambda pts: _AP([W_(a, b) for a, b in pts])
    rect = lambda x0, y0, x1, y1: P_([(x0, y0), (x1, y0), (x1, y1), (x0, y1)])
    floor = rect(-hl - 4.0, -hw - 4.0, hl + 4.0, hw + 4.0)
    _flat_poly_uv(MA["maple"], floor, G + 0.08, c, u, v, 2.4)
    apron = floor.difference(rect(-hl, -hw, hl, hw))
    _flat_poly_uv(MA["paint"], apron, G + 0.085, c, u, v, 2.4)
    lines = [rect(-hl, -hw, hl, hw).exterior, _AL([W_(0, -hw), W_(0, hw)]), _APt(*W_(0, 0)).buffer(1.83, quad_segs=24).exterior,
             _APt(*W_(0, 0)).buffer(0.61, quad_segs=16).exterior]
    for s_ in (-1, 1):
        bx = s_ * (hl - 1.575)                                   # basket centre 5 ft 3 in from the baseline
        key = rect(s_ * hl, -2.44, s_ * (hl - 5.79), 2.44)
        _flat_poly_uv(MA["paint"], key, G + 0.087, c, u, v, 2.4)
        lines.append(key.exterior)
        lines.append(_APt(*W_(s_ * (hl - 5.79), 0)).buffer(1.83, quad_segs=24).exterior.intersection(rect(s_ * (hl - 5.79), -3, s_ * (hl - 5.79 - 2), 3)))
        arc = _APt(*W_(bx, 0)).buffer(7.24, quad_segs=48).exterior.intersection(rect(s_ * (hl - 4.27), -6.71, -s_ * 2, 6.71))
        lines.append(arc)
        for t in (-1, 1): lines.append(_AL([W_(s_ * hl, t * 6.71), W_(s_ * (hl - 4.27), t * 6.71)]))
        lines.append(_APt(*W_(bx, 0)).buffer(1.22, quad_segs=24).exterior.intersection(rect(bx, -1.3, bx - s_ * 1.3, 1.3)))
        for k in (2.13, 3.05, 3.96, 4.88):                           # lane-space marks
            for t in (-1, 1): lines.append(_AL([W_(s_ * (hl - k), t * 2.44), W_(s_ * (hl - k), t * 2.6)]))
        _basket(A, MA, W_, u, v, G, s_, hl)
    for g in lines:
        if not g.is_empty: _flat_poly(MA["line"], _line_geom(g), G + 0.09)
    # centre-court logo
    lp = os.path.join(REPO, "assets", "logos", A.get("logo", "glasscity_fishmen.png"))
    if os.path.exists(lp):
        m = bpy.data.materials.new("ar_logo"); m.use_nodes = True; nt_ = m.node_tree
        tx = nt_.nodes.new("ShaderNodeTexImage"); tx.image = bpy.data.images.load(lp); b_ = nt_.nodes["Principled BSDF"]
        nt_.links.new(tx.outputs["Color"], b_.inputs["Base Color"]); nt_.links.new(tx.outputs["Alpha"], b_.inputs["Alpha"])
        b_.inputs["Roughness"].default_value = 0.3
        r_ = 2.3; Q = [W_(r_, r_), W_(-r_, r_), W_(-r_, -r_), W_(r_, -r_)]          # reads from the side opposite the scorer's table (the TV side)
        SP.add(m, [(x, y, G + 0.095) for x, y in Q], [[0, 1, 2, 3]], [[(0, 0), (1, 0), (1, 1), (0, 1)]])
    # scorer's table on the -v side: black top, LED face with the team name and logo, monitors, chairs behind
    T = _tex_images()
    ty = -hw - 2.2
    _box(MA["dark"], *W_(0, ty), u, v, 5.0, 0.42, G + 0.08, G + 0.74)
    _box(MA["std"], *W_(0, ty - 0.05), u, v, 5.08, 0.52, G + 0.74, G + 0.78)                          # table top
    _quad_uv(T["table"], W_(0, ty + 0.425), (v[0], v[1]), 5.0, G + 0.12, G + 0.7)
    for k in range(-4, 5):
        if k == 0: continue
        mx, my = W_(k * 1.05, ty - 0.12)
        _beam(MA["dark"], (mx, my, G + 0.8), (mx, my, G + 1.12), (u[0], u[1]), 0.24, 0.012)            # monitor
        _box(MA["std"], *W_(k * 1.05, ty - 0.2), u, v, 0.06, 0.06, G + 0.78, G + 0.82)                    # stand
        _chair(MA, *W_(k * 1.05, ty - 0.9), (v[0], v[1]), G, low=False)
    for s_ in (-1, 1):
        for k in range(14):                                       # team benches: padded chairs either side of the table
            _chair(MA, *W_(s_ * (6.0 + k * 0.62), -hw - 3.2), (v[0], v[1]), G)
        for k in range(3):                                        # water coolers and a ball rack behind each bench
            _cyl(MA["cooler"], *W_(s_ * (6.3 + k * 1.1), -hw - 4.2), 0.2, G + 0.08, G + 0.62, 14)
            _cyl(MA["pad"], *W_(s_ * (6.3 + k * 1.1), -hw - 4.2), 0.205, G + 0.62, G + 0.68, 14)
        _box(MA["std"], *W_(s_ * 15.5, -hw - 4.1), u, v, 0.55, 0.25, G + 0.08, G + 0.9)
        for k in range(5): _ball(MA, *W_(s_ * 15.5 - 0.44 + k * 0.22, -hw - 4.1), G + 0.98)
    for row, off in ((0, 1.4), (1, 2.3)):
        for k in range(int(CL / 0.62)):
            x = -hl + 0.31 + k * 0.62; _chair(MA, *W_(x, hw + off), (-v[0], -v[1]), G)
        for s_ in (-1, 1):
            for k in range(-7, 8):
                if abs(k) < 3: continue                             # gap round the basket base
                _chair(MA, *W_(s_ * (hl + 1.2 + row * 0.9), k * 0.62), (-s_ * u[0], -s_ * u[1]), G)


def _cushion(m, x, y, s, f, hu, hv, z0, z1, ch=0.025):
    """a padded cushion: a box with chamfered top edges"""
    def P(a, b, z): return (x + s[0] * a + f[0] * b, y + s[1] * a + f[1] * b, z)
    V = [P(-hu, -hv, z0), P(hu, -hv, z0), P(hu, hv, z0), P(-hu, hv, z0),
         P(-hu, -hv, z1 - ch), P(hu, -hv, z1 - ch), P(hu, hv, z1 - ch), P(-hu, hv, z1 - ch),
         P(-hu + ch, -hv + ch, z1), P(hu - ch, -hv + ch, z1), P(hu - ch, hv - ch, z1), P(-hu + ch, hv - ch, z1)]
    F = [[0, 3, 2, 1], [0, 1, 5, 4], [1, 2, 6, 5], [2, 3, 7, 6], [3, 0, 4, 7],
         [4, 5, 9, 8], [5, 6, 10, 9], [6, 7, 11, 10], [7, 4, 8, 11], [8, 9, 10, 11]]
    SP.add(m, V, F)


def _chair(MA, x, y, face, G, low=True):
    """courtside chair: chrome sled frame with arms, padded vinyl seat and a raked, curved padded back"""
    fx, fy = face; sx, sy = -fy, fx; f = (fx, fy); s = (sx, sy)
    zs = G + (0.46 if low else 0.5)
    for a in (-0.25, 0.25):                                    # sled runners, uprights, arms
        p0 = (x + sx * a + fx * 0.22, y + sy * a + fy * 0.22, G + 0.09); p1 = (x + sx * a - fx * 0.24, y + sy * a - fy * 0.24, G + 0.09)
        _beam(MA["rail"], p0, p1, f, 0.012, 0.012)
        _beam(MA["rail"], p0, (p0[0], p0[1], zs + 0.22), s, 0.011, 0.011)
        _beam(MA["rail"], p1, (p1[0] - fx * 0.03, p1[1] - fy * 0.03, zs + 0.24), s, 0.011, 0.011)
        _beam(MA["rail"], (p0[0], p0[1], zs + 0.22), (p1[0] - fx * 0.03, p1[1] - fy * 0.03, zs + 0.24), s, 0.02, 0.012)
    _cushion(MA["chair"], x, y, s, f, 0.23, 0.23, zs - 0.06, zs + 0.06, 0.03)
    if low and (shash((round(x, 1), round(y, 1), 3)) % 1000) / 1000.0 < CHAIR_FILL[0]: CROWD_SPOTS.append((x, y, G + 0.02, fx, fy))
    _seat_back(MA["chair"], x - fx * 0.2, y - fy * 0.2, s, f, zs + 0.06, zs + 0.56, hw=0.23, rake=0.08, bow=0.025, th=0.07)


def _ball(MA, x, y, z, r=0.12):
    V = []; n = 10
    for i in range(1, n):
        ph = math.pi * i / n
        for k in range(n * 2): V.append((x + r * math.sin(ph) * math.cos(math.pi * k / n), y + r * math.sin(ph) * math.sin(math.pi * k / n), z + r * math.cos(ph)))
    F = []
    for i in range(n - 2):
        for k in range(n * 2): F.append([i * 2 * n + k, i * 2 * n + (k + 1) % (2 * n), (i + 1) * 2 * n + (k + 1) % (2 * n), (i + 1) * 2 * n + k])
    SP.add(MA["ball"], V, F)

def build_rink(A, MA, c, u, v, G, W_, rink, L, W, R):
    _flat_poly(MA["ice"], rink, G + 0.06)
    # markings (stripes across the width, clipped to the rink)
    def stripe(mat, x, w):
        g = _AP([W_(x - w / 2, -W), W_(x + w / 2, -W), W_(x + w / 2, W), W_(x - w / 2, W)]).intersection(rink)
        _flat_poly(mat, g, G + 0.07)
    stripe(MA["red"], 0.0, 0.3)
    for s in (-1, 1):
        stripe(MA["blue"], s * 11.0, 0.3)
        stripe(MA["red"], s * (L / 2 - 3.35), 0.05)
        cr = _APt(*W_(s * (L / 2 - 3.35), 0)).buffer(1.83, quad_segs=10).intersection(
            _AP([W_(s * (L / 2 - 3.35), -3), W_(s * (L / 2 - 3.35) - s * 3, -3), W_(s * (L / 2 - 3.35) - s * 3, 3), W_(s * (L / 2 - 3.35), 3)]))
        _flat_poly(MA["crease"], cr, G + 0.075)
        for t in (-1, 1):
            fx, fy = s * (L / 2 - 3.35 - 6.1), t * 6.71
            ring = _APt(*W_(fx, fy)).buffer(4.57, quad_segs=16).difference(_APt(*W_(fx, fy)).buffer(4.52, quad_segs=16))
            _flat_poly(MA["red"], ring, G + 0.075); _flat_poly(MA["red"], _APt(*W_(fx, fy)).buffer(0.3), G + 0.076)
            _flat_poly(MA["red"], _APt(*W_(s * 6.1, t * 6.71)).buffer(0.3), G + 0.076)       # neutral-zone dots
        # goal: red posts and crossbar, white net box behind
        gx = s * (L / 2 - 3.35)
        for t in (-1, 1): _box(MA["red"], *W_(gx, t * 0.915), u, v, 0.03, 0.03, G + 0.07, G + 1.29)
        _box(MA["red"], *W_(gx, 0), u, v, 0.03, 0.95, G + 1.22, G + 1.29)
        _box(MA["net"], *W_(gx + s * 0.5, 0), u, v, 0.5, 0.9, G + 0.07, G + 1.2)
    _flat_poly(MA["blue"], _APt(*W_(0, 0)).buffer(4.57, quad_segs=16).difference(_APt(*W_(0, 0)).buffer(4.52, quad_segs=16)), G + 0.075)
    _flat_poly(MA["blue"], _APt(*W_(0, 0)).buffer(0.3), G + 0.076)
    # dasher boards (kick plate, white boards, cap) and the glass above them
    bl = list(rink.exterior.coords)
    _wall_line(MA["kick"], bl, G + 0.05, G + 0.3); _wall_line(MA["board"], bl, G + 0.3, G + 1.07)
    ob = list(rink.buffer(0.12, quad_segs=8).exterior.coords)
    _wall_line(MA["board"], ob, G + 0.05, G + 1.07)
    _flat_poly(MA["board"], rink.buffer(0.12, quad_segs=8).difference(rink), G + 1.07)
    for (ax, ay), (bx, by) in zip(bl, bl[1:]):
        mx, my = (ax + bx) / 2 - c[0], (ay + by) / 2 - c[1]
        along = abs(mx * u[0] + my * u[1])
        top = 2.5 if along > L / 2 - R - 1 else 1.55            # taller glass behind the goals
        SP.add(MA["glass"], [(ax, ay, G + 1.07), (bx, by, G + 1.07), (bx, by, G + 1.07 + top), (ax, ay, G + 1.07 + top)], [[0, 1, 2, 3]])
    # benches and penalty boxes along one side
    for x0, x1, k in ((-12, -3, "board"), (3, 12, "board"), (-2.2, -0.3, "dark"), (0.3, 2.2, "dark")):
        side = 1 if k == "board" else -1
        _box(MA["dark"], *W_((x0 + x1) / 2, side * (W / 2 + 1.0)), u, v, (x1 - x0) / 2, 0.8, G + 0.05, G + 0.5)


def _seating(A, MA, c, u, v, G, W_, rink, inner, L, W):
    # seating bowl
    rows = A.get("rows", 20); rd = A.get("row_d", 0.85); rh = A.get("row_h", 0.42); gap = A.get("aisle", 1.6)
    z_prev = G + 1.2
    vom = []                                                  # vomitory gaps: tunnels through the lower rows
    for k in range(-2, 3):
        for s in (-1, 1): vom.append(_AL([W_(k * 13.0, s * W / 2), W_(k * 13.0, s * 60)]).buffer(1.3, cap_style="flat"))
    for s in (-1, 1): vom.append(_AL([W_(s * L / 2, 0), W_(s * 70, 0)]).buffer(1.6, cap_style="flat"))
    vom_u = unary_union(vom)
    zk = z_prev
    for k in range(rows):
        d0 = gap + k * rd; d1 = d0 + rd
        zk = G + 1.2 + (k + 1) * rh
        inner_o = rink.buffer(d0, quad_segs=10); outer_o = rink.buffer(d1, quad_segs=10)
        band = outer_o.difference(inner_o).intersection(inner)
        if k < 8: band = band.difference(vom_u)
        if band.is_empty or band.area < 1: break
        _flat_poly(MA["tread"], band, zk)
        bnd = inner_o.exterior
        for p in polys(band):
            for run in _on(bnd, list(p.exterior.coords)):
                _wall_line(MA["tread"], run, z_prev if k else G + 0.05, zk)
        seat_line = rink.buffer(d1 - 0.18, quad_segs=10).exterior.intersection(inner).difference(vom_u if k < 8 else _AP())
        aisles = unary_union([_AL([W_(k_ * 6.5, -80), W_(k_ * 6.5, 80)]).buffer(0.55, cap_style="flat") for k_ in range(-8, 9)] +
                             [_AL([W_(-80, k_ * 6.5), W_(80, k_ * 6.5)]).buffer(0.55, cap_style="flat") for k_ in (-1, 0, 1)])
        sl = seat_line.difference(aisles) if not seat_line.is_empty else seat_line
        for ln in getattr(sl, "geoms", [sl]):
            if ln.geom_type != "LineString" or ln.length < 0.6: continue
            ns_ = int(ln.length / 0.51)
            for q_ in range(ns_):                                            # one seat every 0.51 m: back and pan, facing the floor
                p_ = ln.interpolate((q_ + 0.5) * ln.length / ns_)
                t_ = rink.exterior.interpolate(rink.exterior.project(p_))
                fx, fy = t_.x - p_.x, t_.y - p_.y; fl = math.hypot(fx, fy) or 1; fx, fy = fx / fl, fy / fl
                sx, sy = -fy, fx
                _seat_back(MA["seat"], p_.x - fx * 0.05, p_.y - fy * 0.05, (sx, sy), (fx, fy), zk + 0.22, zk + 0.8)            # back (raked, curved)
                occ = (shash((round(p_.x, 1), round(p_.y, 1))) % 1000) / 1000.0 < A.get("crowd", 0.0)
                if occ:
                    _box(MA["seat"], p_.x + fx * 0.2, p_.y + fy * 0.2, (sx, sy), (fx, fy), 0.21, 0.21, zk + 0.4, zk + 0.46)    # pan down, someone in it
                    CROWD_SPOTS.append((p_.x + fx * 0.2, p_.y + fy * 0.2, zk, fx, fy))
                else:
                    _box(MA["seat"], p_.x + fx * 0.12, p_.y + fy * 0.12, (sx, sy), (fx, fy), 0.21, 0.03, zk + 0.3, zk + 0.72)   # pan, folded up (empty seat)
                _box(MA["dark"], p_.x + fx * 0.06, p_.y + fy * 0.06, (sx, sy), (fx, fy), 0.2, 0.015, zk + 0.06, zk + 0.3)       # bracket / shadow under the seat
                _box(MA["std"], p_.x + sx * 0.25 + fx * 0.1, p_.y + sy * 0.25 + fy * 0.1, (sx, sy), (fx, fy), 0.018, 0.04, zk, zk + 0.58)    # standard
                _box(MA["std"], p_.x + sx * 0.25 + fx * 0.14, p_.y + sy * 0.25 + fy * 0.14, (sx, sy), (fx, fy), 0.025, 0.2, zk + 0.58, zk + 0.62)  # armrest
        z_prev = zk
    z_top = zk
    for k_ in range(-8, 9):                                   # handrails: one pipe rail per aisle, posts every few rows
        ln = _AL([W_(k_ * 6.5, -80), W_(k_ * 6.5, 80)])
        for sgn in (-1, 1):
            pts = []
            for kk in range(0, rows, 1):
                g_ = ln.intersection(rink.buffer(gap + kk * rd + rd * 0.5, quad_segs=10).exterior)
                for q in getattr(g_, "geoms", [g_]):
                    if q.geom_type == "Point" and inner.contains(q) and ((q.x - c[0]) * v[0] + (q.y - c[1]) * v[1]) * sgn > 0:
                        pts.append((q.x, q.y, G + 1.2 + (kk + 1) * rh))
            for (ax, ay, az), (bx, by, bz_) in zip(pts, pts[1:]):
                dx, dy = bx - ax, by - ay; dl = math.hypot(dx, dy)
                if dl < 0.3 or dl > 1.6: continue
                mx, my = (ax + bx) / 2, (ay + by) / 2
                SP.add(MA["rail"], [(ax, ay, az + 0.9), (bx, by, bz_ + 0.9), (bx, by, bz_ + 0.95), (ax, ay, az + 0.95)], [[0, 1, 2, 3]])
            for (ax, ay, az) in pts[::3]: _cyl(MA["rail"], ax, ay, 0.025, az, az + 0.95, 6)
    # vomitory tunnel walls through the lower rows
    for g in vom:
        g2 = g.intersection(rink.buffer(gap + 8 * rd, quad_segs=10)).difference(rink.buffer(gap, quad_segs=10)).intersection(inner)
        for p in polys(g2):
            _flat_poly(MA["floor"], p, G + 0.05)                                       # tunnel floor (open to the bowl)
            # side walls stepping up with the rows, a pipe rail on top, the dark tunnel mouth under row 9
            cs = list(p.exterior.coords)
            for (ax, ay), (bx, by) in zip(cs, cs[1:]):
                da = rink.exterior.distance(_APt(ax, ay)); db = rink.exterior.distance(_APt(bx, by))
                if abs(da - db) < 0.5: continue                                         # only the walls running outward
                za = G + 1.2 + max(0.0, (da - gap) / rd) * rh; zb_ = G + 1.2 + max(0.0, (db - gap) / rd) * rh
                SP.add(MA["vomwall"], [(ax, ay, G + 0.05), (bx, by, G + 0.05), (bx, by, zb_), (ax, ay, za)], [[0, 1, 2, 3]])
                SP.add(MA["rail"], [(ax, ay, za + 0.95), (bx, by, zb_ + 0.95), (bx, by, zb_ + 1.0), (ax, ay, za + 1.0)], [[0, 1, 2, 3]])
                for t_ in (0.15, 0.5, 0.85):
                    px_, py_ = ax + (bx - ax) * t_, ay + (by - ay) * t_; pz = za + (zb_ - za) * t_
                    _cyl(MA["rail"], px_, py_, 0.022, pz, pz + 0.97, 6)
            far = [q for q in cs if rink.exterior.distance(_APt(q)) > gap + 8 * rd - 0.3]
            if len(far) >= 2:
                (ax, ay), (bx, by) = far[0], far[-1]
                SP.add(MA["tunnel"], [(ax, ay, G + 0.05), (bx, by, G + 0.05), (bx, by, G + 1.2 + 8 * rh), (ax, ay, G + 1.2 + 8 * rh)], [[0, 1, 2, 3]])
                _box(MA["exit"], (ax + bx) / 2, (ay + by) / 2, ((bx - ax) / (math.hypot(bx - ax, by - ay) or 1), (by - ay) / (math.hypot(bx - ax, by - ay) or 1)),
                     (0, 0), 0.35, 0.0, G + 2.45, G + 2.7)                                # lit sign over the tunnel mouth
    # concourse floor from the last row out to the walls, and a glass rail along the top row
    conc = inner.difference(rink.buffer(gap + rows * rd, quad_segs=10))
    _flat_poly(MA["tread"], conc, z_top)
    rl = rink.buffer(gap + rows * rd + 0.1, quad_segs=10).exterior.intersection(inner)
    for ln in getattr(rl, "geoms", [rl]):
        if ln.geom_type == "LineString" and ln.length > 1: _wall_line(MA["glass"], list(ln.coords), z_top, z_top + 1.05)
    # suites: a ring of boxes on both long sides, above the concourse, glass fronts toward the ice
    S_ = A.get("suites", {"n": 22, "depth": 4.2}); ns = S_["n"] // 2; dep = S_.get("depth", 4.2)
    zs0, zs1 = z_top + 3.2, z_top + 6.2
    sw = (L + 8) / ns
    for s in (-1, 1):
        y0 = W / 2 + gap + rows * rd + 1.5
        for i in range(ns):
            x = -(L + 8) / 2 + (i + 0.5) * sw
            cx_, cy_ = W_(x, s * (y0 + dep / 2))
            if not inner.buffer(3).contains(_APt(cx_, cy_)): continue
            _box(MA["suite"], cx_, cy_, u, v, sw / 2 - 0.1, dep / 2, zs0 - 0.3, zs0)                       # floor slab
            _box(MA["suite"], cx_, cy_, u, v, sw / 2 - 0.1, dep / 2, zs1, zs1 + 0.3)                       # ceiling slab
            _box(MA["dark"], *W_(x - sw / 2 + 0.1, s * (y0 + dep / 2)), u, v, 0.08, dep / 2, zs0, zs1)     # dividers
            fx, fy = W_(x, s * y0)
            a_, b_ = W_(x - sw / 2 + 0.15, s * y0), W_(x + sw / 2 - 0.15, s * y0)
            SP.add(MA["sglass"], [(a_[0], a_[1], zs0), (b_[0], b_[1], zs0), (b_[0], b_[1], zs1), (a_[0], a_[1], zs1)], [[0, 1, 2, 3]])
            _box(MA["suite"], *W_(x, s * (y0 + dep)), u, v, sw / 2 - 0.1, 0.1, zs0, zs1)                   # back wall
            # inside: a drink rail with stools at the glass, a lounge sofa, a counter and a TV on the back wall, warm ceiling light
            _box(MA["std"], *W_(x, s * (y0 + 0.35)), u, v, sw / 2 - 0.35, 0.18, zs0 + 0.95, zs0 + 1.0)
            for k_ in range(3): _cyl(MA["dark"], *W_(x - sw / 3 + k_ * sw / 3, s * (y0 + 0.75)), 0.18, zs0, zs0 + 0.75, 10)
            _cushion(MA["sofa"], *W_(x, s * (y0 + 2.1)), (u[0], u[1]), (s * v[0], s * v[1]), sw / 2 - 0.6, 0.4, zs0, zs0 + 0.45)
            _box(MA["counter"], *W_(x, s * (y0 + dep - 0.45)), u, v, sw / 2 - 0.5, 0.3, zs0, zs0 + 0.95)
            _box(MA["dark"], *W_(x, s * (y0 + dep - 0.13)), u, v, 0.6, 0.03, zs0 + 1.5, zs0 + 2.2)
            _box(MA["warm"], *W_(x, s * (y0 + dep / 2)), u, v, sw / 2 - 0.8, dep / 2 - 0.6, zs1 - 0.04, zs1 - 0.01)
    # centre-hung video board (four LED faces, dark frame) and catwalk trusses
    bz = G + A.get("board_z", 15.5)
    # main box: four big screens (side 8.4 x 4.8 m, end 5.6 x 4.8 m), a top ring and an angled underbelly ring of LEDs,
    # a black frame and a cap, like a current NBA board
    BW, BD, BH = 4.4, 3.0, 4.8
    _box(MA["dark"], *W_(0, 0), u, v, BW, BD, bz - 0.2, bz + BH + 0.2)
    imgs = _board_images(A)
    for s_ in (-1, 1):
        _quad_uv(imgs["side"], W_(0, s_ * (BD + 0.02)), (s_ * v[0], s_ * v[1]), BW - 0.15, bz, bz + BH)
        _quad_uv(imgs["end"], W_(s_ * (BW + 0.02), 0), (s_ * u[0], s_ * u[1]), BD - 0.15, bz, bz + BH)
        _quad_uv(imgs["ribbon"], W_(0, s_ * (BD + 0.32)), (s_ * v[0], s_ * v[1]), BW + 0.25, bz + BH + 0.3, bz + BH + 0.95)
        _quad_uv(imgs["ribbon"], W_(s_ * (BW + 0.32), 0), (s_ * u[0], s_ * u[1]), BD + 0.25, bz + BH + 0.3, bz + BH + 0.95)
    _box(MA["dark"], *W_(0, 0), u, v, BW + 0.3, BD + 0.3, bz + BH + 0.2, bz + BH + 1.05)                  # top ring
    _box(MA["dark"], *W_(0, 0), u, v, BW - 0.6, BD - 0.6, bz + BH + 1.05, bz + BH + 1.6)                  # cap
    for s_ in (-1, 1):                                                                                     # underbelly: screens tilted down toward the court
        for (cx_, cy_), n_, hw_ in ((W_(0, s_ * (BD - 0.45)), (s_ * v[0], s_ * v[1]), BW - 0.5), (W_(s_ * (BW - 0.45), 0), (s_ * u[0], s_ * u[1]), BD - 0.5)):
            r_ = (-n_[1], n_[0]); a_ = (cx_ - r_[0] * hw_, cy_ - r_[1] * hw_); b_ = (cx_ + r_[0] * hw_, cy_ + r_[1] * hw_)
            V = [(a_[0] - n_[0] * 0.5, a_[1] - n_[1] * 0.5, bz - 1.4), (b_[0] - n_[0] * 0.5, b_[1] - n_[1] * 0.5, bz - 1.4),
                 (b_[0] + n_[0] * 0.4, b_[1] + n_[1] * 0.4, bz - 0.2), (a_[0] + n_[0] * 0.4, a_[1] + n_[1] * 0.4, bz - 0.2)]
            SP.add(imgs["under"], V, [[0, 1, 2, 3]], [[(0, 0), (1, 0), (1, 1), (0, 1)]])
    _box(MA["dark"], *W_(0, 0), u, v, BW - 1.0, BD - 1.0, bz - 1.45, bz - 0.2)                             # underbelly core
    roof_z = G + A.get("roof_z", 23.6)
    for k in range(-4, 5):
        _box(MA["dark"], *W_(k * 8.0, 0), u, v, 0.25, W / 2 + 20, roof_z - 1.6, roof_z - 1.3)
        _box(MA["dark"], *W_(k * 8.0, 0), u, v, 0.25, W / 2 + 20, roof_z - 0.3, roof_z)
    for s in (-1, 1): _box(MA["rail"], *W_(0, s * 9), u, v, L / 2 + 8, 0.6, roof_z - 2.4, roof_z - 2.3)     # catwalks
    _cyl(MA["rail"], *W_(0, 0), 0.04, bz + 6.4, roof_z - 1.3, 4)                                         # board hoist
    # house lights: area lights over the ice and the bowl
    nl = A.get("lights", 12)
    for i in range(nl):
        x = -L / 2 + (i % 6 + 0.5) * L / 6; y = (-1 if i < 6 else 1) * W / 4
        lx, ly = W_(x, y)
        ld = bpy.data.lights.new("arena_light_%d" % i, "AREA"); ld.energy = 2600; ld.size = 4.0; ld.color = (1.0, 0.97, 0.92)
        lo = bpy.data.objects.new("arena_light_%d" % i, ld); lo.location = (lx, ly, roof_z - 2.0); bpy.context.scene.collection.objects.link(lo)
    for s in (-1, 1):
        for t in (-1, 1):
            lx, ly = W_(s * (L / 2 + 6), t * (W / 2 + 8))
            ld = bpy.data.lights.new("arena_fill", "AREA"); ld.energy = 700; ld.size = 8.0
            lo = bpy.data.objects.new("arena_fill", ld); lo.location = (lx, ly, roof_z - 2.5); bpy.context.scene.collection.objects.link(lo)
    # LED ribbon board along the fascia below the suites
    rb = rink.buffer(gap + rows * rd + 0.15, quad_segs=10).exterior.intersection(inner)
    rib = _board_images(A)["ribbon"]
    for ln in getattr(rb, "geoms", [rb]):
        if ln.geom_type == "LineString" and ln.length > 2:
            P_ = list(ln.coords)[::-1]; acc = 0.0
            for (ax, ay), (bx, by) in zip(P_, P_[1:]):
                dl = math.hypot(bx - ax, by - ay)
                SP.add(rib, [(ax, ay, z_top + 2.0), (bx, by, z_top + 2.0), (bx, by, z_top + 2.9), (ax, ay, z_top + 2.9)], [[0, 1, 2, 3]],
                       [[(acc / 7.2, 0), ((acc + dl) / 7.2, 0), ((acc + dl) / 7.2, 1), (acc / 7.2, 1)]])
                acc += dl
    # inner liner wall (painted block) all round, and the black ceiling deck under the roofs
    for p in polys(inner): _wall_line(MA["liner"], list(p.exterior.coords), G - 0.1, G + A.get("liner_h", 18.8))
    for cl in A.get("ceiling", []):
        g = _AP(cl["poly"]).buffer(0)
        if cl.get("minus"): g = g.difference(_AP(cl["minus"]).buffer(0))
        _flat_poly(MA["ceiling"], g, G + cl["z"])
    _concourse(A, MA, G, inner, rink.buffer(gap + rows * rd, quad_segs=10), z_top)
    _banners(A, MA, c, u, v, G, W_)
    print("arena bowl rows", rows, "top", round(z_top - G, 1))


def _concourse(A, MA, G, inner, bowl, z):
    """concession stands (counter, menu board, roll-up shutter, sign) and restroom doors along the concourse wall,
    bins between them, ceiling lights; generic names only (FOOD / DRINKS / GRILL / SNACKS), no brands"""
    from PIL import Image as _I, ImageDraw as _D, ImageFont as _F
    out = os.path.join(WORK, "photoreal", "signs"); os.makedirs(out, exist_ok=True)
    fb = "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"
    def sign(text, bg, fg, path, w=900, h=160):
        im = _I.new("RGB", (w, h), bg); d = _D.Draw(im); d.text((w / 2, h / 2), text, font=_F.truetype(fb, int(h * 0.62)), fill=fg, anchor="mm"); im.save(path); return path
    def menu(path):
        im = _I.new("RGB", (1200, 300), (12, 12, 16)); d = _D.Draw(im); f = _F.truetype(fb, 34)
        items = [("HOT DOG", "6.00"), ("NACHOS", "7.50"), ("PRETZEL", "5.00"), ("POPCORN", "5.50"), ("FRIES", "5.00"), ("SODA", "4.50"), ("WATER", "4.00"), ("CHICKEN TENDERS", "11.00")]
        for i, (a, b) in enumerate(items):
            x0 = 40 + (i // 4) * 600; y0 = 30 + (i % 4) * 64
            d.text((x0, y0), a, font=f, fill=(245, 245, 240)); d.text((x0 + 500, y0), b, font=f, fill=(255, 190, 40), anchor="ra")
        im.save(path); return path
    M_menu = _img_emit("ar_menu", menu(os.path.join(out, "ar_menu.png")), 1.3)
    names = ["FOOD", "DRINKS", "GRILL", "SNACKS"]
    M_sign = [_img_emit("ar_sign_%s" % n, sign(n, (16, 40, 120), (250, 250, 250), os.path.join(out, "ar_sign_%s.png" % n)), 1.5) for n in names]
    M_rm = [_img_emit("ar_sign_%s" % n, sign(n, (30, 30, 34), (250, 250, 250), os.path.join(out, "ar_sign_%s.png" % n)), 1.2) for n in ("MEN", "WOMEN")]
    ring = list(inner.exterior.coords); k = 0
    for (ax, ay), (bx, by) in zip(ring, ring[1:]):
        L_ = math.hypot(bx - ax, by - ay)
        if L_ < 9: continue
        ux_, uy_ = (bx - ax) / L_, (by - ay) / L_; nx_, ny_ = -uy_, ux_                      # inward normal (CCW ring)
        if not inner.contains(_APt((ax + bx) / 2 + nx_ * 2, (ay + by) / 2 + ny_ * 2)): nx_, ny_ = -nx_, -ny_
        for t in np.arange(4.5, L_ - 4.5, 13.0):
            px_, py_ = ax + ux_ * t, ay + uy_ * t
            if bowl.distance(_APt(px_, py_)) < 4.0 or not inner.contains(_APt(px_ + nx_ * 3, py_ + ny_ * 3)): continue
            if k % 3 != 2:                                        # a stand
                _box(MA["counter"], px_ + nx_ * 0.9, py_ + ny_ * 0.9, (ux_, uy_), (nx_, ny_), 2.8, 0.35, z, z + 1.05)
                _box(MA["std"], px_ + nx_ * 0.9, py_ + ny_ * 0.9, (ux_, uy_), (nx_, ny_), 2.85, 0.4, z + 1.05, z + 1.1)
                _box(MA["shutter"], px_ + nx_ * 0.55, py_ + ny_ * 0.55, (ux_, uy_), (nx_, ny_), 2.8, 0.05, z + 2.55, z + 3.0)
                _quad_uv(M_menu, (px_ + nx_ * 0.06, py_ + ny_ * 0.06), (nx_, ny_), 2.6, z + 1.8, z + 2.45)
                _quad_uv(M_sign[(k * 7 + int(px_)) % 4], (px_ + nx_ * 0.62, py_ + ny_ * 0.62), (nx_, ny_), 1.6, z + 3.1, z + 3.65)
                _box(MA["warm"], px_ + nx_ * 0.5, py_ + ny_ * 0.5, (ux_, uy_), (nx_, ny_), 2.6, 0.4, z + 3.0, z + 3.03)
            else:                                                 # restrooms: two doorways and their signs
                for j_, sx_ in enumerate((-1.6, 1.6)):
                    qx, qy = px_ + ux_ * sx_, py_ + uy_ * sx_
                    _quad_uv(MA["tunnel"], (qx + nx_ * 0.03, qy + ny_ * 0.03), (nx_, ny_), 0.9, z, z + 2.3)
                    _quad_uv(M_rm[j_], (qx + nx_ * 0.04, qy + ny_ * 0.04), (nx_, ny_), 0.7, z + 2.5, z + 2.85)
            _cyl(MA["dark"], px_ + ux_ * 4.2 + nx_ * 0.5, py_ + uy_ * 4.2 + ny_ * 0.5, 0.25, z, z + 0.95, 12)     # bin
            ld = bpy.data.lights.new("conc_light", "AREA"); ld.energy = 1800; ld.size = 4.0; ld.color = (1.0, 0.93, 0.82)
            lo = bpy.data.objects.new("conc_light", ld); lo.location = (px_ + nx_ * 3.0, py_ + ny_ * 3.0, z + 4.2)
            bpy.context.scene.collection.objects.link(lo)
            k += 1


def _banners(A, MA, c, u, v, G, W_):
    """team banners hung from the roof trusses at both ends: the logo over GLASS CITY FISHMEN, blue with silver trim"""
    from PIL import Image as _I, ImageDraw as _D, ImageFont as _F
    out = os.path.join(WORK, "photoreal", "signs")
    im = _I.new("RGB", (500, 900), (18, 58, 168)); d = _D.Draw(im); f = _F.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", 64)
    d.rectangle([12, 12, 488, 888], outline=(200, 205, 212), width=14)
    lp = os.path.join(REPO, "assets", "logos", A.get("logo", "glasscity_fishmen.png"))
    if os.path.exists(lp):
        L_ = _I.open(lp).convert("RGBA").resize((380, 380)); im.paste(L_, (60, 90), L_)
    d.text((250, 600), "GLASS CITY", font=f, fill=(245, 247, 250), anchor="mm"); d.text((250, 700), "FISHMEN", font=f, fill=(245, 247, 250), anchor="mm")
    d.polygon([(0, 900), (250, 840), (500, 900)], fill=(10, 10, 12))
    p = os.path.join(out, "ar_banner.png"); im.save(p)
    m = bpy.data.materials.new("ar_banner"); m.use_nodes = True; nt_ = m.node_tree; b = nt_.nodes["Principled BSDF"]
    tx = nt_.nodes.new("ShaderNodeTexImage"); tx.image = bpy.data.images.load(p); nt_.links.new(tx.outputs["Color"], b.inputs["Base Color"])
    b.inputs["Roughness"].default_value = 0.85
    top = G + A.get("roof_z", 23.6) - 2.6
    for s_ in (-1, 1):
        for k in (-1, 0, 1):
            p_ = W_(s_ * 27.0, k * 3.2)
            _quad_uv(m, p_, (s_ * -u[0], s_ * -u[1]), 1.2, top - 4.3, top)
            _quad_uv(m, (p_[0] + s_ * u[0] * 0.01, p_[1] + s_ * u[1] * 0.01), (s_ * u[0], s_ * u[1]), 1.2, top - 4.3, top)


for C_ in CAMPUSES:
    if C_.get("arena") and not area.buffer(60).disjoint(_APt(*C_["centre"])):
        build_arena(C_)

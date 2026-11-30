"""Stadium field house: restrooms and concession stand (owner, 2026-11-30: "work on bathrooms and concession stand").
Executed by stadiums.py (uses its helpers _box/_cyl and the builder's SP, plain_mat, TZ). Built from a spec in the
stadium JSON ("fieldhouse"): hollow walls with real openings so you can walk in, a concrete slab and a ceiling with
light panels, then
  * restrooms (one per wing): doorway with the door swung open, privacy screen, toilet stalls with partitions and doors,
    toilets, urinals (men's), a sink counter with basins and a mirror, a hand dryer, tiled floor, MEN / WOMEN signs;
  * concession stand (middle part): two serving windows with rolled-up shutters, an outside ledge, a purple awning,
    a CONCESSIONS sign and a menu board (original, made-up prices), and inside a front counter with a popcorn
    machine, cheese warmer and register, a back line of fridge, fryer under a hood, hot-dog roller and shelves;
  * outside: drinking fountain, bins.
All walls are axis-aligned (the field house is square to the plan grid)."""
from PIL import Image as _FI, ImageDraw as _FD, ImageFont as _FF


def _fh_mat(name, hexcol, rough=0.6, metal=0.0, tex=""):
    return plain_mat("fh_" + name, tex, _hexlin(hexcol) if isinstance(hexcol, str) else hexcol, rough, metal, 2.0)


def _emit_mat(name, strength=6.0):
    m = bpy.data.materials.new(name); m.use_nodes = True; b = m.node_tree.nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value = (1, 1, 1, 1)
    if "Emission Color" in b.inputs: b.inputs["Emission Color"].default_value = (1, 0.97, 0.9, 1)
    if "Emission Strength" in b.inputs: b.inputs["Emission Strength"].default_value = strength
    return m


def _vsign(img_path, name, P4):
    """Picture on a wall: P4 = bottom-left, bottom-right, top-right, top-left (seen from the front)."""
    m = bpy.data.materials.new(name); m.use_nodes = True; nt_ = m.node_tree
    tx = nt_.nodes.new("ShaderNodeTexImage"); tx.image = img(img_path); b_ = nt_.nodes["Principled BSDF"]
    nt_.links.new(tx.outputs["Color"], b_.inputs["Base Color"]); nt_.links.new(tx.outputs["Alpha"], b_.inputs["Alpha"])
    b_.inputs["Roughness"].default_value = 0.5
    SP.add(m, P4, [[0, 1, 2, 3]], [[(0, 0), (1, 0), (1, 1), (0, 1)]])


def _wall_x(m, x0, x1, y, t, z0, z1, holes=()):
    """Wall running along x at y (thickness t), with holes [(xa, xb, za, zb)] in absolute coordinates."""
    xs = sorted({x0, x1} | {h[0] for h in holes} | {h[1] for h in holes})
    for a, b in zip(xs, xs[1:]):
        mid = (a + b) / 2; spans = [(z0, z1)]
        for xa, xb, za, zb in holes:
            if xa <= mid <= xb:
                spans = [(s0, min(s1, za)) for s0, s1 in spans if s0 < za] + [(max(s0, zb), s1) for s0, s1 in spans if s1 > zb]
        for s0, s1 in spans:
            if s1 - s0 > 0.01: _box(m, mid, y, (1, 0), (0, 1), (b - a) / 2, t / 2, s0, s1)


def _wall_y(m, y0, y1, x, t, z0, z1, holes=()):
    ys = sorted({y0, y1} | {h[0] for h in holes} | {h[1] for h in holes})
    for a, b in zip(ys, ys[1:]):
        mid = (a + b) / 2; spans = [(z0, z1)]
        for ya, yb, za, zb in holes:
            if ya <= mid <= yb:
                spans = [(s0, min(s1, za)) for s0, s1 in spans if s0 < za] + [(max(s0, zb), s1) for s0, s1 in spans if s1 > zb]
        for s0, s1 in spans:
            if s1 - s0 > 0.01: _box(m, x, mid, (1, 0), (0, 1), t / 2, (b - a) / 2, s0, s1)


def _sign_png(name, w, h, draw):
    f_ = os.path.join(WORK, "photoreal", "assets", "field_numbers", name)
    if not os.path.exists(f_):
        im = _FI.new("RGBA", (w, h), (0, 0, 0, 0)); draw(_FD.Draw(im), im); im.save(f_)
    return f_


def _font(sz, serif=False):
    try: return _FF.truetype("/usr/share/fonts/truetype/dejavu/" + ("DejaVuSerif-Bold.ttf" if serif else "DejaVuSans-Bold.ttf"), sz)
    except Exception: return _FF.load_default()


def build_fieldhouse(F, colors):
    PURP, SILV, DARK = colors["royal"], colors["gold"], colors["navy"]
    t = F.get("wall_t", 0.25); ys = F["south_y"]; eave = F["eave"]
    gz = min(TZ(p["x0"], p["y0"]) for p in F["parts"])
    z0, zc = gz, gz + eave - 0.15                                   # floor, ceiling
    M_WALL = plain_mat("fh_wall", "concrete_wall_008", _hexlin(F.get("walls", "#b8ac98")), 0.85, 0.0, 2.0)
    M_INW = _fh_mat("inwall", "#d8d4ca", 0.7)                         # painted block inside
    M_SLAB = plain_mat("fh_slab", "brushed_concrete", (0.7, 0.69, 0.66), 0.8, 0.0, 2.5)
    M_TILE = _fh_mat("tile", "#8d8a86", 0.35)
    M_PART = _fh_mat("partition", PURP, 0.45, 0.2)                    # toilet partitions in the team colour
    M_PORC = _fh_mat("porcelain", "#f2f2ef", 0.12)
    M_STEEL = _fh_mat("steel", "#b8bbbe", 0.25, 0.9)
    M_MIRROR = _fh_mat("mirror", "#c8ccd0", 0.02, 1.0)
    M_DOOR = _fh_mat("door", DARK, 0.5, 0.3)
    M_COUNTER = _fh_mat("counter", "#9a9692", 0.4, 0.1)
    M_BLACK = _fh_mat("black", "#151515", 0.4, 0.3)
    M_GLASS = _fh_mat("glass", "#9fb4bf", 0.05, 0.0)
    M_LIGHT = _emit_mat("fh_light", F.get("light", 5.0))
    M_AWN = _fh_mat("awning", PURP, 0.4, 0.5)
    for p in F["parts"]:
        NOGRASS.append(sbox(p["x0"] - 0.3, p["y0"] - 0.3, p["x1"] + 0.3, p["y1"] + 0.3))   # no grass blades through the floor
    for p in F["parts"]:
        x0, x1, y0, y1 = p["x0"], p["x1"], p["y0"], p["y1"]
        holes_s = [tuple(h) for h in p.get("south_holes", [])]; holes_n = [tuple(h) for h in p.get("north_holes", [])]
        hs = [(a, b, z0 + za, z0 + zb) for a, b, za, zb in holes_s]; hn = [(a, b, z0 + za, z0 + zb) for a, b, za, zb in holes_n]
        _wall_x(M_WALL, x0, x1, y0 + t / 2, t, z0 - 0.3, gz + eave, hs)
        _wall_x(M_WALL, x0, x1, y1 - t / 2, t, z0 - 0.3, gz + eave, hn)
        if not p.get("open_w"): _wall_y(M_WALL, y0 + t, y1 - t, x0 + t / 2, t, z0 - 0.3, gz + eave, [(a, b, z0 + za, z0 + zb) for a, b, za, zb in p.get("west_holes", [])])
        if not p.get("open_e"): _wall_y(M_WALL, y0 + t, y1 - t, x1 - t / 2, t, z0 - 0.3, gz + eave, [(a, b, z0 + za, z0 + zb) for a, b, za, zb in p.get("east_holes", [])])
        _box(M_SLAB, (x0 + x1) / 2, (y0 + y1) / 2, (1, 0), (0, 1), (x1 - x0) / 2 - t, (y1 - y0) / 2 - t, z0 - 0.3, z0 + 0.02)
        _box(M_INW, (x0 + x1) / 2, (y0 + y1) / 2, (1, 0), (0, 1), (x1 - x0) / 2, (y1 - y0) / 2, zc, zc + 0.08)    # ceiling
        for lx in np.arange(x0 + 1.8, x1 - 1.0, 3.0):                 # light panels
            for ly in np.arange(y0 + 1.5, y1 - 0.8, 3.0):
                SP.add(M_LIGHT, [(lx - 0.3, ly - 0.3, zc - 0.005), (lx - 0.3, ly + 0.3, zc - 0.005), (lx + 0.3, ly + 0.3, zc - 0.005), (lx + 0.3, ly - 0.3, zc - 0.005)], [[0, 1, 2, 3]])
                ld = bpy.data.lights.new("fh_lamp", "AREA"); ld.size = 0.6; ld.energy = F.get("lamp_w", 160.0); ld.color = (1.0, 0.96, 0.9)
                lo = bpy.data.objects.new("fh_lamp", ld); lo.location = (lx, ly, zc - 0.02); bpy.context.scene.collection.objects.link(lo)
    # ---- restrooms
    for R in F.get("restrooms", []):
        rx0, rx1, ry0, ry1 = R["x0"], R["x1"], R["y0"], R["y1"]
        _box(M_TILE, (rx0 + rx1) / 2, (ry0 + ry1) / 2, (1, 0), (0, 1), (rx1 - rx0) / 2, (ry1 - ry0) / 2, z0 + 0.02, z0 + 0.035)
        _wall_x(M_INW, rx0, rx1, ry1 + 0.1, 0.2, z0, zc)                                  # back wall (storage behind)
        for a, b in (tuple(R["door"]),):                                                  # the door, swung open inward
            dx = 1 if R["hinge"] == "w" else -1; hx = a if dx > 0 else b
            _box(M_DOOR, hx + dx * 0.03, ry0 + t + 0.45, (1, 0), (0, 1), 0.025, 0.45, z0 + 0.02, z0 + 2.1)
            _box(M_STEEL, hx + dx * 0.07, ry0 + t + 0.8, (1, 0), (0, 1), 0.03, 0.08, z0 + 0.95, z0 + 1.1)
        sx = R["screen_x"]; _box(M_INW, sx, ry0 + t + 1.05, (1, 0), (0, 1), 0.06, 0.8, z0, z0 + 2.2)     # privacy screen
        # stalls along the back wall: partitions, doors ajar, toilets
        sw = R.get("stall_w", 1.0); sd = 1.55; sy = ry1 - sd
        for i in range(R["stalls"] + 1):
            px = R["stall_x"] + i * sw
            _box(M_PART, px, ry1 - sd / 2, (1, 0), (0, 1), 0.015, sd / 2, z0 + 0.3, z0 + 1.85)
        _box(M_PART, R["stall_x"] + R["stalls"] * sw / 2, sy, (1, 0), (0, 1), R["stalls"] * sw / 2, 0.015, z0 + 1.82, z0 + 1.88)   # headrail
        for i in range(R["stalls"]):
            cxs = R["stall_x"] + (i + 0.5) * sw
            _box(M_PART, cxs - sw / 2 + 0.05, sy - 0.28, (1, 0), (0, 1), 0.015, 0.28, z0 + 0.3, z0 + 1.82)   # door, open
            _box(M_PORC, cxs, ry1 - 0.45, (1, 0), (0, 1), 0.19, 0.28, z0, z0 + 0.4)               # bowl
            _box(M_PORC, cxs, ry1 - 0.12, (1, 0), (0, 1), 0.22, 0.09, z0 + 0.4, z0 + 0.78)        # tank
            _box(M_BLACK, cxs, ry1 - 0.47, (1, 0), (0, 1), 0.2, 0.25, z0 + 0.4, z0 + 0.43)        # seat
            _cyl(M_STEEL, cxs + sw / 2 - 0.15, ry1 - 0.6, 0.06, z0 + 0.7, z0 + 0.82, 8)           # paper holder
        for ux in R.get("urinals", []):
            _box(M_PORC, ux, ry1 - 0.18, (1, 0), (0, 1), 0.2, 0.17, z0 + 0.45, z0 + 1.15)
            _box(M_PART, ux + 0.42, ry1 - 0.3, (1, 0), (0, 1), 0.015, 0.3, z0 + 0.3, z0 + 1.55)
        # sink counter along the front wall, basins, faucets, mirror, hand dryer
        cx0, cx1 = R["sinks_x"]; cy = ry0 + t + 0.3
        _box(M_COUNTER, (cx0 + cx1) / 2, cy, (1, 0), (0, 1), (cx1 - cx0) / 2, 0.3, z0 + 0.82, z0 + 0.87)
        for bx in np.arange(cx0 + 0.45, cx1 - 0.2, 0.75):
            _box(M_PORC, bx, cy + 0.02, (1, 0), (0, 1), 0.22, 0.17, z0 + 0.72, z0 + 0.86)
            _cyl(M_STEEL, bx, cy - 0.2, 0.02, z0 + 0.87, z0 + 1.08, 6)
        _box(M_MIRROR, (cx0 + cx1) / 2, ry0 + t + 0.01, (1, 0), (0, 1), (cx1 - cx0) / 2 - 0.1, 0.01, z0 + 1.15, z0 + 1.95)
        _box(M_STEEL, cx1 + 0.4, ry0 + t + 0.08, (1, 0), (0, 1), 0.15, 0.08, z0 + 1.0, z0 + 1.35)                # hand dryer
        # sign by the outside door
        word = R["sign"]; dc = (R["door"][0] + R["door"][1]) / 2; side = 1 if R["hinge"] == "w" else -1     # sign on the wall beside the door
        f_ = _sign_png("rr_%s_%s.png" % (word, PURP[1:]), 256, 320, lambda dr, im, w=word: (
            dr.rounded_rectangle([4, 4, 252, 316], 18, fill=_rgb8(PURP), outline=_rgb8(SILV), width=8),
            _pictogram(dr, w), dr.text((128, 280), w, font=_font(46), fill=(245, 245, 247, 255), anchor="mm")))
        sx0 = dc + side * 1.0 - 0.2; yy = ys - 0.01
        _vsign(f_, "rr_sign_" + word, [(sx0, yy, z0 + 1.3), (sx0 + 0.4, yy, z0 + 1.3), (sx0 + 0.4, yy, z0 + 1.8), (sx0, yy, z0 + 1.8)])
    # ---- concession stand
    C = F.get("concession")
    if C:
        wins = C["windows"]
        for xa, xb in wins:                       # outside ledge, rolled-up shutter, stainless sill
            _box(M_STEEL, (xa + xb) / 2, ys - 0.15, (1, 0), (0, 1), (xb - xa) / 2 + 0.1, 0.18, z0 + 0.98, z0 + 1.03)
            _box(M_STEEL, (xa + xb) / 2, ys + 0.12, (1, 0), (0, 1), (xb - xa) / 2 + 0.05, 0.12, z0 + 2.2, z0 + 2.42)
        ax0, ax1 = min(w[0] for w in wins) - 0.6, max(w[1] for w in wins) + 0.6
        SP.add(M_AWN, [(ax0, ys, z0 + 2.62), (ax1, ys, z0 + 2.62), (ax1, ys - 1.2, z0 + 2.3), (ax0, ys - 1.2, z0 + 2.3)], [[0, 1, 2, 3], [3, 2, 1, 0]])
        for xx in (ax0, ax1): _box(M_AWN, xx, ys - 0.6, (1, 0), (0, 1), 0.02, 0.6, z0 + 2.28, z0 + 2.62)
        f_ = _sign_png("concessions_%s.png" % PURP[1:], 1024, 160, lambda dr, im: (
            dr.rectangle([0, 0, 1023, 159], fill=_rgb8(PURP)), dr.rectangle([0, 0, 1023, 159], outline=_rgb8(SILV), width=10),
            dr.text((512, 82), "CONCESSIONS", font=_font(104, True), fill=_rgb8(SILV), anchor="mm")))
        cxm = (ax0 + ax1) / 2; hw = 2.6
        _vsign(f_, "fh_conc_sign", [(cxm - hw, ys - 0.02, z0 + 2.66), (cxm + hw, ys - 0.02, z0 + 2.66), (cxm + hw, ys - 0.02, z0 + 3.06), (cxm - hw, ys - 0.02, z0 + 3.06)])
        menu = C.get("menu", [])
        def _menu(dr, im):
            dr.rectangle([0, 0, 511, 767], fill=(24, 22, 28, 255)); dr.rectangle([6, 6, 505, 761], outline=_rgb8(SILV), width=6)
            dr.text((256, 60), "MENU", font=_font(64, True), fill=_rgb8(SILV), anchor="mm")
            for i, (item, price) in enumerate(menu):
                y = 140 + i * 62
                dr.text((40, y), item, font=_font(36), fill=(240, 240, 240, 255), anchor="lm"); dr.text((472, y), price, font=_font(36), fill=(255, 214, 90, 255), anchor="rm")
        f_ = _sign_png("menu_%d.png" % len(menu), 512, 768, _menu)
        mx = C["menu_x"]
        _vsign(f_, "fh_menu", [(mx - 0.5, ys - 0.02, z0 + 1.15), (mx + 0.5, ys - 0.02, z0 + 1.15), (mx + 0.5, ys - 0.02, z0 + 2.65 - 0.15), (mx - 0.5, ys - 0.02, z0 + 2.65 - 0.15)])
        # inside: front counter under the windows, equipment along the back wall
        kx0, kx1, ky0, ky1 = C["x0"], C["x1"], ys + t, C["back_y"]
        _box(M_STEEL, (kx0 + kx1) / 2, ky0 + 0.35, (1, 0), (0, 1), (kx1 - kx0) / 2 - 0.1, 0.33, z0, z0 + 0.95)
        pm = C["popcorn_x"]
        _box(M_BLACK, pm, ky0 + 0.35, (1, 0), (0, 1), 0.3, 0.25, z0 + 0.95, z0 + 1.1)
        _box(M_GLASS, pm, ky0 + 0.35, (1, 0), (0, 1), 0.3, 0.25, z0 + 1.1, z0 + 1.65)
        _box(_fh_mat("popred", "#b3121b", 0.4), pm, ky0 + 0.35, (1, 0), (0, 1), 0.32, 0.27, z0 + 1.65, z0 + 1.8)
        _box(_fh_mat("popcorn", "#f1dc8a", 0.9), pm, ky0 + 0.35, (1, 0), (0, 1), 0.27, 0.22, z0 + 1.1, z0 + 1.28)
        _box(M_STEEL, pm + 1.0, ky0 + 0.35, (1, 0), (0, 1), 0.17, 0.2, z0 + 0.95, z0 + 1.3)             # cheese warmer
        _box(M_BLACK, pm + 2.0, ky0 + 0.4, (1, 0), (0, 1), 0.2, 0.17, z0 + 0.95, z0 + 1.08)            # register
        _box(M_BLACK, pm + 2.0, ky0 + 0.5, (1, 0), (0, 1), 0.15, 0.02, z0 + 1.08, z0 + 1.3)
        bx = kx0 + 0.6
        _box(M_STEEL, bx, ky1 - 0.4, (1, 0), (0, 1), 0.4, 0.35, z0, z0 + 2.0)                         # glass-door fridge
        _box(M_GLASS, bx, ky1 - 0.76, (1, 0), (0, 1), 0.34, 0.01, z0 + 0.15, z0 + 1.85)
        for k, col in enumerate(("#1d4ed8", "#b91c1c", "#15803d", "#f59e0b")):
            _box(_fh_mat("can%d" % k, col, 0.3, 0.6), bx, ky1 - 0.45, (1, 0), (0, 1), 0.3, 0.25, z0 + 0.3 + k * 0.42, z0 + 0.5 + k * 0.42)
        _box(M_STEEL, bx + 1.4, ky1 - 0.35, (1, 0), (0, 1), 0.45, 0.33, z0, z0 + 0.9)                  # fryer
        _box(M_BLACK, bx + 1.4, ky1 - 0.35, (1, 0), (0, 1), 0.35, 0.25, z0 + 0.9, z0 + 0.92)
        _box(M_STEEL, bx + 2.4, ky1 - 0.35, (1, 0), (0, 1), 0.5, 0.33, z0, z0 + 0.9)                  # counter with the hot-dog roller
        for k in range(6): _cyl(M_STEEL, bx + 2.1 + k * 0.12, ky1 - 0.35, 0.025, z0 + 0.9, z0 + 0.95, 6)
        _box(M_STEEL, bx + 1.9, ky1 - 0.45, (1, 0), (0, 1), 1.1, 0.45, zc - 0.6, zc - 0.05)            # hood over the fryer line
        for k in range(4):                                                                              # shelves with boxes
            _box(M_STEEL, kx1 - 1.0, ky1 - 0.3, (1, 0), (0, 1), 0.7, 0.28, z0 + 0.3 + k * 0.5, z0 + 0.33 + k * 0.5)
            for j in range(3): _box(_fh_mat("box", "#b08a5a", 0.9), kx1 - 1.45 + j * 0.45, ky1 - 0.3, (1, 0), (0, 1), 0.18, 0.2, z0 + 0.33 + k * 0.5, z0 + 0.6 + k * 0.5)
    # ---- outside: drinking fountain, bins
    for fx in F.get("fountains", []):
        _box(M_STEEL, fx, ys - 0.25, (1, 0), (0, 1), 0.3, 0.25, z0 + 0.7, z0 + 0.95); _box(M_STEEL, fx, ys - 0.1, (1, 0), (0, 1), 0.2, 0.1, z0, z0 + 0.7)
    for bxp in F.get("bins", []):
        _cyl(_fh_mat("bin", DARK, 0.6, 0.2), bxp, ys - 0.8, 0.3, z0, z0 + 0.95, 12)


def _rgb8(h):
    return tuple(int(h[i:i + 2], 16) for i in (1, 3, 5)) + (255,)


def _pictogram(dr, word):
    """Plain restroom pictogram: head plus body (a dress shape for WOMEN)."""
    c = (245, 245, 247, 255); dr.ellipse([108, 34, 148, 74], fill=c)
    if word.upper().startswith("W"):
        dr.polygon([(128, 82), (88, 186), (168, 186)], fill=c); dr.rectangle([110, 186, 122, 236], fill=c); dr.rectangle([134, 186, 146, 236], fill=c)
    else:
        dr.rectangle([104, 82, 152, 170], fill=c); dr.rectangle([106, 170, 124, 236], fill=c); dr.rectangle([132, 170, 150, 236], fill=c)

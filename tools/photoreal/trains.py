"""Parked freight cars, exec'd by build_downtown.py after its prop helpers (src_coll, put): every car rails.py queued in
RAIL_CARS (from the LiDAR runs osm_area.py found on the tracks) becomes an instance of one of six procedural car models,
built once each: boxcar (ribbed sides, sliding door), a generic six-axle diesel locomotive (cab, long hood, fans, yellow handrails;
no railroad's livery), covered hopper (rounded roof, three bays), tank car (cylinder with
end heads), open coal hopper (black, heaped load), gondola (scrap load), auto rack (tall, perforated sides). Each has a
centre sill, two three-piece trucks with four wheels, couplers, end ladders. Paint colours vary by a stable hash, and
the cars carry no real railroad names or reporting marks. About half the boxcars, hoppers, gondolas, coal cars and auto
racks carry graffiti on their sides: invented pieces and tags from graffiti.py (decal quads just off the side sheets)."""
_TR = {}
_GRAF = {}
N_GRAF = 8                                           # distinct graffiti sheets per build (each car side picks one)


def _graf_mat(i):
    """graffiti sheet i as an alpha decal material; the PNG is generated once into the work folder"""
    if i in _GRAF: return _GRAF[i]
    import importlib.util
    sp = importlib.util.spec_from_file_location("gc_graffiti", os.path.join(os.path.dirname(os.path.abspath(__file__)), "graffiti.py"))
    gm = importlib.util.module_from_spec(sp); sp.loader.exec_module(gm)
    p = os.path.join(WORK, "photoreal", "graffiti", "graf_%02d.png" % i)
    if not os.path.exists(p): gm.make_sheet(i, p)
    m = bpy.data.materials.new("graffiti_%02d" % i); m.use_nodes = True
    nt = m.node_tree; b = nt.nodes["Principled BSDF"]
    tx = nt.nodes.new("ShaderNodeTexImage"); tx.image = bpy.data.images.load(p); tx.extension = "CLIP"
    nt.links.new(tx.outputs["Color"], b.inputs["Base Color"]); nt.links.new(tx.outputs["Alpha"], b.inputs["Alpha"])
    b.inputs["Roughness"].default_value = 0.6
    try: m.blend_method = "HASHED"
    except Exception: pass
    _GRAF[i] = m
    return m


def _car_model(kind, var, graf=-1):
    key = (kind, var, graf)
    if key in _TR: return _TR[key]
    before = set(bpy.data.objects)
    B = MB()
    pal = {"boxcar": [(0.24, 0.07, 0.04), (0.16, 0.2, 0.26), (0.3, 0.22, 0.08), (0.14, 0.18, 0.12)],
           "hopper": [(0.62, 0.62, 0.6), (0.55, 0.5, 0.42), (0.18, 0.22, 0.3), (0.5, 0.5, 0.48)],
           "tank": [(0.03, 0.03, 0.03), (0.6, 0.6, 0.58), (0.03, 0.03, 0.03)],
           "coal": [(0.05, 0.05, 0.05), (0.2, 0.08, 0.04)],
           "gondola": [(0.06, 0.06, 0.06), (0.22, 0.08, 0.05), (0.1, 0.16, 0.24)],
           "autorack": [(0.6, 0.6, 0.58), (0.45, 0.46, 0.47)],
           "loco": [(0.07, 0.07, 0.075), (0.18, 0.19, 0.2)]}[kind]
    col = pal[var % len(pal)]
    MP = (plain_mat("car_%s_%d" % (kind, var), "rusty_metal_02", tuple(min(1.0, c * 1.25) for c in col), 0.6, 0.35, 3.0) if kind != "loco"
          else plain_mat("car_loco_%d" % var, "", col, 0.45, 0.3, 1.0))
    MD = MAT_CARDARK

    def box(m, x0, x1, y0, y1, z0, z1):
        V = [(x0, y0, z0), (x1, y0, z0), (x1, y1, z0), (x0, y1, z0), (x0, y0, z1), (x1, y0, z1), (x1, y1, z1), (x0, y1, z1)]
        B.add(m, V, [[0, 3, 2, 1], [4, 5, 6, 7], [0, 1, 5, 4], [1, 2, 6, 5], [2, 3, 7, 6], [3, 0, 4, 7]])

    def cyl_x(m, x0, x1, y, z, r, n=12):
        V = [(x, y + r * math.cos(2 * math.pi * i / n), z + r * math.sin(2 * math.pi * i / n)) for x in (x0, x1) for i in range(n)]
        B.add(m, V, [[i, (i + 1) % n, n + (i + 1) % n, n + i] for i in range(n)] + [list(range(n))[::-1], [n + i for i in range(n)]])

    def cyl_y(m, x, y0, y1, z, r, n=12):
        V = [(x + r * math.cos(2 * math.pi * i / n), y, z + r * math.sin(2 * math.pi * i / n)) for y in (y0, y1) for i in range(n)]
        B.add(m, V, [[i, (i + 1) % n, n + (i + 1) % n, n + i] for i in range(n)] + [list(range(n))[::-1], [n + i for i in range(n)]])
    L = {"boxcar": 17.6, "hopper": 18.0, "tank": 18.0, "coal": 16.0, "gondola": 16.8, "autorack": 27.4, "loco": 22.6}[kind]
    h = L / 2
    # underframe, trucks, couplers, end platforms
    box(MD, -h, h, -0.35, 0.35, 0.85, 1.25)
    for tx in (-(h - 2.6), h - 2.6):
        for sy in (-0.83, 0.83):
            box(MD, tx - 1.25, tx + 1.25, sy - 0.08, sy + 0.08, 0.35, 0.85)          # side frame
            box(MD, tx - 0.35, tx + 0.35, sy - 0.1, sy + 0.1, 0.25, 0.95)            # spring nest
        box(MD, tx - 0.25, tx + 0.25, -0.9, 0.9, 0.7, 0.95)                          # bolster
        for ax in (-0.86, 0.86):
            for sy in (-0.7175, 0.7175):
                cyl_y(MD, tx + ax, sy - 0.07, sy + 0.07, 0.46, 0.46, 14)            # wheels on the rail heads
            cyl_y(MD, tx + ax, -0.72, 0.72, 0.46, 0.08, 8)                           # axle
    for sx in (-1, 1):
        box(MD, sx * h, sx * (h + 0.55), -0.18, 0.18, 0.75, 1.05)                    # coupler
        box(MD, sx * (h - 0.05), sx * (h + 0.05), -1.5, 1.5, 1.2, 1.3)               # end sill
    if kind == "boxcar":
        z0, z1 = 1.25, 4.75
        box(MP, -h, h, -1.6, 1.6, z0, z1)
        for i in range(1, int(L / 0.62)):                                            # exterior posts
            x = -h + i * 0.62
            if abs(x) < 1.7: continue
            for sy in (-1, 1): box(MP, x - 0.04, x + 0.04, sy * 1.6, sy * 1.66, z0 + 0.05, z1 - 0.05)
        for sy in (-1, 1):                                                           # sliding door + tracks
            box(MP, -1.6, 1.6, sy * 1.62, sy * 1.72, z0 + 0.05, z1 - 0.2)
            box(MD, -3.3, 3.3, sy * 1.66, sy * 1.74, z1 - 0.22, z1 - 0.12)
            box(MD, -3.3, 3.3, sy * 1.66, sy * 1.74, z0, z0 + 0.1)
        V = [(-h, -1.62, z1), (h, -1.62, z1), (h, 0, z1 + 0.15), (-h, 0, z1 + 0.15), (-h, 1.62, z1), (h, 1.62, z1)]
        B.add(MP, V, [[0, 1, 2, 3], [3, 2, 5, 4]])
    elif kind == "hopper":
        z0 = 1.3; zt = 4.6 if L > 17 else 4.25
        n = 10; prof = [(-1.6, z0 + 1.2), (-1.6, zt - 0.7)] + [(-1.6 * math.cos(math.pi * k / n * 0.5) if k < n else 0, 0) for k in range(0)]
        ring = [(-1.6, z0 + 0.9), (-1.6, zt - 0.75)] + [(-1.6 * math.cos(a), zt - 0.75 + 0.75 * math.sin(a)) for a in [math.pi / 2 * k / 6 for k in range(1, 7)]]
        ring = ring + [(-y, z) for y, z in ring[::-1]]
        V = [(x, y, z) for x in (-h + 0.4, h - 0.4) for y, z in ring]; m_ = len(ring)
        B.add(MP, V, [[i, i + 1, m_ + i + 1, m_ + i] for i in range(m_ - 1)] + [list(range(m_))[::-1], [m_ + i for i in range(m_)]])
        box(MD, -h + 1.0, h - 1.0, -0.3, 0.3, zt - 0.02, zt + 0.12)                      # roof hatch trough
        for bx in (-(h - 4.2), 0.0, h - 4.2):                                             # bays (inverted pyramids)
            V = [(bx - 2.4, -1.6, z0 + 0.9), (bx + 2.4, -1.6, z0 + 0.9), (bx + 2.4, 1.6, z0 + 0.9), (bx - 2.4, 1.6, z0 + 0.9),
                 (bx - 0.6, -0.5, z0 - 0.35), (bx + 0.6, -0.5, z0 - 0.35), (bx + 0.6, 0.5, z0 - 0.35), (bx - 0.6, 0.5, z0 - 0.35)]
            B.add(MP, V, [[0, 1, 5, 4], [1, 2, 6, 5], [2, 3, 7, 6], [3, 0, 4, 7], [4, 5, 6, 7]])
        for sx in (-1, 1): box(MP, sx * (h - 0.4), sx * (h - 0.5), -1.6, 1.6, z0 + 0.9, zt - 0.4)
    elif kind == "tank":
        cyl_x(MP, -h + 1.2, h - 1.2, 0, 2.75, 1.48, 20)
        for sx in (-1, 1):                                                                # dished heads
            V = [(sx * (h - 1.2), 1.48 * math.cos(2 * math.pi * i / 20), 2.75 + 1.48 * math.sin(2 * math.pi * i / 20)) for i in range(20)] + [(sx * (h - 0.6), 0, 2.75)]
            B.add(MP, V, [[i, (i + 1) % 20, 20] if sx > 0 else [(i + 1) % 20, i, 20] for i in range(20)])
        box(MD, -1.0, 1.0, -0.8, 0.8, 4.2, 4.5)                                           # top fittings housing
        box(MD, -h + 1.0, h - 1.0, -0.4, 0.4, 1.25, 1.5)
    elif kind in ("coal", "gondola"):
        z0 = 1.3; zt = 3.6 if kind == "coal" else 2.75
        for sy in (-1, 1): box(MP, -h + 0.3, h - 0.3, sy * 1.5, sy * 1.6, z0, zt)
        for sx in (-1, 1): box(MP, sx * (h - 0.4), sx * (h - 0.3), -1.5, 1.5, z0, zt)
        box(MP, -h + 0.3, h - 0.3, -1.5, 1.5, z0, z0 + 0.1)
        for i in range(1, int(L / 1.4)):                                                  # side stakes
            x = -h + 0.3 + i * 1.4
            for sy in (-1, 1): box(MP, x - 0.06, x + 0.06, sy * 1.6, sy * 1.68, z0, zt)
        if kind == "coal":
            for bx in (-(h - 3.6), 0.0, h - 3.6):
                V = [(bx - 2.6, -1.5, z0 + 0.4), (bx + 2.6, -1.5, z0 + 0.4), (bx + 2.6, 1.5, z0 + 0.4), (bx - 2.6, 1.5, z0 + 0.4),
                     (bx - 0.7, -0.5, z0 - 0.4), (bx + 0.7, -0.5, z0 - 0.4), (bx + 0.7, 0.5, z0 - 0.4), (bx - 0.7, 0.5, z0 - 0.4)]
                B.add(MP, V, [[0, 1, 5, 4], [1, 2, 6, 5], [2, 3, 7, 6], [3, 0, 4, 7], [4, 5, 6, 7]])
        # load: heaped coal or a lumpy scrap pile (a displaced grid)
        nx_, ny_ = 16, 5; V = []; F = []
        for i in range(nx_ + 1):
            for j in range(ny_ + 1):
                x = -h + 0.45 + (L - 0.9) * i / nx_; y = -1.45 + 2.9 * j / ny_
                edge = i in (0, nx_) or j in (0, ny_)
                bump = 0.0 if edge else (0.55 * math.sin(math.pi * j / ny_) * (0.7 + 0.3 * math.sin(i * 1.7 + var)) + ((shash((i, j, var)) % 100) / 100.0) * (0.25 if kind == "gondola" else 0.08))
                V.append((x, y, zt - 0.25 + bump))
        for i in range(nx_):
            for j in range(ny_):
                a = i * (ny_ + 1) + j; F.append([a, a + ny_ + 1, a + ny_ + 2, a + 1])
        B.add(MAT_COAL if kind == "coal" else MAT_SCRAP, V, F)
    elif kind == "autorack":
        z0, z1 = 1.3, 6.0
        box(MP, -h, h, -1.6, 1.6, z1 - 0.35, z1)                                         # roof
        for sy in (-1, 1):
            box(MAT_RACKSIDE, -h + 0.2, h - 0.2, sy * 1.55, sy * 1.6, z0 + 0.2, z1 - 0.35)    # perforated side panels
            for i in range(0, int(L / 1.5) + 1):
                x = -h + 0.2 + i * 1.5
                box(MP, x - 0.05, x + 0.05, sy * 1.6, sy * 1.66, z0, z1)
        for sx in (-1, 1): box(MP, sx * (h - 0.1), sx * h, -1.6, 1.6, z0, z1 - 0.35)    # end doors
    if kind == "loco":
        # generic six-axle road diesel (no railroad's livery): walkway deck, cab + short nose at the front, long hood,
        # radiator section and fans at the rear, fuel tank between the trucks, yellow handrails, a white stripe
        box(MP, -h, h, -1.55, 1.55, 1.25, 1.6)                                           # deck
        box(MP, h - 3.2, h - 0.6, -1.0, 1.0, 1.6, 3.3)                                    # short nose
        box(MP, h - 6.0, h - 3.2, -1.5, 1.5, 1.6, 4.4)                                    # cab
        V = [(h - 6.0, -1.5, 4.4), (h - 3.2, -1.5, 4.4), (h - 3.2, 1.5, 4.4), (h - 6.0, 1.5, 4.4), (h - 5.8, -1.3, 4.7), (h - 3.4, -1.3, 4.7), (h - 3.4, 1.3, 4.7), (h - 5.8, 1.3, 4.7)]
        B.add(MP, V, [[4, 5, 6, 7], [0, 1, 5, 4], [1, 2, 6, 5], [2, 3, 7, 6], [3, 0, 4, 7]])
        for sy in (-1, 1):
            B.add(MAT_CARGLASS, [(h - 3.18, sy * 0.2, 3.5), (h - 3.18, sy * 1.35, 3.5), (h - 3.18, sy * 1.35, 4.25), (h - 3.18, sy * 0.2, 4.25)], [[0, 1, 2, 3]])
            B.add(MAT_CARGLASS, [(h - 5.6, sy * 1.52, 3.4), (h - 4.0, sy * 1.52, 3.4), (h - 4.0, sy * 1.52, 4.2), (h - 5.6, sy * 1.52, 4.2)], [[0, 1, 2, 3]])
        box(MP, -h + 0.8, h - 6.0, -1.25, 1.25, 1.6, 4.5)                                 # long hood
        box(MD, -h + 0.9, -h + 5.5, -1.3, 1.3, 3.2, 4.45)                                 # radiator grilles
        for fx in (-h + 1.8, -h + 3.6):
            cyl_y(MD, fx, -0.2, 0.2, 4.5, 0.0, 4)
            V = [(fx + 0.8 * math.cos(2 * math.pi * i / 16), 0.8 * math.sin(2 * math.pi * i / 16), 4.56) for i in range(16)]
            B.add(MD, V, [list(range(16))])
        box(MD, -2.0, 2.0, -0.3, 0.3, 4.5, 4.9)                                           # exhaust stack housing
        box(MD, -3.5, 3.5, -1.3, 1.3, 0.45, 1.2)                                          # fuel tank
        for sy in (-1, 1):
            box(MAT_STRIPE, -h + 0.8, h - 0.6, sy * 1.26, sy * 1.28, 2.2, 2.35)            # white stripe
            box(MAT_YEL, -h + 0.2, h - 0.2, sy * 1.5, sy * 1.54, 2.55, 2.6)                # handrail
            for k in range(13):
                x = -h + 0.3 + k * (L - 0.6) / 12
                box(MAT_YEL, x - 0.02, x + 0.02, sy * 1.5, sy * 1.54, 1.6, 2.6)
        for tx in (-(h - 3.2), h - 3.2):                                                  # extra (third) axle each truck
            for sy in (-0.7175, 0.7175):
                cyl_y(MD, tx, sy - 0.07, sy + 0.07, 0.5, 0.5, 14)
        box(MAT_STRIPE, h - 0.62, h - 0.6, -0.15, 0.15, 3.0, 3.15)                         # headlight
    for sx in (-1, 1):                                                                    # end ladders / grab irons
        for sy in (-1, 1):
            x = sx * (h - 0.15); y = sy * 1.45
            for k in range(6): box(MD, x - 0.03, x + 0.03, y - 0.25, y + 0.25, 1.6 + k * 0.4, 1.63 + k * 0.4)
    if graf >= 0 and kind in GRAF_SIDES:                                                  # graffiti decals on both sides
        x0, x1, z0, z1, segs = GRAF_SIDES[kind](h)
        for sy, gi in ((-1, graf), (1, (graf + 3) % N_GRAF)):
            M_ = _graf_mat(gi)
            for a, b_, yy in segs:
                y_ = sy * yy
                ua, ub = (a - x0) / (x1 - x0), (b_ - x0) / (x1 - x0)
                if sy > 0: ua, ub = 1 - ua, 1 - ub
                V = [(a, y_, z0), (b_, y_, z0), (b_, y_, z1), (a, y_, z1)]
                F = [[0, 1, 2, 3]] if sy < 0 else [[3, 2, 1, 0]]
                UV = [[(ua, 0), (ub, 0), (ub, 1), (ua, 1)]] if sy < 0 else [[(ua, 1), (ub, 1), (ub, 0), (ua, 0)]]
                B.add(M_, V, F, UV)
    B.done("car_%s_%d_%d" % (kind, var, graf), "rail_tmp")
    c = src_coll("car_%s_%d_%d" % (kind, var, graf))
    for o in [o for o in bpy.data.objects if o not in before]: into(c, o)
    _TR[key] = c
    return c


# decal extents per car kind: x0, x1 (whole side, for the UVs), z0, z1, and pieces (a, b, y offset) that clear the
# posts, stakes and the boxcar door
GRAF_SIDES = {
    "boxcar": lambda h: (-h + 0.3, h - 0.3, 1.4, 4.5, [(-h + 0.3, -1.62, 1.665), (-1.6, 1.6, 1.725), (1.62, h - 0.3, 1.665)]),
    "hopper": lambda h: (-h + 0.5, h - 0.5, 2.25, 3.8, [(-h + 0.5, h - 0.5, 1.605)]),
    "coal": lambda h: (-h + 0.4, h - 0.4, 1.35, 3.55, [(-h + 0.4, h - 0.4, 1.685)]),
    "gondola": lambda h: (-h + 0.4, h - 0.4, 1.35, 2.7, [(-h + 0.4, h - 0.4, 1.685)]),
    "autorack": lambda h: (-h + 0.3, h - 0.3, 1.6, 5.4, [(-h + 0.3, h - 0.3, 1.67)]),
}

if globals().get("RAIL_CARS"):
    MAT_CARDARK = plain_mat("car_running_gear", "rusty_metal_02", (0.12, 0.1, 0.09), 0.7, 0.5, 1.5)
    MAT_COAL = plain_mat("coal_load", "gray_rocks", (0.06, 0.06, 0.06), 0.55, 0.0, 0.8)
    MAT_SCRAP = plain_mat("scrap_load", "rusty_metal_02", (0.35, 0.22, 0.14), 0.6, 0.6, 0.8)
    MAT_CARGLASS = glass("loco_glass", (0.03, 0.035, 0.04))
    MAT_STRIPE = plain_mat("loco_stripe", "", (0.8, 0.8, 0.78), 0.5, 0.0, 1.0)
    MAT_YEL = plain_mat("loco_handrail", "", (0.75, 0.6, 0.05), 0.5, 0.2, 1.0)
    MAT_RACKSIDE = plain_mat("autorack_side", "metal_grate_rusty" if tex_files("metal_grate_rusty") else "", (0.5, 0.5, 0.5), 0.5, 0.6, 1.0)
    for kind, x, y, z, hd, seed, ln in RAIL_CARS:
        if not clear_of_cams(x, y, 3.0): continue
        g_ = (seed // 4) % (N_GRAF * 2)                     # about half the cars are painted
        c = _car_model(kind, seed % 4, g_ if (g_ < N_GRAF and kind in GRAF_SIDES and os.environ.get("GC_NO_GRAFFITI") != "1") else -1)
        put(c, x, y, hd, "railcar", col="rail", z=z)
    if os.environ.get("GC_PRINT_CARS"):
        for q in RAIL_CARS[:40]: print("car", q[0], round(q[1], 1), round(q[2], 1), round(q[3], 2), round(q[4], 2))
    print("parked rail cars", len(RAIL_CARS), "models", len(_TR), "graffiti sheets", len(_GRAF))

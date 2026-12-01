"""Silos and storage tanks, exec'd by build_downtown.py before its building loop (shares its globals: MB, plain_mat,
TZ, ...). OSM footprints tagged man_made=silo / storage_tank (or building=silo / storage_tank) are built as round
corrugated-steel bins instead of window-walled buildings: circle fitted to the footprint (prism of the footprint when it
is not round), wall to the LiDAR top minus the roof, a shallow cone roof with radial seams, stiffener rings, a caged
ladder and a roof vent. Concrete grain silos (material=concrete, or tall narrow clusters) get plain concrete walls."""
TK = MB()
MAT_TANKW = plain_mat("tank_wall", "", (0.8, 0.8, 0.78), 0.45, 0.45, 1.0)
MAT_TANKR = plain_mat("tank_roof", "", (0.8, 0.8, 0.78), 0.5, 0.5, 1.0)
MAT_TANKC = plain_mat("silo_concrete", "concrete_wall_008", (0.78, 0.76, 0.72), 0.9, 0.0, 3.0)
MAT_TANKS = plain_mat("tank_steel", "", (0.45, 0.46, 0.47), 0.5, 0.8, 1.0)


def is_tank(b):
    t = b["tags"]
    return t.get("man_made") in ("silo", "storage_tank") or t.get("building") in ("silo", "storage_tank")


def tank(b, pg, h, ground):
    t = b["tags"]
    c = pg.centroid; r = math.sqrt(pg.area / math.pi)
    hull = pg.minimum_rotated_rectangle
    round_ = pg.area / max(hull.area, 1e-6) < 0.86 and pg.area / max(hull.area, 1e-6) > 0.7
    conc = t.get("material") == "concrete" or (t.get("man_made") == "silo" and h > 3.2 * 2 * r)
    wallm = MAT_TANKC if conc else MAT_TANKW
    rise = min(r * 0.36, h * 0.25) if not conc else 0.6
    zw = ground + max(2.5, h - rise)
    if round_:
        n = max(16, min(64, int(r * 3)))
        ring = [(c.x + r * math.cos(2 * math.pi * i / n), c.y + r * math.sin(2 * math.pi * i / n)) for i in range(n)]
    else:
        ring = list(pg.exterior.coords)[:-1]; n = len(ring)
    V = [(x, y, ground - 0.3) for x, y in ring] + [(x, y, zw) for x, y in ring]
    TK.add(wallm, V, [[i, (i + 1) % n, n + (i + 1) % n, n + i] for i in range(n)])
    # roof: shallow cone to a small top ring; radial seams
    apex = ground + h
    top = [(c.x + (x - c.x) * 0.06, c.y + (y - c.y) * 0.06, apex) for x, y in ring]
    eave = [(x + (x - c.x) / max(r, 1) * 0.25, y + (y - c.y) / max(r, 1) * 0.25, zw) for x, y in ring]
    V = eave + top + [(c.x, c.y, apex + 0.05)]
    F = [[i, (i + 1) % n, n + (i + 1) % n, n + i] for i in range(n)] + [[n + i, n + (i + 1) % n, 2 * n] for i in range(n)]
    TK.add(MAT_TANKC if conc else MAT_TANKR, V, F)
    if not conc:
        for i in range(0, n, 2):                  # radial seams / ribs
            a = eave[i]; bt = top[i]
            dx, dy = -(a[1] - c.y), a[0] - c.x; dl = math.hypot(dx, dy) or 1; dx, dy = dx / dl * 0.06, dy / dl * 0.06
            TK.add(MAT_TANKS, [(a[0] - dx, a[1] - dy, a[2] + 0.05), (a[0] + dx, a[1] + dy, a[2] + 0.05), (bt[0] + dx, bt[1] + dy, bt[2] + 0.05), (bt[0] - dx, bt[1] - dy, bt[2] + 0.05)], [[0, 1, 2, 3]])
        for zz in [ground + k for k in range(3, int(zw - ground), 3)]:       # stiffener rings
            V = [(c.x + (x - c.x) * (1 + 0.06 / max(r, 1)), c.y + (y - c.y) * (1 + 0.06 / max(r, 1)), zz + dz) for dz in (0, 0.12) for x, y in ring] if round_ else []
            if V: TK.add(MAT_TANKW, V, [[i, (i + 1) % n, n + (i + 1) % n, n + i] for i in range(n)])
    # caged ladder up one side + roof vent
    x0, y0 = ring[0]; ox, oy = (x0 - c.x), (y0 - c.y); ol = math.hypot(ox, oy) or 1; ox, oy = ox / ol, oy / ol
    lx, ly = x0 + ox * 0.5, y0 + oy * 0.5; px_, py_ = -oy, ox
    for sg in (-0.25, 0.25):
        TK.add(MAT_TANKS, [(lx + px_ * sg, ly + py_ * sg, ground), (lx + px_ * (sg + 0.05), ly + py_ * (sg + 0.05), ground),
                           (lx + px_ * (sg + 0.05), ly + py_ * (sg + 0.05), zw + 1.0), (lx + px_ * sg, ly + py_ * sg, zw + 1.0)], [[0, 1, 2, 3]])
    for zz in [ground + 2.5 + k * 1.2 for k in range(int((zw - ground - 2.5) / 1.2))]:
        TK.add(MAT_TANKS, [(lx - px_ * 0.35, ly - py_ * 0.35, zz), (lx + px_ * 0.35, ly + py_ * 0.35, zz),
                           (lx + px_ * 0.35 + ox * 0.75, ly + py_ * 0.35 + oy * 0.75, zz + 0.04), (lx - px_ * 0.35 + ox * 0.75, ly - py_ * 0.35 + oy * 0.75, zz + 0.04)], [[0, 1, 2, 3]])
    v0 = (c.x, c.y)
    TK.add(MAT_TANKS, [(v0[0] - 0.6, v0[1] - 0.6, apex), (v0[0] + 0.6, v0[1] - 0.6, apex), (v0[0] + 0.6, v0[1] + 0.6, apex),
                       (v0[0] - 0.6, v0[1] + 0.6, apex), (v0[0] - 0.6, v0[1] - 0.6, apex + 1.2), (v0[0] + 0.6, v0[1] - 0.6, apex + 1.2),
                       (v0[0] + 0.6, v0[1] + 0.6, apex + 1.2), (v0[0] - 0.6, v0[1] + 0.6, apex + 1.2)],
           [[4, 5, 6, 7], [0, 1, 5, 4], [1, 2, 6, 5], [2, 3, 7, 6], [3, 0, 4, 7]])

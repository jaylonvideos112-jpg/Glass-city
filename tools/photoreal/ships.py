"""Moored museum ships (the Col. James M. Schoonmaker lake freighter and the tug Ohio at the Museum of the Great Lakes),
exec'd by build_downtown.py after campus.py (shares SP, plain_mat, glass, tris, polys, WATER_Z, CAMPUSES). A campus
JSON lists "ships": [{"kind": "laker" | "tug", "outline": plan polygon of the hull at deck level (OSM), "bow": [x, y]
(a point at the bow end), "freeboard": m above the water, "hull": "#rrggbb", "deck": "#rrggbb", "house": "#rrggbb",
"stack": "#rrggbb", "band": "#rrggbb"}].
A laker gets: the hull walls down into the water in the hull colour with a white boot line, the main deck, a row of
hatch covers along the cargo hold, a raised forecastle with a three-storey white pilothouse and windows at the bow,
the aft deckhouse with lifeboat davits and the smokestack (band colour round it) at the stern, masts and rails.
A tug gets a hull, deck, a two-level white cabin with a wheelhouse, and a stack. Proportions from the 1911 laker
type (617 ft long, 64 ft beam); paint follows the aerial and is otherwise estimated."""
from shapely.geometry import Polygon as _SPg, Point as _SPt, LineString as _SLs


def _ship_mats(S):
    return {"hull": plain_mat("sh_hull", "rusty_metal_02", tuple(min(1.0, c * 1.3) for c in _hexlin(S.get("hull", "#5a1c18"))), 0.6, 0.3, 3.0),
            "boot": plain_mat("sh_boot", "", (0.85, 0.85, 0.82), 0.6, 0.2, 1.0),
            "deck": plain_mat("sh_deck", "rusty_metal_02", tuple(min(1.0, c * 1.3) for c in _hexlin(S.get("deck", "#7a3424"))), 0.75, 0.3, 2.0),
            "hatch": plain_mat("sh_hatch", "box_profile_metal_sheet", tuple(min(1.0, c * 1.3) for c in _hexlin(S.get("deck", "#7a3424"))), 0.6, 0.5, 1.2),
            "house": plain_mat("sh_house", "concrete_wall_008", _hexlin(S.get("house", "#efeee8")), 0.6, 0.1, 2.0),
            "glass": glass("sh_glass", (0.04, 0.05, 0.06), 0.03),
            "stack": plain_mat("sh_stack", "", _hexlin(S.get("stack", "#1a1a1a")), 0.5, 0.4, 1.0),
            "band": plain_mat("sh_band", "", _hexlin(S.get("band", "#b0322a")), 0.5, 0.3, 1.0),
            "rail": plain_mat("sh_rail", "", (0.85, 0.85, 0.82), 0.4, 0.6, 1.0),
            "dark": plain_mat("sh_dark", "", (0.05, 0.05, 0.05), 0.6, 0.4, 1.0)}


def _sbox(m, cx, cy, u, v, hu, hv, z0, z1):
    _box(m, cx, cy, u, v, hu, hv, z0, z1)


def build_ship(S):
    M = _ship_mats(S); hull = _SPg(S["outline"]).buffer(0)
    r = hull.minimum_rotated_rectangle; cs = list(r.exterior.coords)[:4]
    e = sorted(((math.dist(cs[i], cs[(i + 1) % 4]), cs[i], cs[(i + 1) % 4]) for i in range(4)), reverse=True)
    L = e[0][0]; a, b = e[0][1], e[0][2]; u = ((b[0] - a[0]) / L, (b[1] - a[1]) / L)
    c = hull.centroid; bow = S["bow"]
    if (bow[0] - c.x) * u[0] + (bow[1] - c.y) * u[1] < 0: u = (-u[0], -u[1])          # u points to the bow
    v = (-u[1], u[0]); B_ = min(e[2][0], e[3][0])
    W = lambda s, t: (c.x + u[0] * s + v[0] * t, c.y + u[1] * s + v[1] * t)
    zw = WATER_Z; fb = S.get("freeboard", 5.5); zd = zw + fb
    ring = list(hull.exterior.coords)
    for (ax, ay), (bx, by) in zip(ring, ring[1:]):                                     # hull sides and boot line
        SP.add(M["hull"], [(ax, ay, zw - 1.5), (bx, by, zw - 1.5), (bx, by, zd), (ax, ay, zd)], [[0, 1, 2, 3]])
        SP.add(M["boot"], [(ax, ay, zw - 0.05), (bx, by, zw - 0.05), (bx, by, zw + 0.35), (ax, ay, zw + 0.35)], [[0, 1, 2, 3]])
    for t in tris(hull): SP.add(M["deck"], [(x, y, zd) for x, y in t], [[0, 1, 2]])
    deck_in = hull.buffer(-0.3)
    for p in polys(deck_in):                                                            # bulwark / rail round the deck
        cs2 = list(p.exterior.coords)
        for (ax, ay), (bx, by) in zip(cs2, cs2[1:]):
            SP.add(M["rail"], [(ax, ay, zd + 0.95), (bx, by, zd + 0.95), (bx, by, zd + 1.0), (ax, ay, zd + 1.0)], [[0, 1, 2, 3]])
    if S.get("kind", "laker") == "laker":
        fwd, aft = L / 2, -L / 2
        # forecastle: raised deck at the bow with the pilothouse on it
        fc = hull.intersection(_SPg([W(fwd - 18, -40), W(fwd + 5, -40), W(fwd + 5, 40), W(fwd - 18, 40)]))
        for p in polys(fc):
            for t in tris(p): SP.add(M["deck"], [(x, y, zd + 2.6) for x, y in t], [[0, 1, 2]])
            cs2 = list(p.exterior.coords)
            for (ax, ay), (bx, by) in zip(cs2, cs2[1:]): SP.add(M["hull"], [(ax, ay, zd), (bx, by, zd), (bx, by, zd + 2.6), (ax, ay, zd + 2.6)], [[0, 1, 2, 3]])
        hx = fwd - 12.0
        for lv, (hu_, hv_) in enumerate(((5.0, B_ * 0.36), (4.2, B_ * 0.32), (3.2, B_ * 0.42))):           # three storeys, wheelhouse widest with wings
            z0 = zd + 2.6 + lv * 2.7; _sbox(M["house"], *W(hx, 0), u, v, hu_, hv_, z0, z0 + 2.7)
            for s_ in (-1, 1):
                for k in range(-2, 3):
                    gx, gy = W(hx + k * hu_ * 0.35, s_ * (hv_ + 0.02))
                    _sbox(M["glass"], gx, gy, u, v, 0.4, 0.02, z0 + 1.0, z0 + 2.0)
            _sbox(M["glass"], *W(hx + hu_ + 0.02, 0), u, v, 0.02, hv_ * 0.85, z0 + 1.0, z0 + 2.1)
        _sbox(M["dark"], *W(hx, 0), u, v, 3.4, B_ * 0.44, zd + 2.6 + 8.1, zd + 2.6 + 8.35)
        _cyl(M["rail"], *W(hx - 2.0, 0), 0.12, zd + 10.7, zd + 17.0, 8)                  # foremast
        # cargo hold: hatch covers every 7.3 m (24 ft) from behind the forecastle to the aft house
        x = fwd - 22.0
        while x > aft + 34.0:
            _sbox(M["hatch"], *W(x, 0), u, v, 2.6, B_ * 0.32, zd, zd + 0.7)
            x -= 7.3
        # aft deckhouse, lifeboats, smokestack
        ax_ = aft + 14.0
        _sbox(M["house"], *W(ax_, 0), u, v, 12.0, B_ * 0.42, zd, zd + 3.0)
        _sbox(M["house"], *W(ax_ - 1.0, 0), u, v, 8.5, B_ * 0.34, zd + 3.0, zd + 5.6)
        for s_ in (-1, 1):
            for k in range(-4, 5):
                gx, gy = W(ax_ + k * 2.4, s_ * (B_ * 0.42 + 0.02)); _sbox(M["glass"], gx, gy, u, v, 0.45, 0.02, zd + 1.2, zd + 2.2)
            lx, ly = W(ax_ - 4.0, s_ * (B_ * 0.42 + 0.9))
            _sbox(M["house"], lx, ly, u, v, 3.2, 0.9, zd + 3.4, zd + 4.4)                    # lifeboat
            _sbox(M["band"], lx, ly, u, v, 3.25, 0.92, zd + 3.4, zd + 3.6)
        sx_, sy_ = W(ax_ - 3.0, 0)
        _cyl(M["stack"], sx_, sy_, 1.6, zd + 5.6, zd + 19.5, 18)
        _cyl(M["band"], sx_, sy_, 1.63, zd + 15.6, zd + 17.2, 18)
        _cyl(M["rail"], *W(aft + 3.0, 0), 0.12, zd + 3.0, zd + 12.0, 8)                    # mainmast
    else:                                                                                  # tug
        _sbox(M["house"], *W(-0.5, 0), u, v, L * 0.24, B_ * 0.36, zd, zd + 2.4)
        _sbox(M["house"], *W(L * 0.08, 0), u, v, L * 0.09, B_ * 0.3, zd + 2.4, zd + 4.6)
        for s_ in (-1, 1):
            gx, gy = W(L * 0.08, s_ * (B_ * 0.3 + 0.02)); _sbox(M["glass"], gx, gy, u, v, L * 0.07, 0.02, zd + 3.3, zd + 4.2)
        _sbox(M["glass"], *W(L * 0.17 + 0.02, 0), u, v, 0.02, B_ * 0.26, zd + 3.3, zd + 4.2)
        sx_, sy_ = W(-L * 0.06, 0); _cyl(M["stack"], sx_, sy_, 0.55, zd + 2.4, zd + 6.2, 14); _cyl(M["band"], sx_, sy_, 0.57, zd + 5.0, zd + 5.6, 14)
    print("ship", S.get("name", S.get("kind")), "length", round(L, 1), "beam", round(B_, 1))


for C_ in CAMPUSES:
    for S_ in C_.get("ships", []):
        if not area.buffer(100).disjoint(_SPg(S_["outline"])): build_ship(S_)

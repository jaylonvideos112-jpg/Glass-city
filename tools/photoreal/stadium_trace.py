"""Draft a school stadium for stadiums.py from OSM (the football pitch and the track) and full-density LiDAR (stands,
press box, light towers, scoreboard), written in the field's local frame (x across the field, y along it, metres
from the field centre). The hand pass adds colours, end-zone words, surfaces and anything the LiDAR can't see.
usage: python3 tools/photoreal/stadium_trace.py AREA.json LIDARDIR OUT.json [pitch_osm_id]"""
import sys, json, math
import numpy as np
from shapely.geometry import Polygon, Point
from shapely import affinity


def rect_frame(pg):
    mr = list(pg.minimum_rotated_rectangle.exterior.coords)
    e = max(((mr[i], mr[i + 1]) for i in range(4)), key=lambda s: math.dist(*s))
    u = (e[1][0] - e[0][0], e[1][1] - e[0][1]); n = math.hypot(*u); u = (u[0] / n, u[1] / n)
    return (pg.centroid.x, pg.centroid.y), u


def main():
    A = json.load(open(sys.argv[1])); LD = sys.argv[2]; OUT = sys.argv[3]; PID = sys.argv[4] if len(sys.argv) > 4 else None
    d = np.load(LD + "/hag.npz"); H = d["hag"]; X0, Y0, c = float(d["x0"]), float(d["y0"]), float(d["cell"])
    pitches = [a for a in A["areas"] if a["tags"].get("leisure") == "pitch" and "american_football" in a["tags"].get("sport", "")]
    if PID: pitches = [a for a in A["areas"] if a["id"] == PID]
    P = max(pitches, key=lambda a: Polygon(a["ring"]).buffer(0).area); pg = Polygon(P["ring"]).buffer(0)
    o, u = rect_frame(pg); r = (u[1], -u[0])
    if u[1] < 0 or (abs(u[1]) < 1e-6 and u[0] < 0): u = (-u[0], -u[1]); r = (u[1], -u[0])     # along-axis points north-ish
    loc = lambda x, y: ((x - o[0]) * r[0] + (y - o[1]) * r[1], (x - o[0]) * u[0] + (y - o[1]) * u[1])
    wld = lambda a, b: (o[0] + a * r[0] + b * u[0], o[1] + a * r[1] + b * u[1])
    hz = lambda x, y: float(H[int((y - Y0) / c), int((x - X0) / c)]) if 0 <= int((y - Y0) / c) < H.shape[0] and 0 <= int((x - X0) / c) < H.shape[1] else 0.0
    # sample the LiDAR on a local grid (0.5 m) out to 70 m across, 110 m along
    xs = np.arange(-70, 70.01, 0.5); ys = np.arange(-110, 110.01, 0.5)
    G = np.array([[hz(*wld(a, b)) for a in xs] for b in ys])
    G = np.maximum(G, np.roll(G, 1, 0))                                                    # fill single missing returns
    import cv2
    k_ = np.ones((5, 5), np.float32) / 25; mu = cv2.filter2D(G.astype(np.float32), -1, k_)
    sd = np.sqrt(np.maximum(cv2.filter2D((G * G).astype(np.float32), -1, k_) - mu * mu, 0))
    TREE = cv2.dilate(((G > 2.5) & (sd > 1.6)).astype(np.uint8), np.ones((5, 5), np.uint8)) > 0     # rough canopy, not stands
    Gs = np.where(TREE, 0, G)
    tracks = [a for a in A["areas"] if a["tags"].get("leisure") == "track" and Polygon(a["ring"]).buffer(0).intersects(pg.buffer(30))]
    track = None; skip = [P["id"]]
    if tracks:
        tp = Polygon(tracks[0]["ring"]).buffer(0); skip.append(tracks[0]["id"])
        lp = Polygon([loc(x, y) for x, y in tp.exterior.coords]); bx0, by0, bx1, by1 = lp.bounds
        Bw = (bx1 - bx0) / 2; Al = (by1 - by0) / 2
        lanes = 8 if Bw - 26 > 13.5 else 6
        track = {"inner_radius": round(Bw - lanes * 1.22 - 0.6, 2), "straight": round(2 * (Al - Bw), 2), "lanes": lanes, "lane_w": 1.22, "color": "#7a2e22", "apron": 2.0}
        o2 = wld((bx0 + bx1) / 2, (by0 + by1) / 2); o = (round(o2[0], 2), round(o2[1], 2))
    edge = (track["inner_radius"] + track["lanes"] * track["lane_w"] + 1.0) if track else 27.0
    stands = {}
    for side in (-1, 1):
        cols = [i for i, a in enumerate(xs) if side * a > edge and side * a < edge + 30]
        cov = [(xs[i], float((Gs[:, i] > 0.8).mean()), Gs[:, i]) for i in cols]
        on = [t for t in cov if t[1] > 0.12]
        if len(on) < 4: continue
        # contiguous run nearest the field
        on.sort(key=lambda t: abs(t[0])); run = [on[0]]
        for t in on[1:]:
            if abs(abs(t[0]) - abs(run[-1][0])) <= 1.01: run.append(t)
            else: break
        front, back = run[0][0], run[-1][0]
        band = Gs[:, [list(xs).index(t[0]) for t in run]]
        rows_on = np.where((band > 0.8).mean(1) > 0.5)[0]
        if not len(rows_on): continue
        y0, y1 = float(ys[rows_on.min()]), float(ys[rows_on.max()])
        sub = band[rows_on.min():rows_on.max() + 1]
        fz = float(np.median(sub[:, :2][sub[:, :2] > 0.5])) if (sub[:, :2] > 0.5).any() else 1.0
        bz = float(np.percentile(sub[:, -3:][sub[:, -3:] > 0.5], 60)) if (sub[:, -3:] > 0.5).any() else fz + 2
        rows = max(3, int(round(abs(back - front) / 0.78)))
        st = {"side": side, "front": round(front, 1), "back": round(back, 1), "y0": round(y0, 1), "y1": round(y1, 1), "front_z": round(fz, 1), "back_z": round(bz, 1), "rows": rows, "coverage": round(float(np.mean([t[1] for t in run])), 2)}
        # press box: well above the back row
        hi = np.argwhere(sub > bz + 1.8)
        if len(hi) > 8:
            yy = ys[rows_on.min() + hi[:, 0]]; xx = np.array([run[j][0] for j in hi[:, 1]])
            st["press_box"] = {"x0": round(float(min(xx.min(), xx.max())), 1), "x1": round(float(max(xx.min(), xx.max())) + 0.5, 1), "y0": round(float(yy.min()), 1), "y1": round(float(yy.max()) + 0.5, 1), "z0": round(bz, 1), "z1": round(float(np.percentile(sub[sub > bz + 1.8], 90)), 1)}
        stands[side] = st
    # light towers: narrow spikes over 14 m
    poles = []
    for (j, i) in np.argwhere(G > 14):
        a, b = xs[i], ys[j]
        ring_ = G[max(j - 10, 0):j + 11, max(i - 10, 0):i + 11]
        if np.median(ring_) > 3.0: continue                       # inside a tree crown, not a lone mast
        if abs(a) < edge - 2 and abs(b) < 60: continue
        if any(math.hypot(a - p[0], b - p[1]) < 4 for p in poles):
            k = [q for q in range(len(poles)) if math.hypot(a - poles[q][0], b - poles[q][1]) < 4][0]
            poles[k][2] = max(poles[k][2], float(G[j, i])); continue
        poles.append([float(a), float(b), float(G[j, i])])
    poles = [[round(a, 1), round(b, 1), round(h, 1)] for a, b, h in poles if h < 40]
    # scoreboard: the tallest thing 4-12 m high beyond either end, near the axis
    sb = None
    for sg in (-1, 1):
        cand = [(float(G[j, i]), xs[i], ys[j]) for j, i in np.argwhere((G > 4) & (G < 12)) if sg * ys[j] > 55 and abs(xs[i]) < 20]
        if cand:
            h, a, b = max(cand); sb = {"x": round(a, 1), "y": round(b, 1), "top": round(h, 1), "w": 7.3, "h": 3.0, "faces": [0.0, -float(sg)]}
    home = max(stands.values(), key=lambda s: (s.get("press_box") is not None, (s["y1"] - s["y0"]) * abs(s["back"] - s["front"]))) if stands else None
    vis = [s for s in stands.values() if s is not home]
    out = {"_draft": "stadium_trace.py: check against the aerial, then set colours / words / surfaces",
           "frame": {"origin": [round(o[0], 2), round(o[1], 2)], "axis": [round(u[0], 4), round(u[1], 4)]},
           "osm_pitch": skip, "field_centre": [0.0, 0.0], "field_axis": [0.0, 1.0], "track": track,
           "home_stands": home and {k: v for k, v in home.items() if k != "press_box"}, "press_box": home and home.get("press_box"),
           "visitor_stands": vis[0] if vis else None, "light_poles": poles, "scoreboard": sb, "goal_lines_y": [-54.86 + 9.14, 54.86 - 9.14],
           "endzones": ["", ""], "colors": {"royal": "#1f3f9e", "gold": "#f2b51c", "navy": "#1e2a5c"}}
    json.dump(out, open(OUT, "w"), indent=1)
    print(json.dumps({k: out[k] for k in ("frame", "track", "home_stands", "press_box", "visitor_stands", "scoreboard")}, indent=0)[:2500]); print("poles", poles)


if __name__ == "__main__":
    main()

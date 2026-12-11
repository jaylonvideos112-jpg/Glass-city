"""Street-view video of the photoreal fleet driving through a built map cell (owner, 2026-12-10: "Let me see a video of
new cars driving through the city from a street view").

usage: bpyenv/bin/python -I tools/photoreal/drive_video.py -- CELL.blend CARS_DIR ROAD.json OUT_DIR
        [cam=x,y:tx,ty] [frames=192] [fps=24] [res=960x540] [samples=12] [cars=model,model,...] [seed=1] [frame=N]

ROAD.json: the street's centreline in plan metres ([[x, y], ...], south to north), e.g. from the cell's area.json.
Full photoreal cars (photocar.py .blend files: ~330k triangles, all materials, real wheels) are appended, each with
its own paint, and drive the street's four lanes (northbound on the east side, 3.6 m lanes) at 30-40 mph, wheels
turning with the distance driven, bodies following the DEM ground. The camera stands on the corner at eye height.
Frames go to OUT_DIR/f_####.png (frame=N renders one test frame); make the mp4 with ffmpeg afterwards.
"""
import bpy, sys, os, json, math, random
import numpy as np
from mathutils import Vector, Matrix, Euler

argv = sys.argv[sys.argv.index("--") + 1:]
opts = dict(a.split("=", 1) for a in argv if "=" in a)
pos = [a for a in argv if "=" not in a]
CELL, CARS, ROAD, OUT = pos
os.makedirs(OUT, exist_ok=True)
WORK = os.environ.get("GC_WORK", "/home/claude/gcwork"); DATUM = 176.0
_dem = {}


def TZ(x, y):
    gx = x / 4.0 - 0.5; gy = y / 4.0 - 0.5
    i0 = math.floor(gx); j0 = math.floor(gy); fx = gx - i0; fy = gy - j0; v = 0.0
    for di, dj, w in ((0, 0, (1 - fx) * (1 - fy)), (1, 0, fx * (1 - fy)), (0, 1, (1 - fx) * fy), (1, 1, fx * fy)):
        ci, cj = i0 + di, j0 + dj; k = (ci // 125, cj // 125)
        if k not in _dem:
            f = os.path.join(WORK, "lidar", "dem", "%d_%d.npz" % k)
            _dem[k] = np.load(f)["h"].astype(np.float32) / 100.0 + 150.0 - DATUM if os.path.exists(f) else None
        t = _dem[k]; v += w * (float(t[124 - cj % 125, ci % 125]) if t is not None else 0.0)
    return v


# --- the street: smooth the OSM centreline (dual ways, kinks) and resample every 2 m
P = np.array(json.load(open(ROAD)), float)
ys = np.arange(P[:, 1].min(), P[:, 1].max(), 2.0)
xs = np.interp(ys, P[:, 1], P[:, 0])
k = 15; xs = np.convolve(np.pad(xs, k, mode="edge"), np.ones(2 * k + 1) / (2 * k + 1), mode="valid")
C = np.stack([xs, ys], 1)
seg = np.diff(C, axis=0); sl = np.hypot(*seg.T); S = np.concatenate([[0], np.cumsum(sl)])


def at(s, off):
    """plan point and heading at arc length s, `off` metres to the right of the northbound direction"""
    s = min(max(s, 0), S[-1] - 0.01); i = int(np.searchsorted(S, s) - 1); i = max(0, min(i, len(seg) - 1))
    t = (s - S[i]) / sl[i]; p = C[i] + seg[i] * t; d = seg[i] / sl[i]
    return p + np.array([d[1], -d[0]]) * off, math.atan2(d[1], d[0])


bpy.ops.wm.open_mainfile(filepath=CELL)
sc = bpy.context.scene
FPS = int(opts.get("fps", 24)); NF = int(opts.get("frames", 192))
sc.render.fps = FPS; sc.frame_start = 1; sc.frame_end = NF
rng = random.Random(int(opts.get("seed", 1)))
models = opts.get("cars", ",".join(sorted(f[:-6] for f in os.listdir(CARS) if f.endswith(".blend")))).split(",")
PAL = ["#f2f2f0", "#f2f2f0", "#111214", "#111214", "#5d6166", "#9ea3a8", "#1d3d6b", "#7a1414", "#c9bfae", "#2f4a2f", "#8c8f93"]

# camera on the corner
cam_s = opts.get("cam", "")
if cam_s:
    a_, b_ = cam_s.split(":"); cx, cy = map(float, a_.split(",")); tx, ty = map(float, b_.split(","))
else:
    (cx, cy), _ = at(200.0, 11.5); (tx, ty), _ = at(330.0, -2.0)
cam = bpy.data.objects.new("video_cam", bpy.data.cameras.new("video_cam")); sc.collection.objects.link(cam); sc.camera = cam
cp = Vector((cx, cy, TZ(cx, cy) + 1.65)); tp = Vector((tx, ty, TZ(tx, ty) + 1.4))
cam.location = cp; cam.rotation_euler = (tp - cp).to_track_quat("-Z", "Y").to_euler(); cam.data.lens = float(opts.get("lens", 28))
cam_s_along = float(np.argmin(np.hypot(C[:, 0] - cx, C[:, 1] - cy)) * 2.0)


def load_car(model, paint, name):
    with bpy.data.libraries.load(os.path.join(CARS, model + ".blend"), link=False) as (src, dst):
        dst.objects = [n for n in src.objects]
    root = bpy.data.objects.new(name, None); sc.collection.objects.link(root)
    wheels = []
    pm = None
    for o in dst.objects:
        if o is None or o.type not in ("MESH", "CURVE"): continue
        sc.collection.objects.link(o); o.parent = root
        for sl_ in o.material_slots:
            if sl_.material and sl_.material.name.startswith("paint"):
                if pm is None:
                    pm = sl_.material.copy(); b = pm.node_tree.nodes.get("Principled BSDF")
                    rgb = tuple((int(paint[k:k + 2], 16) / 255.0) ** 2.2 for k in (1, 3, 5))
                    for nd in pm.node_tree.nodes:                    # car_paint: base colour node(s)
                        if nd.type == "RGB": nd.outputs[0].default_value = (*rgb, 1)
                    if b and not any(nd.type == "RGB" for nd in pm.node_tree.nodes) and not b.inputs["Base Color"].is_linked:
                        b.inputs["Base Color"].default_value = (*rgb, 1)
                sl_.material = pm
        if o.name.startswith("wheel"): wheels.append(o)
    return root, wheels


cars = []
lanes = [(1.9, 1), (5.4, 1), (-1.9, -1), (-5.4, -1)]          # (offset right of northbound, direction)
n_cars = int(opts.get("n", 12))
for i in range(n_cars):
    off, dr = lanes[i % 4]
    v = rng.uniform(13.4, 17.4) * dr                              # 30-39 mph
    # spread start points so cars pass the camera during the clip
    s0 = cam_s_along - v * NF / FPS * rng.uniform(0.2, 0.9) + rng.uniform(-25, 25)
    m = models[i % len(models)]
    root, wheels = load_car(m, rng.choice(PAL), "drive_%02d" % i)
    cars.append((root, wheels, off, v, s0))

for f in range(1, NF + 1):            # a key every frame (no curve easing between keys)
    t = (f - 1) / FPS
    for root, wheels, off, v, s0 in cars:
        s = s0 + v * t
        (x, y), hd = at(s, off * (1 if v > 0 else 1))
        if v < 0: hd += math.pi
        (xf, yf), _ = at(s + 1.4 * (1 if v > 0 else -1), off); (xr, yr), _ = at(s - 1.4 * (1 if v > 0 else -1), off)
        pitch = math.atan2(TZ(xf, yf) - TZ(xr, yr), 2.8)
        root.location = (x, y, TZ(x, y)); root.rotation_euler = (0, -pitch, hd)
        root.keyframe_insert("location", frame=f); root.keyframe_insert("rotation_euler", frame=f)
        for w in wheels:
            r = max(w.dimensions.z / 2, 0.25)
            w.rotation_euler = (0, abs(v) * t / r, 0); w.keyframe_insert("rotation_euler", frame=f)

sc.render.engine = "CYCLES"; sc.cycles.samples = int(opts.get("samples", 12)); sc.cycles.use_denoising = True
rx, ry = map(int, opts.get("res", "960x540").split("x")); sc.render.resolution_x, sc.render.resolution_y = rx, ry
sc.render.image_settings.file_format = "PNG"
if opts.get("frame"):
    sc.frame_set(int(opts["frame"])); sc.render.filepath = os.path.join(OUT, "test.png"); bpy.ops.render.render(write_still=True)
else:
    f0 = int(opts.get("from", 1)); f1 = int(opts.get("to", NF))
    for f in range(f0, f1 + 1):
        p = os.path.join(OUT, "f_%04d.png" % f)
        if os.path.exists(p): continue
        sc.frame_set(f); sc.render.filepath = p; bpy.ops.render.render(write_still=True); print("frame", f, flush=True)

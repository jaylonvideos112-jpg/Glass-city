"""Full-density LiDAR height grid for a hand build: downloads the USGS 2016 EPT points for a plan-metre box
(tools/pipeline/lidar_fetch.py, depth 10; EPT=OH_Statewide_Phase1_1_2019 DEPTH=12 for the 2019 survey, which
has buildings finished after 2016) and writes a 0.5 m height-above-ground grid (top of non-ground returns
minus the ground surface). Kept outside the repo.
usage: python3 tools/photoreal/lidar_hag.py X0 Y0 X1 Y1 OUTDIR      -> OUTDIR/hag.npz (hag, ground, x0, y0, cell)
       python3 tools/photoreal/lidar_hag.py measure OUTDIR X0 Y0 X1 Y1   -> height percentiles inside a box"""
import sys, os, math, glob, subprocess
import numpy as np

LAT0, LON0, R = 41.6528, -83.5379, 6378137.0
COSLAT = math.cos(math.radians(LAT0)); CELL = 0.5
HERE = os.path.dirname(os.path.abspath(__file__))


def plan_to_ll(x, y): return LON0 + x / (R * COSLAT) * 180 / math.pi, LAT0 + y / R * 180 / math.pi


def build(X0, Y0, X1, Y1, OUT):
    import laspy
    os.makedirs(OUT, exist_ok=True)
    w, s = plan_to_ll(X0, Y0); e, n = plan_to_ll(X1, Y1)
    subprocess.run(["python3", os.path.join(HERE, "..", "pipeline", "lidar_fetch.py"), str(s), str(w), str(n), str(e), os.environ.get("DEPTH", "10"), OUT], check=True)
    nx, ny = int((X1 - X0) / CELL), int((Y1 - Y0) / CELL)
    top = np.full((ny, nx), -1e9, np.float32); gmin = np.full((ny, nx), 1e9, np.float32)
    hn_cnt = np.zeros((ny, nx), np.int32); hn_top = np.full((ny, nx), -1e9, np.float32)
    bad = []                    # a download cut off by the proxy leaves a truncated .laz: delete, fetch again, re-read
    for f in glob.glob(os.path.join(OUT, "laz", "*.laz")):
        try: laspy.read(f)
        except Exception: bad.append(f); os.remove(f)
    if bad:
        print("refetching", len(bad), "truncated tiles")
        subprocess.run(["python3", os.path.join(HERE, "..", "pipeline", "lidar_fetch.py"), str(s), str(w), str(n), str(e), os.environ.get("DEPTH", "10"), OUT], check=True)
    for f in glob.glob(os.path.join(OUT, "laz", "*.laz")):
        L = laspy.read(f)
        mx, my, z = np.asarray(L.x), np.asarray(L.y), np.asarray(L.z)
        lon = mx / 20037508.34 * 180; lat = np.degrees(2 * np.arctan(np.exp(my / 20037508.34 * math.pi)) - math.pi / 2)
        px = (lon - LON0) * math.pi / 180 * R * COSLAT; py = (lat - LAT0) * math.pi / 180 * R
        i = ((py - Y0) / CELL).astype(int); j = ((px - X0) / CELL).astype(int)
        ok = (i >= 0) & (i < ny) & (j >= 0) & (j < nx)
        cls = np.asarray(L.classification)
        g = ok & (cls == 2); ng = ok & (cls != 2) & (cls != 7) & (cls != 18)
        np.minimum.at(gmin, (i[g], j[g]), z[g]); np.maximum.at(top, (i[ng], j[ng]), z[ng])
        # the USGS classifier files the roofs of some tall towers (One SeaGate, Government Center) as class 18 "high
        # noise"; keep those points too, but only where they are dense (a roof), not lone birds or cloud returns
        hn = ok & (cls == 18)
        np.add.at(hn_cnt, (i[hn], j[hn]), 1); np.maximum.at(hn_top, (i[hn], j[hn]), z[hn])
    from scipy import ndimage as _nd
    dense = _nd.uniform_filter((hn_cnt > 0).astype(np.float32), 5) > 0.6        # >60 % of a 2.5 m window has returns
    top = np.where(dense, np.maximum(top, hn_top), top)
    # fill ground holes (under buildings) from the nearest ground cells, row then column means
    gr = gmin.copy(); bad = gr > 1e8
    if bad.any():
        from scipy import ndimage
        idx = ndimage.distance_transform_edt(bad, return_distances=False, return_indices=True)
        gr = gr[tuple(idx)]
    hag = np.where(top > -1e8, np.maximum(top - gr, 0), 0).astype(np.float32)
    np.savez_compressed(os.path.join(OUT, "hag.npz"), hag=hag, ground=gr, x0=X0, y0=Y0, cell=CELL)
    print("hag", hag.shape, "max", float(hag.max()))


def measure(OUT, x0, y0, x1, y1):
    d = np.load(os.path.join(OUT, "hag.npz")); h = d["hag"]; X0, Y0, c = float(d["x0"]), float(d["y0"]), float(d["cell"])
    sub = h[int((y0 - Y0) / c):int((y1 - Y0) / c), int((x0 - X0) / c):int((x1 - X0) / c)]
    v = sub[sub > 1.0]
    if not len(v): print("no structure"); return
    print("cover %.0f%%  p25 %.1f  p50 %.1f  p75 %.1f  p95 %.1f  max %.1f" % (100 * len(v) / sub.size, *np.percentile(v, [25, 50, 75, 95]), v.max()))


if __name__ == "__main__":
    if sys.argv[1] == "measure": measure(sys.argv[2], *map(float, sys.argv[3:7]))
    else: build(*map(float, sys.argv[1:5]), sys.argv[5])

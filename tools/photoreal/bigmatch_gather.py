"""Big-building photo-match, step 1 (see bigspec.py): gather references for one building of the work list (outside the repo): full-density LiDAR grid, 0.12 m aerial, campus_trace.py level draft. County photos come from tools/pipeline/parcel_photos.py. usage: bigmatch_gather.py N"""
import sys, os, json, subprocess, math, time, re, base64, urllib.parse
from shapely.geometry import Polygon
PR = "/home/claude/Glass-city/tools/photoreal/"; G = "/home/claude/gcwork/"
L = json.load(open(G + "big/list.json")); b = L[int(sys.argv[1])]
D = G + "big/%04d" % b["n"]; os.makedirs(D, exist_ok=True)
p = Polygon(b["ring"]); x0, y0, x1, y1 = p.buffer(15).bounds
t = time.time()
if not os.path.exists(D + "/hag.npz"):
    subprocess.run(["python3", PR + "lidar_hag.py", "%.1f" % x0, "%.1f" % y0, "%.1f" % x1, "%.1f" % y1, D], capture_output=True)
    subprocess.run("rm -rf %s/laz" % D, shell=True)
t1 = time.time()
mpp = max(0.12, max(x1 - x0, y1 - y0) / 2400)
if not os.path.exists(D + "/aerial.jpg"):
    subprocess.run(["python3", PR + "aerial_ref.py", "%.1f" % x0, "%.1f" % y0, "%.1f" % x1, "%.1f" % y1, D + "/aerial.jpg", "%.3f" % mpp, "20"], capture_output=True)
t2 = time.time()
if os.path.exists(D + "/hag.npz") and not os.path.exists(D + "/draft.json"):
    subprocess.run(["python3", PR + "campus_trace.py", D, G + "rows/%s/area.json" % b["cell"], b["id"], D + "/draft.json", D + "/draft.png"], capture_output=True)
print(b["n"], b["name"], "lidar %.0fs aerial %.0fs" % (t1 - t, t2 - t1), os.listdir(D), flush=True)

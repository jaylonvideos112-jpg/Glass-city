"""Reference aerial for hand builds: Ohio OSIP imagery for a plan-metre box at up to 0.12 m/px, stitched from
<=2000 px requests, plus a copy with a labelled metre grid for measuring. Reference only: the pictures stay outside
the repo (never shipped). Rate-limited (one request at a time, 1 s apart).
usage: python3 tools/photoreal/aerial_ref.py X0 Y0 X1 Y1 OUT.jpg [m_per_px=0.12] [grid_step=10]
   -> OUT.jpg and OUT_grid.jpg (pixel (0,0) = plan (X0, Y1))"""
import sys, math, io, time, subprocess
from PIL import Image, ImageDraw

LAT0, LON0, R = 41.6528, -83.5379, 6378137.0
COSLAT = math.cos(math.radians(LAT0))
URL = "https://maps.ohio.gov/image/rest/services/osip_most_current/ImageServer/exportImage"
UA = "GlassCityBuilder/0.3 (game reference research)"


def plan_to_ll(x, y): return LON0 + x / (R * COSLAT) * 180 / math.pi, LAT0 + y / R * 180 / math.pi
def merc(lon, lat): return lon * 20037508.34 / 180, math.log(math.tan((90 + lat) * math.pi / 360)) * 20037508.34 / math.pi


def fetch(x0, y0, x1, y1, w, h):
    a = merc(*plan_to_ll(x0, y0)); b = merc(*plan_to_ll(x1, y1))
    q = f"bbox={a[0]},{a[1]},{b[0]},{b[1]}&bboxSR=3857&imageSR=3857&size={w},{h}&format=jpg&f=image"
    for k in range(4):
        r = subprocess.run(["curl", "-s", "-m", "120", "-A", UA, f"{URL}?{q}"], capture_output=True)
        try: return Image.open(io.BytesIO(r.stdout)).convert("RGB")
        except Exception: time.sleep(3 + 3 * k)
    raise RuntimeError("aerial fetch failed")


def main():
    X0, Y0, X1, Y1 = map(float, sys.argv[1:5]); OUT = sys.argv[5]
    mpp = float(sys.argv[6]) if len(sys.argv) > 6 else 0.12; step = float(sys.argv[7]) if len(sys.argv) > 7 else 10.0
    W, H = int(round((X1 - X0) / mpp)), int(round((Y1 - Y0) / mpp)); T = 2000
    im = Image.new("RGB", (W, H))
    for py in range(0, H, T):
        for px in range(0, W, T):
            w, h = min(T, W - px), min(T, H - py)
            xa, xb = X0 + px * mpp, X0 + (px + w) * mpp; yb, ya = Y1 - py * mpp, Y1 - (py + h) * mpp
            im.paste(fetch(xa, ya, xb, yb, w, h), (px, py)); time.sleep(1.0)
    im.save(OUT, quality=90)
    g = im.copy(); d = ImageDraw.Draw(g)
    k0 = math.ceil(X0 / step)
    for k in range(k0, int(X1 // step) + 1):
        x = (k * step - X0) / mpp; d.line([(x, 0), (x, H)], fill=(0, 220, 255), width=1)
        if k % 5 == 0: d.text((x + 2, 2), str(int(k * step)), fill=(0, 255, 255))
    for k in range(math.ceil(Y0 / step), int(Y1 // step) + 1):
        y = (Y1 - k * step) / mpp; d.line([(0, y), (W, y)], fill=(255, 60, 60), width=1)
        if k % 5 == 0: d.text((2, y + 1), str(int(k * step)), fill=(255, 255, 0))
    g.save(OUT.replace(".jpg", "_grid.jpg"), quality=88)
    print(OUT, W, H)


if __name__ == "__main__":
    main()

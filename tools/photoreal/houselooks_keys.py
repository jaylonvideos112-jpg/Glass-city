"""Measured house looks -> per-building paint for add_houselooks.py.
usage: houselooks_keys.py LINK.json LOOKS.json OUT_KEYS.json
  LINK: {building_id: [assr, x, y, cell]} (houses -> county parcel); LOOKS: house_looks.py output {assr: {wall, trim, q}}
Photo colour -> paint the same way tools/pipeline/house_looks_apply.py does (lift shade exposure and haze
desaturation); low-confidence reads (q < 0.45) are left to the era paint."""
import sys, json
import numpy as np, cv2
LINK, LOOKS, OUT = sys.argv[1:4]
link = json.load(open(LINK)); looks = json.load(open(LOOKS))


def paint(rgb):
    hsv = cv2.cvtColor(np.uint8([[rgb]]), cv2.COLOR_RGB2HSV).astype(np.float32)[0, 0]
    hsv[1] = min(255, hsv[1] * 1.3); hsv[2] = min(240, hsv[2] * 1.05 + 6)
    return "#%02x%02x%02x" % tuple(int(v) for v in cv2.cvtColor(np.uint8([[hsv]]), cv2.COLOR_HSV2RGB)[0, 0])


out = {}
for k, v in link.items():
    lk = looks.get(v[0])
    if not lk or lk.get("q", 0) < 0.45 or not lk.get("wall"): continue
    out[k] = {"wall": paint(lk["wall"]), "trim": paint(lk["trim"]) if lk.get("trim") else None}
json.dump(out, open(OUT, "w"))
print(len(out), "buildings painted from", len(looks), "photos")

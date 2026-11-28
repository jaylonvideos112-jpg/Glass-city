"""Real bus stop positions for the photoreal map, from TARTA's public GTFS feed (in game: FARTA, owner 2026-11-28).

usage: python3 tools/photoreal/fetch_transit.py WORK
  writes WORK/photoreal/transit_stops.json: [{"id", "name", "p": [x, y]}] in plan metres (same origin as the game).
  Feed URL from Transitland Atlas (feeds/etaspot.net.dmfr.json). Only stop positions are kept; nothing is shipped."""
import sys, os, io, csv, json, math, zipfile, urllib.request

WORK = sys.argv[1]
URL = "https://s3.amazonaws.com/etatransit.gtfs/tarta.etaspot.net/gtfs.zip"
LAT0, LON0, R = 41.6528, -83.5379, 6378137.0
C = math.cos(math.radians(LAT0))
req = urllib.request.Request(URL, headers={"User-Agent": "GlassCityBuilder/0.3 (game reference research)"})
z = zipfile.ZipFile(io.BytesIO(urllib.request.urlopen(req, timeout=120).read()))
out = []
for r in csv.DictReader(io.TextIOWrapper(z.open("stops.txt"), "utf-8-sig")):
    if r.get("location_type", "0") not in ("", "0"): continue
    x = (float(r["stop_lon"]) - LON0) * math.pi / 180 * R * C
    y = (float(r["stop_lat"]) - LAT0) * math.pi / 180 * R
    out.append({"id": r["stop_id"], "name": r["stop_name"], "p": [round(x, 2), round(y, 2)]})
os.makedirs(os.path.join(WORK, "photoreal"), exist_ok=True)
json.dump(out, open(os.path.join(WORK, "photoreal", "transit_stops.json"), "w"))
print(len(out), "stops")

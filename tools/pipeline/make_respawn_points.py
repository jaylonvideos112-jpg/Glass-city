#!/usr/bin/env python3
"""Respawn points after death (owner 2026-12-12: "Whatever real life urgent care or health center you are closest to
is where you spawn after death"). Takes the real hospitals, urgent cares and health centres from
source_data/business_survey.json that sit inside the condensed map's main box (1:1 real area), converts plan
(x east, y north) to game (x east, z south) and writes them to source_data/stations.json "respawn" with a generic
kind (no real names shown in game). main.gd _wake_in_hospital picks the nearest one.
usage: python3 tools/pipeline/make_respawn_points.py"""
import json, re, os
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
S = json.load(open(os.path.join(ROOT, "source_data/business_survey.json")))
L = json.load(open(os.path.join(ROOT, "source_data/map_layout.json")))
x0, y0, x1, y1 = L["main"]
SKIP = re.compile(r"dialysis|behavio|autism|travel|ronald|cardiolog|wound|vascular|animal|veterin|^profile$|hyperbaric|health science", re.I)
out = []
for b in S:
    cat = b.get("cat", ""); name = b.get("name", "")
    if cat not in ("amenity:hospital", "amenity:clinic", "amenity:doctors"): continue
    if SKIP.search(name): continue
    if cat == "amenity:doctors": continue
    if cat == "amenity:clinic" and not re.search(r"urgent|health cent|medical cent|health care|medical$|medical arts", name, re.I): continue
    x, y = float(b["x"]), float(b["y"])
    if not (x0 <= x <= x1 and y0 <= y <= y1): continue
    kind = "hospital" if cat == "amenity:hospital" else ("urgent care" if re.search("urgent", name, re.I) else "health center")
    out.append({"x": round(x, 1), "z": round(-y, 1), "kind": kind, "real": name})
p = os.path.join(ROOT, "source_data/stations.json")
st = json.load(open(p))
st["stations"]["respawn"] = out
st["_doc_respawn"] = "stations.respawn: made by tools/pipeline/make_respawn_points.py; the real hospital / urgent care / health centre nearest where you died is where you wake (main.gd). 'real' is only for reference, never shown."
json.dump(st, open(p, "w"), indent=1)
for o in out: print(o)

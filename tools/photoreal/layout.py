"""The condensed GLASS CITY map (source_data/map_layout.json; owner's choices 2026-12-04): which real land is kept, where
the moved town cores go, and where the shore is. Plain Python + shapely, used by build_downtown.py (exec'd), sea.py and
the build loop (build_cells.py).

  main          the 1:1 city box: downtown, the whole East Side (fully accurate, the Toledo Refining refinery included),
                Oregon's town, Northwood, Rossford, Ottawa Hills, the Jeep plant, Point Place
  satellites    town cores cut from their real place ("source", real plan coords) and moved by "offset" to sit against
                the main map: Sylvania (with Northview and Southview), Stonebridge and Kingsferry (Maumee and Perrysburg
                downtowns facing each other across the Maumee), Kingsferry High's campus and Clay High's campus
  empty_ring    width of the band of mostly empty countryside round all of it before the shore (GTA V style)

All coordinates are plan metres from downtown (41.6528, -83.5379), x east, y north. A cell is built in its REAL
coordinates; a satellite's offset is stored with the built file and applied when the map is assembled."""
import json, os
from shapely.geometry import box as _lbox
from shapely.ops import unary_union as _luu
from shapely.affinity import translate as _ltr

_LP = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "source_data", "map_layout.json")
LAYOUT = json.load(open(_LP))
MAIN = _lbox(*LAYOUT["main"])
SATS = [dict(s, src=_lbox(*s["source"]), dst=_ltr(_lbox(*s["source"]), *s["offset"])) for s in LAYOUT["satellites"]]
CORE = _luu([MAIN] + [s["dst"] for s in SATS])                     # kept land, final positions
LAND = CORE.buffer(LAYOUT.get("empty_ring", 1500), join_style=1)    # + empty countryside ring; outside is lake
RING = LAND.difference(CORE)


def piece_for(bbox):
    """the kept pieces a real-coordinate cell box touches: [(name, clip polygon in real coords, (dx, dy))]"""
    b = _lbox(*bbox); out = []
    if b.intersection(MAIN).area > 1: out.append(("main", b.intersection(MAIN), (0.0, 0.0)))
    for s in SATS:
        if b.intersection(s["src"]).area > 1: out.append((s["name"], b.intersection(s["src"]), tuple(s["offset"])))
    return out


def land_in_frame(offset):
    """the final land outline seen from a piece built in real coords with this offset (shift back by -offset)"""
    return _ltr(LAND, -offset[0], -offset[1])

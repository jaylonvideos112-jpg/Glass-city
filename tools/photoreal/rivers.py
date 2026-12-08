"""Rivers, creeks and canals at their own water level (owner, 2026-12-08: map leftovers, "the smaller river crossings").
Exec'd by build_downtown.py right after the cell's water polygons are made.

Every water body used to be drawn flat at the lake's level (WATER_Z, 174.4 m). That is right for Lake Erie and the
Maumee, but the Ottawa River sits at ~174.8-175 m even at its mouth and the creeks higher still, so their water lay under
the grass; and OSM has only a centreline for most of the Ottawa River, so there was no water polygon at all. Bridges
crossed dry grass.

The LiDAR ground is hydro-flattened: a river's water surface is a flat strip at its true level in the DEM. So for every
OSM waterway=river / canal / stream line (not culverts or tunnels):
  * a station every 4 m; its level is a low percentile of the DEM across the channel, smoothed (running median) and
    never rising downstream (OSM waterways point downstream);
  * the water reaches out from the centreline, both ways, while the ground stays within 0.10 m of that level (up to
    RIVER_KIND reach), and always at least the minimum half-width: under bridges the DEM holds the deck, so the
    stretch carries on from the station before;
  * the ribbon is added to `water`. Water polygons of under 20 ha (creek and river reaches, ponds by them) are then
    drawn at the level of their nearest station (RIVER_Z; within 0.8 m of the lake it is the lake's level, river_level()); bigger water (the Maumee, the lake) stays flat at WATER_Z.
Needs from build_downtown: D, area, water, TZ, WATER_Z. Gives: water (updated), RIVER_Z(x, y), RIVER_RIBBONS.
"""
import numpy as _np
from shapely.geometry import LineString as _LS, Polygon as _PG
from shapely.ops import unary_union as _uu
try:
    from scipy.spatial import cKDTree as _KD
except Exception:
    _KD = None

RIVER_KIND = {"river": (6.0, 22.0), "canal": (4.0, 14.0), "stream": (1.5, 8.0)}   # (half-width always water, reach)
_RST, _RLV, RIVER_RIBBONS = [], [], []
for _l in D.get("lines", []):
    _t = _l.get("tags", {}); _k = _t.get("waterway")
    if _k not in RIVER_KIND or _t.get("tunnel") or _t.get("culvert") or _t.get("layer", "0").startswith("-"): continue
    _ls = _LS(_l["pts"])
    if _ls.length < 12 or not _ls.intersects(area.buffer(60)): continue
    _hw, _R = RIVER_KIND[_k]
    try:
        _w = float(str(_t.get("width", "0")).split()[0]); _hw = max(_hw, 0.4 * _w); _R = max(_R, 0.5 * _w + 8.0)
    except ValueError:
        pass
    _ss = _np.linspace(0.0, _ls.length, max(2, int(_ls.length // 4.0) + 1))
    _P, _N, _lv = [], [], []
    for _s in _ss:
        _p = _ls.interpolate(_s); _a = _ls.interpolate(max(0.0, _s - 2.0)); _b = _ls.interpolate(min(_ls.length, _s + 2.0))
        _dx, _dy = _b.x - _a.x, _b.y - _a.y; _L = math.hypot(_dx, _dy) or 1.0; _nx, _ny = -_dy / _L, _dx / _L
        _zs = [TZ(_p.x + _nx * o, _p.y + _ny * o) for o in _np.linspace(-_R, _R, 17)]
        _P.append((_p.x, _p.y)); _N.append((_nx, _ny)); _lv.append(float(_np.percentile(_zs, 10)))
    _lv = _np.array(_lv)
    _lv = _np.array([_np.median(_lv[max(0, i - 4):i + 5]) for i in range(len(_lv))])
    _lv = _np.minimum.accumulate(_lv) + 0.04                    # water just over the flattened surface, never uphill
    _left, _right, _prev = [], [], (_hw, _hw)
    for (_x, _y), (_nx, _ny), _z in zip(_P, _N, _lv):
        if TZ(_x, _y) > _z + 0.6:                                 # a bridge deck / culvert fill in the DEM: carry on
            _ext = _prev
        else:
            _ext = []
            for _sg in (1, -1):
                _o = 0.0
                while _o < _R and TZ(_x + _sg * _nx * (_o + 1.0), _y + _sg * _ny * (_o + 1.0)) <= _z + 0.10: _o += 1.0
                _ext.append(max(_hw, _o))
            _ext = tuple(_ext)
        _prev = _ext
        _left.append((_x + _nx * _ext[0], _y + _ny * _ext[0])); _right.append((_x - _nx * _ext[1], _y - _ny * _ext[1]))
    _rib = _PG(_left + _right[::-1]).buffer(0).buffer(1.0).buffer(-1.0)
    if not _rib.is_empty:
        RIVER_RIBBONS.append(_rib); _RST += _P; _RLV += list(_lv)
if RIVER_RIBBONS:
    water = _uu([water] + RIVER_RIBBONS).intersection(area)
_RKD = _KD(_np.array(_RST)) if (_RST and _KD is not None) else None
_RLV = _np.array(_RLV)


def RIVER_Z(x, y):
    """the water level at (x, y): its nearest river station's level (never below the lake's)"""
    if _RKD is None: return WATER_Z
    d, i = _RKD.query((x, y))
    if d >= 60.0: return WATER_Z
    return river_level(float(_RLV[i]))         # TZ heights are already relative to DATUM


def river_level(lv):
    """the lower reaches are drowned river mouths at Lake Erie's level: a DEM level within 0.8 m of the lake is the lake,
    blending into the measured level over the next metre (no step where a creek meets the Maumee, none further up)"""
    e = lv - WATER_Z
    if e <= 0.8: return WATER_Z
    if e >= 1.8: return lv
    return WATER_Z + (e - 0.8) * 1.8


print("rivers: %d reaches, %d stations" % (len(RIVER_RIBBONS), len(_RST)))

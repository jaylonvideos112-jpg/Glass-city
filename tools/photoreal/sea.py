"""Lake Erie to the horizon round the island, like GTA (owner, 2026-12-02: "I want like gta, the water is infinite around
the island"). Exec'd by build_downtown.py right after the cell's own water drape.

GLASS CITY is an island. Since 2026-12-04 the island is the condensed map (layout.py, source_data/map_layout.json): the
1:1 city, the moved town cores and a 1.5 km empty countryside ring; everything outside is Lake Erie. With layout=off the
old full island (source_data/island.json) is used. A cell build used to stop at the cell box, so a preview showed
the lake ending in a hard edge with sky beyond. Now, around the cell:
  * the open lake: a flat water sheet at the game's water level from the cell out to 60 km (past the horizon from any
    preview camera), everywhere outside the island coastline and the islets;
  * inland water (Maumee, ponds, the lake inside the coastline: lidar/water.pkl) out to 25 km, so the river carries on;
  * far land: the island's ground out to 35 km as a coarse terrain sheet (the 4 m DEM where it is studied, the datum
    elsewhere) painted with the island's own 20 m aerial (far_aerial.py, fetched once into the work folder), so towns,
    fields and woods carry on to the horizon instead of a void.
The camera far clip is raised to 80 km in build_downtown.py. Needs: area, water, drape, plain_mat, MAT_WATER, WATER_Z,
polys, X0..Y1, Polygon, unary_union, sbox, pickle, json, os, REPO, WORK."""
import math
from shapely.geometry import Polygon as _SPoly
from shapely.ops import unary_union as _suu

_LAT0, _LON0, _R = 41.6528, -83.5379, 6378137.0
_CL = math.cos(math.radians(_LAT0))


def _ll(lat, lon): return ((lon - _LON0) * math.pi / 180 * _R * _CL, (lat - _LAT0) * math.pi / 180 * _R)


def _far_mat():
    """barren land (owner, 2026-12-02: "Make barren land all around map so it doesn't look weird"): dormant grass and
    bare soil in big uneven patches, matte (no grazing-angle sheen, which made it read as pale sand)"""
    m = bpy.data.materials.new("far_land"); m.use_nodes = True; N, L = m.node_tree.nodes, m.node_tree.links
    b = N["Principled BSDF"]; b.inputs["Roughness"].default_value = 1.0
    if "Specular IOR Level" in b.inputs: b.inputs["Specular IOR Level"].default_value = 0.08
    tc = N.new("ShaderNodeTexCoord")
    files = tex_files("grass_ground")
    mp = N.new("ShaderNodeMapping"); mp.inputs["Scale"].default_value = (1 / 6.0,) * 3; L.new(tc.outputs["Object"], mp.inputs["Vector"])
    grass = N.new("ShaderNodeRGB"); grass.outputs[0].default_value = (0.2, 0.2, 0.11, 1)
    gcol = grass.outputs[0]
    if files.get("diff"):
        tx = N.new("ShaderNodeTexImage"); tx.image = img(files["diff"]); L.new(mp.outputs["Vector"], tx.inputs["Vector"])
        mx = N.new("ShaderNodeMix"); mx.data_type = "RGBA"; mx.blend_type = "MULTIPLY"; mx.inputs["Factor"].default_value = 1.0
        L.new(tx.outputs["Color"], mx.inputs["A"]); mx.inputs["B"].default_value = (0.36, 0.37, 0.27, 1); gcol = mx.outputs["Result"]
    nz = N.new("ShaderNodeTexNoise"); nz.inputs["Scale"].default_value = 0.004; nz.inputs["Detail"].default_value = 6
    L.new(tc.outputs["Object"], nz.inputs["Vector"])
    rp = N.new("ShaderNodeMapRange"); rp.inputs["From Min"].default_value = 0.45; rp.inputs["From Max"].default_value = 0.62
    L.new(nz.outputs["Fac"], rp.inputs["Value"])
    soil = N.new("ShaderNodeRGB"); soil.outputs[0].default_value = (0.075, 0.062, 0.045, 1)
    mix = N.new("ShaderNodeMix"); mix.data_type = "RGBA"; L.new(rp.outputs["Result"], mix.inputs["Factor"])
    L.new(gcol, mix.inputs["A"]); L.new(soil.outputs[0], mix.inputs["B"]); L.new(mix.outputs["Result"], b.inputs["Base Color"])
    return m


def build_sea():
    if PIECE != "full":     # condensed map: the kept land plus its empty ring, seen from this piece's real coordinates
        land = land_in_frame(PIECE_OFF)
    else:
        isl = json.load(open(os.path.join(REPO, "source_data", "island.json")))
        land = _SPoly([_ll(a, b) for a, b in isl["ring"]]).buffer(0)
        land = _suu([land] + [_SPoly([_ll(a, b) for a, b in g]).buffer(0) for g in isl.get("islets", []) if len(g) > 2])
    cx, cy = (X0 + X1) / 2, (Y0 + Y1) / 2
    near = sbox(cx - 35000, cy - 35000, cx + 35000, cy + 35000)
    sea = sbox(cx - 60000, cy - 60000, cx + 60000, cy + 60000).difference(land).difference(area)
    inland = _SPoly() if PIECE_OFF != (0.0, 0.0) else _suu([g.buffer(0) for g in pickle.load(open(os.path.join(WORK, "lidar", "water.pkl"), "rb")) if g.intersects(near)]
                  or [_SPoly()]).intersection(near).intersection(land).difference(area)
    far_land = land.intersection(near).difference(area.buffer(-0.5)).difference(inland).difference(area)
    drape("sea", sea.union(inland), MAT_WATER, "ground", flat=WATER_Z, cell=2000.0)
    m_far = _far_mat()
    drape("far_land", far_land, m_far, "ground", dz=0.0, cell=400.0)
    # the shore of the condensed island: a pale sand-and-stone beach band so land and the silty lake read apart
    beach = land.boundary.buffer(28).intersection(land).intersection(near).difference(area)
    if not beach.is_empty:
        m_b = plain_mat("beach", "", (0.5, 0.46, 0.37), 0.95, 0.0, 1.0)
        drape("beach", beach, m_b, "ground", dz=0.12, cell=400.0)
    return round(sea.area / 1e6), round(far_land.area / 1e6)


print("sea km2 / far land km2", build_sea())

extends SceneTree
## Dev tool (2026-12-12, owner: "keep working on environment"): the far view of the photoreal map. For each converted cell
## (data/photoreal/cells/<cell>.glbz + .json) it makes data/photoreal/lod/<cell>.res, a light block model of the cell on a
## 12.5 m grid: every grid square gets the height and colour of the highest surface over it (roofs, ground, bridges),
## the cell's trees become green crowns, and neighbouring squares are joined by walls, so from far away you see the
## real skyline, the river and the tree cover in one small vertex-coloured mesh.
## (meshoptimizer can't thin the cells: thousands of separate open pieces whose borders it has to keep.)
## scripts/photoreal_map.gd shows these between the full-detail radius and the horizon, so the city doesn't end at 900 m.
## usage: godot --headless --path . -s tools/photoreal_lod.gd [-- --only=cell,cell] [--force]
const DIR := "res://data/photoreal/"
const G := 12.5
var NO := RegEx.create_from_string("(?i)(leaf|leaves|shrub|hedge|paint|wire|cable|sign|glass|lamp|led|decal|stripe|crosswalk)")
var WATER := RegEx.create_from_string("(?i)^(water|river|lake|maumee|ottawa|swan|creek|pond|bay|channel|harbor|canal|reservoir|pool_water|cs_pond|cs_pitwater|golf_water|join_water)")   # start of the name only: "cp_cap_riverfront_*" are buildings

func _init() -> void:
	var only := []; var force := false
	for a in OS.get_cmdline_user_args():
		if a.begins_with("--only="): only = a.substr(7).split(",")
		if a == "--force": force = true
	DirAccess.make_dir_recursive_absolute(ProjectSettings.globalize_path(DIR + "lod"))
	var idx = JSON.parse_string(FileAccess.get_file_as_string(DIR + "index.json"))
	var t0 := Time.get_ticks_msec(); var n := 0; var tris := 0
	for c in idx["cells"]:
		var nm: String = c["cell"]
		if not c.get("glb", true) or (not only.is_empty() and not nm in only): continue
		var outp := DIR + "lod/" + nm + ".res"
		if FileAccess.file_exists(outp) and not force: continue
		var m := _lod_cell(c)
		if m == null: continue
		ResourceSaver.save(m, outp, ResourceSaver.FLAG_COMPRESS)
		tris += int(m.get_meta("tris", 0)); n += 1
		if n % 25 == 0: print("  %d cells, %.0f s" % [n, (Time.get_ticks_msec() - t0) / 1000.0])
	print("lod: %d cells, %d triangles, %.0f s" % [n, tris, (Time.get_ticks_msec() - t0) / 1000.0])
	quit()

func _lod_cell(c: Dictionary) -> ArrayMesh:
	var nm: String = c["cell"]
	var f := FileAccess.open_compressed(DIR + "cells/" + nm + ".glbz", FileAccess.READ, FileAccess.COMPRESSION_ZSTD)
	if f == null: return null
	var b := f.get_buffer(f.get_32())
	var doc := GLTFDocument.new(); var st := GLTFState.new()
	if doc.append_from_buffer(b, "", st) != OK: return null
	var bb: Array = c["bounds_game"]
	var x0: float = floorf(bb[0] / G) * G; var z0: float = floorf(bb[1] / G) * G
	var w := int(ceilf((bb[2] - x0) / G)) + 1; var h := int(ceilf((bb[3] - z0) / G)) + 1
	var top := PackedFloat32Array(); top.resize(w * h); top.fill(-1e9)
	var low := PackedFloat32Array(); low.resize(w * h); low.fill(1e9)
	var col := PackedColorArray(); col.resize(w * h)
	var wtop := PackedFloat32Array(); wtop.resize(w * h); wtop.fill(-1e9)     # river surface over the square, if any
	var nodes := st.get_nodes(); var meshes := st.get_meshes()
	var mat_col := {}
	for ni in nodes.size():
		var gn: GLTFNode = nodes[ni]
		if gn.mesh < 0: continue
		var xf := Transform3D.IDENTITY
		var k := ni
		while k >= 0:
			xf = (nodes[k] as GLTFNode).xform * xf
			k = (nodes[k] as GLTFNode).parent
		var im: ImporterMesh = (meshes[gn.mesh] as GLTFMesh).mesh
		if im == null: continue
		for s in im.get_surface_count():
			var mat: Material = im.get_surface_material(s)
			var mname: String = mat.resource_name if mat else ""
			if NO.search(mname): continue
			if not mat_col.has(mname): mat_col[mname] = _flat_colour(mat, mname)
			var mc: Color = mat_col[mname]
			var is_water := WATER.search(mname) != null
			var a := im.get_surface_arrays(s)
			var v: PackedVector3Array = a[Mesh.ARRAY_VERTEX]
			var cs = a[Mesh.ARRAY_COLOR]
			var vc: bool = mname.ends_with("__vc") and cs != null and (cs as PackedColorArray).size() == v.size()
			var ix: PackedInt32Array = a[Mesh.ARRAY_INDEX]
			for j in range(0, ix.size(), 3):
				var p0: Vector3 = xf * v[ix[j]]; var p1: Vector3 = xf * v[ix[j + 1]]; var p2: Vector3 = xf * v[ix[j + 2]]
				var cc: Color = mc * (cs[ix[j]] as Color) if vc else mc
				# the triangle's corners and centre mark the squares they fall in (cells are made of small pieces)
				for p in [p0, p1, p2, (p0 + p1 + p2) / 3.0]:
					var gi := int((p.x - x0) / G); var gj := int((p.z - z0) / G)
					if gi < 0 or gj < 0 or gi >= w or gj >= h: continue
					var q := gj * w + gi
					if is_water:
						wtop[q] = maxf(wtop[q], p.y); continue
					if p.y > top[q]: top[q] = p.y; col[q] = cc
					if p.y < low[q]: low[q] = p.y
	# river: where there is water and nothing stands well above it (bridges, piers do), leave the square open so the
	# game's water (the lake plane) shows; the riverbed and low banks under the surface don't poke through
	for q in w * h:
		if (wtop[q] > -1e8 and top[q] < wtop[q] + 2.5) or (top[q] > -1e8 and top[q] < -1.3): top[q] = -1e9; low[q] = 1e9; wtop[q] = 1.0     # 1.0 = keep open
	# squares no vertex fell in (big ground triangles): the photoreal ground height map (ground.bin), lawn colour;
	# squares with no ground there either are water, and the lake plane shows through as the river
	var off: Array = c.get("offset", [0, 0])
	var dz: float = float(off[2]) if off.size() > 2 else 0.0
	for gj in h:
		for gi in w:
			var q := gj * w + gi
			if top[q] > -1e8 or wtop[q] == 1.0: continue
			var gx := x0 + (gi + 0.5) * G + float(off[0]); var gz := z0 + (gj + 0.5) * G - float(off[1])
			var gh := Terrain.photoreal_height(gx, gz)
			if is_nan(gh) or gh < -1.3: continue      # (riverbed / shore at water level: the lake plane shows)
			top[q] = gh - dz; low[q] = gh - dz; col[q] = Color(0.31, 0.37, 0.21)
	# trees: green crowns where nothing taller stands
	var J = JSON.parse_string(FileAccess.get_file_as_string(DIR + "cells/" + nm + ".json"))
	if J is Dictionary:
		for model: String in J.get("instances", {}):
			if not (model.begins_with("src_bl_") or model.begins_with("src_cf_") or model.begins_with("src_tree")): continue
			var green := Color(0.33, 0.42, 0.20) if model.begins_with("src_bl_") else Color(0.22, 0.32, 0.18)
			for t in J["instances"][model]:
				var gi := int((float(t[9]) - x0) / G); var gj := int((float(t[11]) - z0) / G)
				if gi < 0 or gj < 0 or gi >= w or gj >= h: continue
				var q := gj * w + gi
				var crown: float = float(t[10]) + 8.0
				if crown > top[q] and low[q] < 1e8 and crown - low[q] < 25.0: top[q] = crown; col[q] = green
	# blocks: a top per square, walls down to each lower neighbour
	var stl := SurfaceTool.new(); stl.begin(Mesh.PRIMITIVE_TRIANGLES)
	var tri := 0
	for gj in h:
		for gi in w:
			var q := gj * w + gi
			if top[q] < -1e8: continue
			var y := top[q]; var c3: Color = col[q]
			var ax := x0 + gi * G; var az := z0 + gj * G
			tri += _quad(stl, Vector3(ax, y, az), Vector3(ax + G, y, az), Vector3(ax + G, y, az + G), Vector3(ax, y, az + G), c3)
			var wallc := c3.darkened(0.12)
			for d in [[1, 0], [-1, 0], [0, 1], [0, -1]]:
				var ni2 := gi + int(d[0]); var nj2 := gj + int(d[1])
				var ny: float = low[q]
				if ni2 >= 0 and nj2 >= 0 and ni2 < w and nj2 < h and top[nj2 * w + ni2] > -1e8: ny = top[nj2 * w + ni2]
				if ny >= y - 0.3: continue
				var e0: Vector3; var e1: Vector3
				if d[0] == 1: e0 = Vector3(ax + G, 0, az + G); e1 = Vector3(ax + G, 0, az)
				elif d[0] == -1: e0 = Vector3(ax, 0, az); e1 = Vector3(ax, 0, az + G)
				elif d[1] == 1: e0 = Vector3(ax, 0, az + G); e1 = Vector3(ax + G, 0, az + G)
				else: e0 = Vector3(ax + G, 0, az); e1 = Vector3(ax, 0, az)
				tri += _quad(stl, Vector3(e0.x, y, e0.z), Vector3(e1.x, y, e1.z), Vector3(e1.x, ny, e1.z), Vector3(e0.x, ny, e0.z), wallc)
	if tri == 0: return null
	var m := StandardMaterial3D.new(); m.vertex_color_use_as_albedo = true; m.roughness = 0.95
	stl.set_material(m); stl.generate_normals()
	var mesh := stl.commit()
	mesh.set_meta("tris", tri)
	return mesh

func _quad(stl: SurfaceTool, a: Vector3, b: Vector3, c: Vector3, d: Vector3, col: Color) -> int:
	for p in [a, c, b, a, d, c]:
		stl.set_color(col); stl.add_vertex(p)
	return 2

## The mean colour of a material's albedo texture, or the game's own set colour for known names (the game re-textures
## asphalt, grass, brick, roofs ... with its Poly Haven sets, so far blocks should match those, not the baked tiles).
const KNOWN := {"asphalt": Color(0.20, 0.20, 0.21), "underlay": Color(0.30, 0.36, 0.22), "grass": Color(0.30, 0.38, 0.20),
	"lawn": Color(0.30, 0.38, 0.20), "yard": Color(0.30, 0.38, 0.20), "sidewalk": Color(0.55, 0.54, 0.52), "lot": Color(0.42, 0.42, 0.41),
	"curb": Color(0.55, 0.54, 0.52), "house_roof": Color(0.26, 0.25, 0.25), "shingles": Color(0.26, 0.25, 0.25),
	"fac_brick_red": Color(0.45, 0.22, 0.17), "brick": Color(0.42, 0.25, 0.19)}
func _flat_colour(mat: Material, mname: String) -> Color:
	if WATER.search(mname): return Color(0.16, 0.24, 0.27)
	var base := mname.get_slice(".", 0).trim_suffix("__vc")
	for k in KNOWN:
		if base.begins_with(k): return KNOWN[k]
	var c := Color(0.55, 0.55, 0.55)
	if mat is BaseMaterial3D:
		var bm := mat as BaseMaterial3D
		c = bm.albedo_color
		if bm.albedo_texture:
			var img := bm.albedo_texture.get_image()
			if img:
				if img.is_compressed(): img.decompress()
				img.resize(1, 1, Image.INTERPOLATE_BILINEAR)
				c = c * img.get_pixel(0, 0)
	return c

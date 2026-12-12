extends SceneTree
## Dev tool (2026-12-11): the ground height map of the photoreal map, data/photoreal/ground.bin, read by Terrain.height()
## before the old 16 m terrain.bin. It is taken from the converted cells themselves (so it matches what you see, and the
## moved town cores and the countryside ring are where the game puts them): every ground surface (roads, walks, curbs,
## lots, lawns, the underlay) of every cell in data/photoreal/index.json is rasterized onto an 8 m grid in game
## coordinates, keeping the highest ground surface at each point. Points no cell covers stay empty (old terrain there).
## File: "PRG1", x0, z0, cell (f32), w, h (s32), raw size (u32), deflate(u16 heights: (y + 50) * 100; 0 = empty).
## usage: godot --headless --path . -s tools/photoreal_ground.gd [-- --only=cell,cell]
const CELL := 8.0
const DIR := "res://data/photoreal/"
var GROUND := RegEx.create_from_string("^(asphalt|underlay|grass|lawn|turf|yard|sidewalk|curb|lot|front_walk|walk|road|drive|field|dirt|gravel|sand|parking)")

func _init() -> void:
	var idx = JSON.parse_string(FileAccess.get_file_as_string(DIR + "index.json"))
	var only := []
	for a in OS.get_cmdline_user_args():
		if a.begins_with("--only="): only = a.substr(7).split(",")
	var cells: Array = idx["cells"].filter(func(c): return c.get("glb", true) and (only.is_empty() or c["cell"] in only))
	# grid extent: every cell's bounds with its offset
	var x0 := INF; var z0 := INF; var x1 := -INF; var z1 := -INF
	for c in cells:
		var b: Array = c["bounds_game"]; var o: Array = c.get("offset", [0, 0])
		x0 = minf(x0, b[0] + o[0]); z0 = minf(z0, b[1] - o[1]); x1 = maxf(x1, b[2] + o[0]); z1 = maxf(z1, b[3] - o[1])
	x0 = floorf(x0 / CELL) * CELL; z0 = floorf(z0 / CELL) * CELL
	var w := int(ceilf((x1 - x0) / CELL)) + 1; var h := int(ceilf((z1 - z0) / CELL)) + 1
	var g := PackedFloat32Array(); g.resize(w * h); g.fill(-1e9)
	print("grid %d x %d over %d cells" % [w, h, cells.size()])
	var t0 := Time.get_ticks_msec(); var n := 0
	for c in cells:
		var o: Array = c.get("offset", [0, 0])
		var sc := _packed(DIR + "cells/" + c["cell"] + ".glbz")
		if sc == null: print("  no scene ", c["cell"]); continue
		var tris := 0
		for mi in sc.find_children("*", "MeshInstance3D", true, false):
			var xf: Transform3D = Transform3D(Basis(), Vector3(o[0], o[2] if o.size() > 2 else 0.0, -o[1])) * _global(mi, sc)
			var m: Mesh = (mi as MeshInstance3D).mesh
			for i in m.get_surface_count():
				var mat := m.surface_get_material(i)
				if mat == null or not GROUND.search(mat.resource_name): continue
				var a := m.surface_get_arrays(i)
				var v: PackedVector3Array = a[Mesh.ARRAY_VERTEX]; var ix: PackedInt32Array = a[Mesh.ARRAY_INDEX]
				for k in range(0, ix.size(), 3):
					_raster(g, w, h, x0, z0, xf * v[ix[k]], xf * v[ix[k + 1]], xf * v[ix[k + 2]]); tris += 1
		sc.free(); n += 1
		if n % 20 == 0: print("  %d / %d cells, %.0f s" % [n, cells.size(), (Time.get_ticks_msec() - t0) / 1000.0])
	var raw := PackedByteArray(); raw.resize(w * h * 2)
	var filled := 0
	for k in w * h:
		var y: float = g[k]
		if y < -1e8: raw.encode_u16(k * 2, 0)
		else: raw.encode_u16(k * 2, clampi(int(roundf((y + 50.0) * 100.0)), 1, 65535)); filled += 1
	var comp := raw.compress(FileAccess.COMPRESSION_DEFLATE)
	var f := FileAccess.open(DIR + "ground.bin", FileAccess.WRITE)
	f.store_buffer("PRG1".to_ascii_buffer()); f.store_float(x0); f.store_float(z0); f.store_float(CELL)
	f.store_32(w); f.store_32(h); f.store_32(raw.size()); f.store_buffer(comp); f.close()
	print("ground.bin: %d of %d points filled, %.1f MB, %.0f s" % [filled, w * h, comp.size() / 1e6, (Time.get_ticks_msec() - t0) / 1000.0])
	quit()

func _global(n: Node, root: Node) -> Transform3D:
	var xf := Transform3D.IDENTITY
	var p := n
	while p != null and p != root:
		if p is Node3D: xf = (p as Node3D).transform * xf
		p = p.get_parent()
	return xf

func _packed(path: String) -> Node:
	var f := FileAccess.open_compressed(path, FileAccess.READ, FileAccess.COMPRESSION_ZSTD)
	if f == null: return null
	var b := f.get_buffer(f.get_32())
	var doc := GLTFDocument.new(); var st := GLTFState.new()
	if doc.append_from_buffer(b, "", st) != OK: return null
	return doc.generate_scene(st)

## Every grid point inside the triangle (in x/z) takes the triangle's height there if it is higher.
func _raster(g: PackedFloat32Array, w: int, h: int, x0: float, z0: float, a: Vector3, b: Vector3, c: Vector3) -> void:
	var i0 := maxi(0, ceili((minf(a.x, minf(b.x, c.x)) - x0) / CELL)); var i1 := mini(w - 1, floori((maxf(a.x, maxf(b.x, c.x)) - x0) / CELL))
	var j0 := maxi(0, ceili((minf(a.z, minf(b.z, c.z)) - z0) / CELL)); var j1 := mini(h - 1, floori((maxf(a.z, maxf(b.z, c.z)) - z0) / CELL))
	if i1 < i0 or j1 < j0: return
	var d := (b.z - c.z) * (a.x - c.x) + (c.x - b.x) * (a.z - c.z)
	if absf(d) < 1e-6: return
	for j in range(j0, j1 + 1):
		var pz := z0 + j * CELL
		for i in range(i0, i1 + 1):
			var px := x0 + i * CELL
			var l1 := ((b.z - c.z) * (px - c.x) + (c.x - b.x) * (pz - c.z)) / d
			var l2 := ((c.z - a.z) * (px - c.x) + (a.x - c.x) * (pz - c.z)) / d
			var l3 := 1.0 - l1 - l2
			if l1 < -1e-4 or l2 < -1e-4 or l3 < -1e-4: continue
			var y := l1 * a.y + l2 * b.y + l3 * c.y
			var k := j * w + i
			if y > g[k]: g[k] = y

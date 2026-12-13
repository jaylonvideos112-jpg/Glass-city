extends Node3D
## The photoreal map in the game (owner, 2026-12-11: "Import map into godot project").
## Streams the cells converted from the Blender photoreal build (tools/photoreal/cell_to_godot.py ->
## res://data/photoreal/: cells/<cell>.glb + .json, lib/<model>.glb, index.json) around the player:
##   * cells within LOAD_R of the focus are read on a worker thread with GLTFDocument (runtime import: no copies in
##     .godot/imported, the map is far too big for the editor importer) and added; cells past UNLOAD_R are freed
##   * placed models (trees, poles, bins, shrubs, house parts ...) are drawn with one MultiMesh per model part per
##     cell, from lib/<model>.glb loaded once; trees fade out at TREE_FAR, small props at PROP_FAR
##   * where a photoreal cell is loaded, the old generated city's meshes under it are hidden; its collision, street data
##     and everything the game systems read from it stay, so walking, driving, peds and traffic still work
##   * each cell gets its own collision (ground, buildings, bridges, walls: not leaves, water, paint or glass decals),
##     and the old city's collision under it is switched off, so you walk and drive on the photoreal map; Terrain.height()
##     reads the photoreal ground (data/photoreal/ground.bin) so people, cars and spawns match it too
##   * past the full-detail radius, out to FAR_R, each cell shows its far block model (data/photoreal/lod/<cell>.res,
##     tools/photoreal_lod.gd: a 12.5 m grid of roof / ground / tree-crown heights), so the skyline reaches the horizon
##   * satellite cells (the moved town cores) are placed with their layout offset
## Off with --no-photoreal. This node sits in main.world and is shifted by origin rebasing like the other world nodes.

const DIR := "res://data/photoreal/"
var LOAD_R := 900.0      # GC_PHOTOREAL_R env overrides (small machines, screenshots)
var FAR_R := 6000.0      # far block models out to here
var far := {}            # name -> MeshInstance3D (far block model)
var only := PackedStringArray()
var UNLOAD_R := 1300.0
const TREE_FAR := 380.0
const PROP_FAR := 260.0

var main: Node
var cells := {}          # name -> info (bounds_game, offset, ...)
var loaded := {}         # name -> Node3D
var pending := {}        # name -> true while queued or loading
## Cells load on one thread of our own, not the WorkerThreadPool: building a glTF scene asks the main thread for render
## resources, and at startup / teleports the main thread waits on the chunk loader's pool tasks; with our tasks holding
## the pool's (two) threads nobody could finish (deadlock).
var _thread: Thread
var _sem := Semaphore.new()
var _queue: Array = []
var _quit := false
var ready_nodes := {}    # name -> [Node3D, info] built off-thread
var _mutex := Mutex.new()
var _lib := {}           # model -> Array of [Mesh, Transform3D]
var _t := 0.0
var _hidden_chunks := {} # chunk key -> the chunk node we hid
var enabled := false

func _ready() -> void:
	if "--no-photoreal" in OS.get_cmdline_user_args() or not FileAccess.file_exists(DIR + "index.json"):
		Terrain.use_photoreal = false
		return
	var idx = JSON.parse_string(FileAccess.get_file_as_string(DIR + "index.json"))
	if not (idx is Dictionary): return
	only = OS.get_environment("GC_PHOTOREAL_ONLY").split(",", false)     # full detail only for these (small machines)
	for c in idx.get("cells", []): cells[c["cell"]] = c
	enabled = not cells.is_empty()
	for a in OS.get_cmdline_user_args():          # headless tests on the 7 GB sandbox: only the nearest cells
		if a.begins_with("--test="): LOAD_R = 250.0; UNLOAD_R = 650.0; FAR_R = 2500.0
	if OS.get_environment("GC_FAR_R") != "": FAR_R = float(OS.get_environment("GC_FAR_R"))
	if OS.get_environment("GC_PHOTOREAL_R") != "":
		LOAD_R = float(OS.get_environment("GC_PHOTOREAL_R")); UNLOAD_R = LOAD_R + 400.0
	position = -main.world_offset if main else Vector3.ZERO
	_thread = Thread.new(); _thread.start(_loader)
	_add_lake()

## Lake Glassmere (Lake Erie) round the island: the converted cells are land only. One big plane at the game's water
## level with the chunks' water material; it follows the player in x/z so it never ends (it's flat anyway).
var lake: MeshInstance3D
func _add_lake() -> void:
	lake = MeshInstance3D.new(); lake.name = "Lake"
	var pm := PlaneMesh.new(); pm.size = Vector2(60000, 60000); pm.subdivide_width = 0; pm.subdivide_depth = 0
	lake.mesh = pm
	var wy: float = float(main.streamer.manifest.get("water_y", -1.6)) if main and main.streamer else -1.6
	lake.position = Vector3(0, wy - 0.02, 0)       # just under the river surfaces (-1.6) and just over the riverbed (-1.655)
	if main and main.streamer: lake.material_override = main.streamer._mat("water")
	lake.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	add_child(lake)

func _loader() -> void:
	while true:
		_sem.wait()
		_mutex.lock()
		if _quit: _mutex.unlock(); return
		var nm = _queue.pop_front() if not _queue.is_empty() else null
		_mutex.unlock()
		if nm != null: _load_cell(nm)

func _exit_tree() -> void:
	if _thread and _thread.is_started():
		_mutex.lock(); _quit = true; _queue.clear(); _mutex.unlock()
		_sem.post()
		# wait only while the loader is idle-able: a load in progress may need the main thread, which is here
		var t0 := Time.get_ticks_msec()
		while _thread.is_alive() and Time.get_ticks_msec() - t0 < 3000: OS.delay_msec(10)
		if not _thread.is_alive(): _thread.wait_to_finish()

## Cell rectangle in game metres (x0, z0, x1, z1) with its layout offset applied.
func _rect(c: Dictionary) -> Rect2:
	var b: Array = c["bounds_game"]; var o: Array = c.get("offset", [0, 0])
	return Rect2(b[0] + o[0], b[1] - o[1], b[2] - b[0], b[3] - b[1])

func _process(dt: float) -> void:
	if not enabled or main == null: return
	_mutex.lock()
	var done := ready_nodes.duplicate(); ready_nodes.clear()
	_mutex.unlock()
	for nm in done:
		pending.erase(nm)
		var n: Node3D = done[nm][0]
		if n == null: continue
		_fix_materials(n)          # main thread: texture loads and uploads from a worker can deadlock (GL, blocked main)
		_add_collision(n)
		_add_prop_collision(n)
		add_child(n); loaded[nm] = n
		if far.has(nm):                 # the full model replaces its far blocks
			if far[nm] != null and is_instance_valid(far[nm]): far[nm].queue_free()
			far.erase(nm)
		_hide_old()
	_t += dt
	if _t < 0.5: return
	_t = 0.0
	var fw: Vector3 = main.focus_world()
	if lake: lake.position.x = snappedf(fw.x, 1000.0); lake.position.z = snappedf(fw.z, 1000.0)
	update_focus(fw)
	_hide_old()

func update_focus(fw: Vector3) -> void:
	var p := Vector2(fw.x, fw.z)
	for nm in cells:
		var r := _rect(cells[nm])
		var d := _rect_dist(r, p)
		_far_cell(nm, d)
		if d < LOAD_R and not loaded.has(nm) and not pending.has(nm) and (only.is_empty() or nm in only):
			pending[nm] = true
			_mutex.lock(); _queue.append(nm); _mutex.unlock()
			_sem.post()
		elif d > UNLOAD_R and loaded.has(nm):
			loaded[nm].queue_free(); loaded.erase(nm)
			_unhide_old()

static func _rect_dist(r: Rect2, p: Vector2) -> float:
	var dx := maxf(maxf(r.position.x - p.x, 0.0), p.x - r.end.x)
	var dz := maxf(maxf(r.position.y - p.y, 0.0), p.y - r.end.y)
	return Vector2(dx, dz).length()

## Start loading every cell near a point now (spawn, teleports). Doesn't block: building a scene on a worker can need
## the main thread (the GL renderer creates resources there), so waiting here would deadlock; is_idle() says when done.
func load_now(fw: Vector3) -> void:
	if not enabled: return
	update_focus(fw)

func is_idle() -> bool:
	return pending.is_empty()

## The far block model: shown while the cell is beyond the full-detail radius but inside FAR_R (and while its full
## model is still loading); tiny, so it loads on the spot.
func _far_cell(nm: String, d: float) -> void:
	var want := d < FAR_R and not loaded.has(nm)
	if want and not far.has(nm):
		var path := DIR + "lod/" + nm + ".res"
		if not ResourceLoader.exists(path): far[nm] = null; return
		var mi := MeshInstance3D.new(); mi.mesh = load(path); mi.name = "far_" + nm
		var o: Array = cells[nm].get("offset", [0, 0])
		mi.position = Vector3(o[0], o[2] if o.size() > 2 else 0.0, -o[1])
		mi.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
		add_child(mi); far[nm] = mi
	elif not want and far.has(nm):
		if far[nm] != null and is_instance_valid(far[nm]): far[nm].queue_free()
		far.erase(nm)

# ------------------------------------------------------------------ loading (worker thread)
func _gltf_scene(path: String) -> Node:
	var doc := GLTFDocument.new(); var st := GLTFState.new()
	if doc.append_from_file(ProjectSettings.globalize_path(path), st) != OK: return null
	return doc.generate_scene(st)

## A cell .glbz: the cell's .glb packed with Godot's zstd (tools/pack_glbz.gd): u32 size, then the bytes.
func _gltf_packed(path: String) -> Node:
	var f := FileAccess.open_compressed(path, FileAccess.READ, FileAccess.COMPRESSION_ZSTD)
	if f == null: return null
	var n := f.get_32()
	var b := f.get_buffer(n)
	var doc := GLTFDocument.new(); var st := GLTFState.new()
	if doc.append_from_buffer(b, "", st) != OK: return null
	var sc := doc.generate_scene(st)
	if sc: sc.set_meta("faces", _collision_faces(st))
	return sc

func _lib_parts(model: String) -> Array:
	_mutex.lock()
	var have = _lib.get(model)
	_mutex.unlock()
	if have != null: return have
	var parts := []
	var sc := _gltf_scene(DIR + "lib/" + _safe(model) + ".glb")
	if sc:
		_collect(sc, Transform3D.IDENTITY, parts)
		sc.free()
	_mutex.lock(); _lib[model] = parts; _mutex.unlock()
	return parts

func _collect(n: Node, xf: Transform3D, out: Array) -> void:
	var here := xf
	if n is Node3D: here = xf * (n as Node3D).transform
	if n is MeshInstance3D and (n as MeshInstance3D).mesh: out.append([(n as MeshInstance3D).mesh, here])
	for ch in n.get_children(): _collect(ch, here, out)

static func _safe(s: String) -> String:
	var r := RegEx.create_from_string("[^A-Za-z0-9_\\-]+")
	return r.sub(s, "_", true)

func _load_cell(nm: String) -> void:
	var info: Dictionary = cells[nm]
	var root := Node3D.new(); root.name = "pr_" + nm
	var o: Array = info.get("offset", [0, 0])
	root.position = Vector3(o[0], o[2] if o.size() > 2 else 0.0, -o[1])     # dz: a moved town's height step
	if info.get("glb", true):
		var sc := _gltf_packed(DIR + "cells/" + nm + ".glbz")
		if sc:
			root.add_child(sc)
			root.set_meta("faces", sc.get_meta("faces")); sc.remove_meta("faces")   # body made on the main thread
	var J = JSON.parse_string(FileAccess.get_file_as_string(DIR + "cells/" + nm + ".json"))
	if J is Dictionary:
		for model: String in J.get("instances", {}):
			var parts := _lib_parts(model)
			if parts.is_empty(): continue
			var xs: Array = J["instances"][model]
			var tree: bool = model.begins_with("src_bl_") or model.begins_with("src_cf_") or model.begins_with("src_tree") or model.begins_with("shrub")
			for part in parts:
				var mm := MultiMesh.new(); mm.transform_format = MultiMesh.TRANSFORM_3D
				mm.mesh = part[0]; mm.instance_count = xs.size()
				var xfs: Array[Transform3D] = []
				for i in xs.size():
					var a: Array = xs[i]
					var t := Transform3D(Basis(Vector3(a[0], a[1], a[2]), Vector3(a[3], a[4], a[5]), Vector3(a[6], a[7], a[8])), Vector3(a[9], a[10], a[11]))
					mm.set_instance_transform(i, t * part[1])
					xfs.append(t * part[1])
				var mmi := MultiMeshInstance3D.new(); mmi.multimesh = mm; mmi.name = _safe(model)
				mmi.set_meta("xfs", xfs)        # for prop collision (reading MultiMesh transforms back goes through the renderer)
				mmi.visibility_range_end = TREE_FAR if tree else PROP_FAR
				mmi.visibility_range_end_margin = 40.0
				mmi.visibility_range_fade_mode = GeometryInstance3D.VISIBILITY_RANGE_FADE_SELF
				if not tree: mmi.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF if model.begins_with("src_grate") else GeometryInstance3D.SHADOW_CASTING_SETTING_ON
				root.add_child(mmi)
	_mutex.lock(); ready_nodes[nm] = [root, info]; _mutex.unlock()

## Physics objects are created here, on the main thread: from a worker they wait for the main thread, which may itself
## be waiting on the chunk loader (startup deadlock).
func _add_collision(n: Node3D) -> void:
	if not n.has_meta("faces"): return
	var faces: PackedVector3Array = n.get_meta("faces"); n.remove_meta("faces")
	if faces.is_empty(): return
	var body := StaticBody3D.new(); body.name = "collision"
	var cs := CollisionShape3D.new(); var sh := ConcavePolygonShape3D.new()
	sh.backface_collision = true; sh.set_faces(faces); cs.shape = sh
	body.add_child(cs); n.add_child(body)

## Surfaces you walk through: water (only materials NAMED as water: "riverfront" or "lakeside" buildings are solid),
## leaves and shrubs, ground paint and puddles, LEDs, wires, decals. Glass, signs and lamp poles are solid (2026-12-12:
## the old pattern also matched "cp_cap_riverfront_*", so downtown riverfront buildings had no collision).
## Placed models (MultiMeshes) get simple shapes so you can't walk through them: tree trunks (a cylinder), poles,
## bins, porch posts and piers, doors, rail cars (their box). Leaves, shrubs, windows, steps and grates stay walk-through.
## One StaticBody3D per cell with a shape owner per instance (no node per instance).
const PROP_NO_COLLIDE := ["shrub", "hp_hp_win", "hp_hp_attic", "hp_hp_steps", "src_grate"]
static var _trunk: CylinderShape3D
var _prop_boxes := {}
func _add_prop_collision(root: Node3D) -> void:
	var body: StaticBody3D = null
	if _trunk == null:
		_trunk = CylinderShape3D.new(); _trunk.radius = 0.28; _trunk.height = 3.2
	for mmi in root.get_children():
		if not (mmi is MultiMeshInstance3D): continue
		var nm := String(mmi.name)
		var skip := false
		for k in PROP_NO_COLLIDE:
			if nm.begins_with(k): skip = true
		if skip:
			mmi.remove_meta("xfs"); continue
		var mm: MultiMesh = (mmi as MultiMeshInstance3D).multimesh
		var xfs: Array = mmi.get_meta("xfs", []); mmi.remove_meta("xfs")
		if mm == null or mm.mesh == null or xfs.is_empty(): continue
		var tree := nm.begins_with("src_bl_") or nm.begins_with("src_cf_") or nm.begins_with("src_tree")
		var shape: Shape3D
		var off := Transform3D.IDENTITY
		var ab: AABB = mm.mesh.get_aabb()
		if tree:
			shape = _trunk
			off = Transform3D(Basis(), Vector3(ab.get_center().x, 1.6, ab.get_center().z))
		else:
			if ab.size.y < 0.4 or ab.size.length() < 0.3: continue        # flat bits: nothing to bump into
			var key := "%.2f,%.2f,%.2f" % [ab.size.x, ab.size.y, ab.size.z]
			if not _prop_boxes.has(key):
				var bx := BoxShape3D.new(); bx.size = ab.size; _prop_boxes[key] = bx
			shape = _prop_boxes[key]
			off = Transform3D(Basis(), ab.get_center())
		if body == null:
			body = StaticBody3D.new(); body.name = "prop_collision"
		for xf0 in xfs:
			var t: Transform3D = (xf0 as Transform3D) * off
			if tree: t = Transform3D(Basis(), t.origin)          # trunks stand upright whatever the model's scale / lean
			var o := body.create_shape_owner(body)
			body.shape_owner_set_transform(o, t)
			body.shape_owner_add_shape(o, shape)
	if body: root.add_child(body)

var NO_COLLIDE := RegEx.create_from_string("(?i)^(water|river|lake|maumee|ottawa|swan|creek|pond|channel|harbor|canal|reservoir|pool_water|cs_pond|cs_pitwater|golf_water|join_water|leaf|leaves|shrub|hedge|puddle|field_line|road_paint|paint|bridge_paint|led)|(_led\\b|_led\\.|wire|cable|graffiti|decal|crosswalk|stripe|lamp_glow|sign_face)")
## The triangles of a cell that you can stand on or bump into, in the cell's own space. Read from the glTF state's
## importer meshes (CPU side): asking the generated ArrayMeshes for their arrays goes through the rendering server and,
## from a worker, waits for the main thread.
func _collision_faces(st: GLTFState) -> PackedVector3Array:
	var out := PackedVector3Array()
	var nodes := st.get_nodes(); var meshes := st.get_meshes()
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
		for i in im.get_surface_count():
			var mat := im.get_surface_material(i)
			if mat and NO_COLLIDE.search(mat.resource_name): continue
			var a := im.get_surface_arrays(i)
			var v: PackedVector3Array = a[Mesh.ARRAY_VERTEX]; var ix = a[Mesh.ARRAY_INDEX]
			if ix == null or (ix as PackedInt32Array).is_empty(): continue
			for j in (ix as PackedInt32Array): out.append(xf * v[j])
	return out

# ------------------------------------------------------------------ materials
## Blender material name -> the game's own Poly Haven set (textures/pbr, the same scans the Blender build used), laid
## on in world space (triplanar) so it tiles at real size with mipmaps; "vc" multiplies by the vertex colour the converter
## wrote from the build's per-face colours (house siding and roof colours sampled from the aerial / photos).
const MAT_RULES := [
	["^(asphalt|underlay_road|road|st_road)", "asphalt_02", 3.0, false],     # darker street asphalt (asphalt_04 read nearly white)
	["^parking", "asphalt_04", 3.0, false],
	["^(lot|drive|front_walk|walk_fill|pool_deck)", "concrete_pavement", 2.5, false],
	["^(sidewalk|curb|foundation|parapet|pier|bridge_concrete|arch_concrete|concrete)", "brushed_concrete", 2.5, false],
	["^(grass|turf|yard|lawn|underlay$|field)", "grass_ground", 2.2, false],
	["^(house_roof|shingles|cp_roof|roof_shingle)", "grey_roof_01", 1.2, true],
	["^(fac_brick_red|red_brick|brick_red)", "red_brick_03", 2.0, false],
	["^(fac_brick_br|brick_brown)", "brick_wall_005", 2.0, false],
	["^(fac_brick_bu|fac_brick_ta|brick_tan|brick_buff)", "brick_wall_001", 2.0, false],
	["brick", "brick_wall_003", 2.0, false],
	["^(hw_vinyl|siding|hw_wood|clapboard)", "exterior_wall_cladding", 2.5, true],
	["^house_brick", "brick_wall_003", 2.0, false],
	["^house_(?!roof|trim|part)", "exterior_wall_cladding", 2.5, true],
	["^shingles_", "grey_roof_01", 1.2, true],
	["^(roof_gravel|roof_membrane)", "concrete_pavement", 3.0, false],      # flat commercial roofs (were flat colour)
	["stucco", "white_stucco", 2.0, true],
	["^(metal_roof|roof_metal|corrugated|box_metal)", "box_profile_metal_sheet", 2.0, true],
	["^(sand|beach)", "coast_sand_01", 3.0, false],
]
var _rules: Array = []
var _mat_cache := {}
var _mip_done := {}

func _rule_for(name: String) -> Array:
	if _rules.is_empty():
		for r in MAT_RULES: _rules.append([RegEx.create_from_string(r[0]), r[1], r[2], r[3]])
	var base := name.get_slice(".", 0)
	for r in _rules:
		if r[0].search(base): return r
	return []

## Colour words in the build's material names (house_beige, shingles_brown ...) tint the game texture.
const TINTS := {"grey": Color(0.62, 0.62, 0.62), "gray": Color(0.62, 0.62, 0.62), "beige": Color(0.86, 0.79, 0.65),
	"white": Color(0.93, 0.93, 0.9), "blue": Color(0.55, 0.65, 0.78), "brown": Color(0.5, 0.38, 0.28),
	"yellow": Color(0.92, 0.84, 0.56), "green": Color(0.56, 0.66, 0.5), "taupe": Color(0.62, 0.57, 0.5),
	"red": Color(0.62, 0.3, 0.26), "tan": Color(0.8, 0.7, 0.55), "black": Color(0.2, 0.2, 0.2), "cream": Color(0.92, 0.88, 0.76)}

func _tint_of(name: String) -> Color:
	for w in TINTS:
		if name.contains(w): return TINTS[w]
	return Color.WHITE

func _has_tint(name: String) -> bool:
	return _tint_of(name) != Color.WHITE

const MACRO_SETS := ["asphalt_02", "asphalt_04", "concrete_pavement", "brushed_concrete", "grass_ground", "coast_sand_01"]
static var _macro := {}
static func _macro_tex(grass: bool) -> Texture2D:
	if _macro.has(grass): return _macro[grass]
	var n := FastNoiseLite.new()
	n.noise_type = FastNoiseLite.TYPE_SIMPLEX_SMOOTH; n.frequency = 0.012; n.fractal_octaves = 4; n.seed = 7 if grass else 3
	var g := Gradient.new()
	if grass:      # dry yellow-brown patches to lush darker green
		g.set_color(0, Color(0.86, 0.8, 0.6)); g.set_color(1, Color(0.82, 1.0, 0.78))
		g.add_point(0.5, Color(0.95, 0.95, 0.85))
	else:          # darker worn / damp patches on paving
		g.set_color(0, Color(0.7, 0.7, 0.69)); g.set_color(1, Color(1.0, 1.0, 1.0))
	var t := NoiseTexture2D.new()
	t.width = 512; t.height = 512; t.seamless = true; t.noise = n; t.color_ramp = g; t.generate_mipmaps = true
	_macro[grass] = t
	return t

func _game_mat(rule: Array, vc: bool, tint := Color.WHITE) -> Material:
	var key := "%s|%s|%s" % [rule[1], vc, tint.to_html()]
	_mutex.lock()
	var have = _mat_cache.get(key)
	_mutex.unlock()
	if have: return have
	var b := "res://textures/pbr/%s_" % rule[1]
	var m := StandardMaterial3D.new()
	m.albedo_texture = load(b + "diff.jpg")
	m.normal_enabled = true; m.normal_texture = load(b + "nor.jpg")
	m.roughness_texture = load(b + "rough.jpg"); m.roughness_texture_channel = BaseMaterial3D.TEXTURE_CHANNEL_RED
	m.uv1_triplanar = true; m.uv1_world_triplanar = true; m.uv1_scale = Vector3.ONE / float(rule[2])
	m.texture_filter = BaseMaterial3D.TEXTURE_FILTER_LINEAR_WITH_MIPMAPS_ANISOTROPIC
	m.albedo_color = Color(0.68, 0.78, 0.54) if rule[1] == "grass_ground" else tint     # (was 0.78/0.9/0.62: lawns read lime)
	m.vertex_color_use_as_albedo = vc
	if rule[1] in MACRO_SETS:
		# large-scale patchiness (worn, wet, dry, dirty) laid over in world space every ~45 m, so wide lawns and roads
		# don't show one tile repeated
		m.detail_enabled = true
		m.detail_blend_mode = BaseMaterial3D.BLEND_MODE_MUL
		m.detail_uv_layer = BaseMaterial3D.DETAIL_UV_2
		m.uv2_triplanar = true; m.uv2_world_triplanar = true; m.uv2_scale = Vector3.ONE / 45.0
		m.detail_albedo = _macro_tex(rule[1] == "grass_ground")
	_mutex.lock(); _mat_cache[key] = m; _mutex.unlock()
	return m

## Swap known materials for the game's sets; give every other texture mipmaps (runtime glTF images come without, which
## shimmers badly on brick and roofs at a distance).
var _mesh_done := {}
func _fix_materials(root: Node) -> void:
	var meshes := []
	for mi in root.find_children("*", "MeshInstance3D", true, false): meshes.append((mi as MeshInstance3D).mesh)
	for mmi in root.find_children("*", "MultiMeshInstance3D", true, false): meshes.append((mmi as MultiMeshInstance3D).multimesh.mesh)
	for mesh: Mesh in meshes:
		if mesh == null or _mesh_done.has(mesh.get_instance_id()): continue     # ids, not the meshes: freed cells must free
		_mesh_done[mesh.get_instance_id()] = true
		for i in mesh.get_surface_count():
			var mat := mesh.surface_get_material(i)
			if mat == null: continue
			var mname: String = mat.resource_name
			var from_vc := mname.ends_with("__vc")          # converter: colour travels as vertex colours
			if from_vc: mname = mname.trim_suffix("__vc")
			var rule := _rule_for(mname)
			if not rule.is_empty():
				var has_vc: bool = mesh is ArrayMesh and (mesh.surface_get_format(i) & Mesh.ARRAY_FORMAT_COLOR) != 0
				var vc: bool = has_vc and (from_vc or (rule[3] and not _has_tint(mname)))
				mesh.surface_set_material(i, _game_mat(rule, vc, Color.WHITE if vc else _tint_of(mname)))
			elif mat is BaseMaterial3D:
				var bm := mat as BaseMaterial3D
				if from_vc: bm.vertex_color_use_as_albedo = true
				bm.texture_filter = BaseMaterial3D.TEXTURE_FILTER_LINEAR_WITH_MIPMAPS_ANISOTROPIC
				for prop in ["albedo_texture", "normal_texture", "roughness_texture", "metallic_texture", "ao_texture", "emission_texture"]:
					var tx = bm.get(prop)
					if tx is ImageTexture and not _mip_done.has(tx.get_instance_id()):
						_mip_done[tx.get_instance_id()] = true
						var img: Image = tx.get_image()
						var cut: bool = prop == "albedo_texture" and bm.transparency == BaseMaterial3D.TRANSPARENCY_ALPHA_SCISSOR
						if img and (not img.has_mipmaps() or cut):
							if img.is_compressed(): img.decompress()
							if not img.has_mipmaps(): img.generate_mipmaps()
							if cut: img = _keep_coverage(img, bm.alpha_scissor_threshold)
							(tx as ImageTexture).set_image(img)
				if bm.transparency == BaseMaterial3D.TRANSPARENCY_ALPHA_SCISSOR:
					bm.alpha_antialiasing_mode = BaseMaterial3D.ALPHA_ANTIALIASING_ALPHA_TO_COVERAGE   # softer leaf edges where MSAA is on

## Leaf cards (alpha-scissor) thin out and sparkle in the distance because mipmapping averages their alpha below the
## cut-off. Scale each mip level's alpha so the share of pixels above the cut-off stays what it is at full size
## ("coverage-preserving mipmaps"). Runs once per leaf texture.
static func _keep_coverage(img: Image, cut: float) -> Image:
	if img.get_format() != Image.FORMAT_RGBA8: img.convert(Image.FORMAT_RGBA8)
	var w := img.get_width(); var h := img.get_height()
	var data := img.get_data()
	var levels := img.get_mipmap_count() + 1
	var c255 := cut * 255.0
	var target := _coverage(_alpha_hist(data, 0, w * h), c255, 1.0)
	if target <= 0.0: return img
	for lv in range(1, levels):
		var off := img.get_mipmap_offset(lv)
		var n := maxi(1, w >> lv) * maxi(1, h >> lv)
		var hist := _alpha_hist(data, off, n)
		var lo := 1.0; var hi := 8.0
		for it in 12:                     # the alpha scale that gives the same coverage (histogram, not pixels)
			var mid := (lo + hi) * 0.5
			if _coverage(hist, c255, mid) < target: lo = mid
			else: hi = mid
		var sc := (lo + hi) * 0.5
		if sc <= 1.001: continue
		var lut := PackedByteArray(); lut.resize(256)
		for a in 256: lut[a] = int(minf(255.0, a * sc))
		for i2 in n:
			var k := off + i2 * 4 + 3
			data[k] = lut[data[k]]
	return Image.create_from_data(w, h, true, Image.FORMAT_RGBA8, data)

static func _alpha_hist(data: PackedByteArray, off: int, n: int) -> PackedInt32Array:
	var hist := PackedInt32Array(); hist.resize(256)
	for i in n: hist[data[off + i * 4 + 3]] += 1
	return hist

static func _coverage(hist: PackedInt32Array, c255: float, sc: float) -> float:
	var tot := 0; var above := 0
	for a in 256:
		tot += hist[a]
		if a * sc > c255: above += hist[a]
	return float(above) / float(maxi(tot, 1))

# ------------------------------------------------------------------ the old generated city under photoreal cells
## Move each instance of a chunk multimesh to the photoreal ground height (Terrain.height reads ground.bin).
func _reground(mmi: MultiMeshInstance3D) -> void:
	var mm := mmi.multimesh
	var root := mmi.get_parent() as Node3D
	if root == null: return
	var ro: Vector3 = root.global_position + main.world_offset
	for i in mm.instance_count:
		var t := mm.get_instance_transform(i)
		var w := ro + t.origin
		var gy := Terrain.height(w)
		t.origin.y = gy - ro.y + (0.02 if mmi.name.begins_with("furniture_") else 0.07)
		mm.set_instance_transform(i, t)
	mmi.set_meta("pr_grounded", true)

func covers(world: Vector3) -> bool:
	var p := Vector2(world.x, world.z)
	for nm in loaded:
		if _rect(cells[nm]).has_point(p): return true
	return false

func _hide_old() -> void:
	var s = main.streamer
	if s == null: return
	for k in s.loaded:
		if _hidden_chunks.get(k) == s.loaded[k]: continue        # (a chunk rebuilt after unloading is a new node)
		var c: Vector3 = s.chunk_world_origin(k) + Vector3(s.chunk_size * 0.5, 0, -s.chunk_size * 0.5)
		if covers(c):
			_set_visuals(s.loaded[k], false); _hidden_chunks[k] = s.loaded[k]

func _unhide_old() -> void:
	var s = main.streamer
	for k in _hidden_chunks.keys():
		if not s.loaded.has(k) or s.loaded[k] != _hidden_chunks[k]: _hidden_chunks.erase(k); continue
		var c: Vector3 = s.chunk_world_origin(k) + Vector3(s.chunk_size * 0.5, 0, -s.chunk_size * 0.5)
		if not covers(c):
			_set_visuals(s.loaded[k], true); _hidden_chunks.erase(k)

## Old chunk under a photoreal cell: meshes hidden and collision off (the cell has its own), or both back. The street
## furniture (hydrants, benches, bins, news boxes, mailboxes) and the lamps' night light pools stay, set down onto the
## photoreal ground: the photoreal build has no street furniture of its own.
func _set_visuals(n: Node, on: bool) -> void:
	if not on and n.has_meta("lamp_heads") and not n.has_meta("pr_heads"):     # night lamp lights at the new ground
		var ro: Vector3 = (n as Node3D).global_position + main.world_offset
		var hs: Array = n.get_meta("lamp_heads")
		for i in hs.size():
			var hv: Vector3 = hs[i]
			hs[i] = Vector3(hv.x, Terrain.height(ro + Vector3(hv.x, 0, hv.z)) - ro.y + 6.6, hv.z)
		n.set_meta("pr_heads", true)
	for ch in n.get_children():
		if ch is MultiMeshInstance3D and (String(ch.name).begins_with("furniture_") or ch.name == "lamp_pools"):
			if not on and not ch.has_meta("pr_grounded"): _reground(ch as MultiMeshInstance3D)
			continue
		if ch is GeometryInstance3D: (ch as GeometryInstance3D).visible = on
		elif ch is Label3D: (ch as Label3D).visible = on
		if ch is CollisionObject3D:
			var co := ch as CollisionObject3D
			if not on:
				if not co.has_meta("pr_layer"): co.set_meta("pr_layer", co.collision_layer)
				co.collision_layer = 0
			elif co.has_meta("pr_layer"):
				co.collision_layer = co.get_meta("pr_layer"); co.remove_meta("pr_layer")
		_set_visuals(ch, on)

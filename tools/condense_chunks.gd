extends SceneTree
## Dev tool (2026-12-12, owner: "I want photoreal Toledo map"): turns the game's chunk data (data/chunks, built 1:1 from
## real Toledo by build_city.py) into the CONDENSED photoreal layout (source_data/map_layout.json), so traffic, people,
## street names, parked cars, lamps, bars and labels follow the photoreal map everywhere:
##   main map          chunks kept as they are (1:1), entries outside the main box dropped
##   moved town cores  chunks from each satellite's real place moved by its offset (dx, dy, and dz, the height step from
##                     WORK/map/offsets.json) and re-filed under the chunk they land in; entries outside the source box dropped
##   countryside ring  new data-only chunks with the ring's roads (WORK/ring/*/area.json: country roads out from the
##                     edges, the loop road and the joins to the moved towns), linked into the road graph at their ends
##   everything else   (the real land that is now ring or lake) dropped
## Writes data/chunks_c/ and data/manifest_c.json (places, spawn and bbox remapped too); tools/condense_swap.sh swaps them in.
## usage: godot --headless --path . -s tools/condense_chunks.gd -- WORK
const CH := 200.0
var work := "/home/claude/gcwork"
var L: Dictionary
var MAIN: Rect2
var sats := []         # {name, src: Rect2, off: Vector3 (dx game, dy height, dz game)}
var out := {}          # Vector2i -> true for chunks written to data/chunks_c (written as we go: all in memory is > 7 GB)
var kept_nodes := {}   # node id -> [Vector2 game xz, street name]

func _init() -> void:
	var a := OS.get_cmdline_user_args()
	if a.size() > 0: work = a[0]
	L = JSON.parse_string(FileAccess.get_file_as_string("res://source_data/map_layout.json"))
	var offs = JSON.parse_string(FileAccess.get_file_as_string(work + "/map/offsets.json"))
	var m: Array = L["main"]
	MAIN = _rect_game(m)
	for s in L["satellites"]:
		var o: Array = offs.get(s["name"], [s["offset"][0], s["offset"][1], 0.0])
		sats.append({"name": s["name"], "src": _rect_game(s["source"]), "off": Vector3(o[0], o[2], -o[1])})
	var man = JSON.parse_string(FileAccess.get_file_as_string("res://data/manifest.json"))
	DirAccess.make_dir_recursive_absolute(ProjectSettings.globalize_path("res://data/chunks_c"))
	var t0 := Time.get_ticks_msec(); var n := 0; var kept := 0; var moved := 0
	for k in man["chunks"]:
		var key := Vector2i(int(k[0]), int(k[1]))
		var org := Vector2(key.x * CH, -key.y * CH)           # chunk origin, game x/z (chunk spans z in [org.y - CH, org.y])
		var sq := Rect2(org.x, org.y - CH, CH, CH)
		var piece := -2
		if sq.intersects(MAIN): piece = -1
		else:
			for i in sats.size():
				if sq.intersects(sats[i]["src"]): piece = i; break
		n += 1
		if n % 5000 == 0: print("  %d / %d chunks, %.0f s" % [n, man["chunks"].size(), (Time.get_ticks_msec() - t0) / 1000.0])
		if piece == -2: continue
		var c = _read(key)
		if c == null: continue
		if piece == -1:
			_filter(c, Vector3.ZERO, MAIN)
			_record_nodes(c)
			_put(key, c); kept += 1
		else:
			var s: Dictionary = sats[piece]
			var off: Vector3 = s["off"]
			var nk := Vector2i(floori((org.x + CH * 0.5 + off.x) / CH), floori(-(org.y - CH * 0.5 + off.z) / CH))
			var norg := Vector2(nk.x * CH, -nk.y * CH)
			var d := Vector3(org.x + off.x - norg.x, off.y, org.y + off.z - norg.y)   # old local -> new local
			_filter(c, Vector3.ZERO, s["src"], org)
			_shift(c, d)
			c["x"] = nk.x; c["z"] = nk.y; c["ox"] = norg.x; c["oz"] = norg.y
			_record_nodes(c)
			_put(nk, c); moved += 1
	print("kept %d main chunks, moved %d satellite chunks" % [kept, moved])
	_ring_roads()
	var keys := []
	for k in out: keys.append([k.x, k.y])
	man["chunks"] = keys
	man["places"] = _remap_places(man.get("places", []))
	var bb := _land_bbox()
	man["bbox"] = bb
	man["layout"] = "condensed (source_data/map_layout.json), tools/condense_chunks.gd"
	var f := FileAccess.open("res://data/manifest_c.json", FileAccess.WRITE); f.store_string(JSON.stringify(man)); f.close()
	print("wrote %d chunks in %.0f s" % [keys.size(), (Time.get_ticks_msec() - t0) / 1000.0])
	quit()

# plan box [x0, y0, x1, y1] (y north) -> game Rect2 over x/z
func _rect_game(b: Array) -> Rect2:
	return Rect2(b[0], -b[3], b[2] - b[0], b[3] - b[1])

func _read(key: Vector2i):
	var p := "res://data/chunks/%d_%d.bin" % [key.x, key.y]
	if not FileAccess.file_exists(p): return null
	var b := FileAccess.get_file_as_bytes(p)
	if b.size() > 8 and b.slice(0, 4).get_string_from_ascii() == "TCZ1":
		b = b.slice(8).decompress(b.decode_u32(4), FileAccess.COMPRESSION_DEFLATE)
	return bytes_to_var(b)

func _write(key: Vector2i, c: Dictionary) -> void:
	var raw := var_to_bytes(c)
	var comp := raw.compress(FileAccess.COMPRESSION_DEFLATE)
	var f := FileAccess.open("res://data/chunks_c/%d_%d.bin" % [key.x, key.y], FileAccess.WRITE)
	f.store_buffer("TCZ1".to_ascii_buffer()); f.store_32(raw.size()); f.store_buffer(comp); f.close()

func _put(key: Vector2i, c: Dictionary) -> void:
	if not out.has(key): out[key] = true; _write(key, c); return
	var o: Dictionary = _read_c(key)   # two pieces landing in one chunk: merge (local coords already in this chunk's frame)
	for k in ["layers", "streets", "labels", "bars", "roads", "ix", "props"]:
		if c.has(k): o[k] = o.get(k, []) + c[k]
	if c.has("col"): o["col"] = PackedVector3Array(o.get("col", PackedVector3Array())) + PackedVector3Array(c["col"])
	_write(key, o)

func _read_c(key: Vector2i) -> Dictionary:
	var b := FileAccess.get_file_as_bytes("res://data/chunks_c/%d_%d.bin" % [key.x, key.y])
	return bytes_to_var(b.slice(8).decompress(b.decode_u32(4), FileAccess.COMPRESSION_DEFLATE))

## Drop entries whose position (segment midpoint) is outside the box. org = the chunk origin (local -> game).
func _filter(c: Dictionary, _d: Vector3, box: Rect2, org := Vector2(INF, INF)) -> void:
	var o := Vector2(float(c["ox"]), float(c["oz"])) if org.x == INF else org
	var inb := func(x: float, z: float) -> bool: return box.has_point(Vector2(o.x + x, o.y + z))
	c["streets"] = c.get("streets", []).filter(func(s): return inb.call((s[1] + s[3]) * 0.5, (s[2] + s[4]) * 0.5))
	c["roads"] = c.get("roads", []).filter(func(r): return inb.call((r[2] + r[4]) * 0.5, (r[3] + r[5]) * 0.5))
	c["ix"] = c.get("ix", []).filter(func(q): return inb.call(q[1], q[2]))
	for k in ["labels", "bars", "props"]:
		c[k] = c.get(k, []).filter(func(e): return inb.call(e[1], e[2]))

## Remember the road graph's nodes (game x/z, street name) so ring roads can be joined to them.
func _record_nodes(c: Dictionary) -> void:
	var o := Vector2(float(c["ox"]), float(c["oz"]))
	var names := {}
	for s in c["streets"]: names["%.2f_%.2f" % [s[1], s[2]]] = s[0]
	for r in c["roads"]:
		var nm: String = names.get("%.2f_%.2f" % [r[2], r[3]], "")
		kept_nodes[r[0]] = [Vector2(o.x + r[2], o.y + r[3]), nm]
		kept_nodes[r[1]] = [Vector2(o.x + r[4], o.y + r[5]), nm]

## Move a chunk's content by d (new local = old local + d; d.y = height step).
func _shift(c: Dictionary, d: Vector3) -> void:
	for ly in c.get("layers", []):
		var v: PackedVector3Array = ly["v"]
		for i in v.size(): v[i] += d
		ly["v"] = v
	if c.has("col"):
		var cv: PackedVector3Array = c["col"]
		for i in cv.size(): cv[i] += d
		c["col"] = cv
	for s in c["streets"]: s[1] += d.x; s[2] += d.z; s[3] += d.x; s[4] += d.z
	for r in c["roads"]: r[2] += d.x; r[3] += d.z; r[4] += d.x; r[5] += d.z
	for q in c["ix"]: q[1] += d.x; q[2] += d.z
	for k in ["labels", "bars", "props"]:
		for e in c[k]:
			e[1] += d.x; e[2] += d.z
			if e.size() > 3 and (e[3] is float or e[3] is int): e[3] = float(e[3]) + d.y

const CLS := {"motorway": 0, "trunk": 1, "primary": 2, "secondary": 3, "tertiary": 4, "residential": 5, "unclassified": 5,
	"living_street": 6, "track": 6, "service": 6}
const MPH := {0: 65, 1: 55, 2: 45, 3: 45, 4: 40, 5: 35, 6: 15}

func _nid(p: Vector2) -> int:
	return -(absi(hash(Vector2i(roundi(p.x * 2.0), roundi(p.y * 2.0)))) % 1000000000000 + 1)

## The ring's roads (country roads, the loop road, the joins to the moved towns) as new chunk entries.
func _ring_roads() -> void:
	var d := DirAccess.open(work + "/ring")
	var segs := 0; var linked := 0
	var ring_new := {}
	for t in d.get_directories():
		var p := work + "/ring/" + t + "/area.json"
		if not FileAccess.file_exists(p): continue
		var A = JSON.parse_string(FileAccess.get_file_as_string(p))
		for rd in A.get("roads", []):
			var tags: Dictionary = rd.get("tags", {})
			var hw: String = tags.get("highway", "unclassified")
			if not CLS.has(hw.trim_suffix("_link")): continue
			var cls: int = CLS[hw.trim_suffix("_link")]
			var nm: String = tags.get("name", "")
			var pts := []
			for q in rd["pts"]: pts.append(Vector2(float(q[0]) - 100000.0, -float(q[1])))   # ring frame is 100 km east
			if pts.size() < 2: continue
			var ow := 1 if tags.get("oneway", "") == "yes" else 0
			var lanes := 2 if ow == 0 else 1
			var ids := []
			for i in pts.size():
				var id := _nid(pts[i])
				if i == 0 or i == pts.size() - 1:
					var j := _join(pts[i], nm)
					if j != 0: id = j; linked += 1
				ids.append(id)
			for i in pts.size() - 1:
				var a: Vector2 = pts[i]; var b: Vector2 = pts[i + 1]
				if a.distance_to(b) < 0.05: continue
				var mid := (a + b) * 0.5
				var key := Vector2i(floori(mid.x / CH), floori(-mid.y / CH))
				var org := Vector2(key.x * CH, -key.y * CH)
				if not ring_new.has(key):
					ring_new[key] = {"x": key.x, "z": key.y, "ox": org.x, "oz": org.y, "layers": [], "col": PackedVector3Array(),
						"streets": [], "labels": [], "bars": [], "roads": [], "ix": [], "props": []}
				var c: Dictionary = ring_new[key]
				var co := Vector2(float(c["ox"]), float(c["oz"]))
				c["roads"].append([ids[i], ids[i + 1], a.x - co.x, a.y - co.y, b.x - co.x, b.y - co.y, cls, lanes, ow, MPH[cls] * 0.44704, 7.0, 0])
				if nm != "": c["streets"].append([nm, a.x - co.x, a.y - co.y, b.x - co.x, b.y - co.y])
				segs += 1
	for key in ring_new: _put(key, ring_new[key])
	print("ring roads: %d segments in %d chunks, %d ends linked to the kept road graph" % [segs, ring_new.size(), linked])

## A kept graph node near a ring road's end (same street name preferred), or 0.
func _join(p: Vector2, nm: String) -> int:
	var best := 0; var bs := 1e9
	for id in kept_nodes:
		var e: Array = kept_nodes[id]
		var dd: float = (e[0] as Vector2).distance_to(p)
		if dd > 160.0: continue
		var sc := dd - (100.0 if nm != "" and e[1] == nm else 0.0)
		if sc < bs: bs = sc; best = id
	return best

func _remap_places(places: Array) -> Array:
	var outp := []
	for pl in places:
		var s := JSON.stringify(pl)
		var pos = null
		if pl is Dictionary and pl.has("x") and pl.has("z"): pos = Vector2(float(pl["x"]), float(pl["z"]))
		elif pl is Array and pl.size() >= 3 and (pl[1] is float or pl[1] is int): pos = Vector2(float(pl[1]), float(pl[2]))
		if pos == null: outp.append(pl); continue
		var np = _remap(pos)
		if np == null: continue
		if pl is Dictionary: pl["x"] = np.x; pl["z"] = np.y
		else: pl[1] = np.x; pl[2] = np.y
		outp.append(pl)
	return outp

## Real-map game x/z -> condensed map x/z (null where the real land was dropped).
func _remap(p: Vector2):
	if MAIN.has_point(p): return p
	for s in sats:
		if (s["src"] as Rect2).has_point(p): return p + Vector2(s["off"].x, s["off"].z)
	return null

func _land_bbox() -> Array:
	var x0 := INF; var z0 := INF; var x1 := -INF; var z1 := -INF
	for k in out:
		x0 = minf(x0, k.x * CH); x1 = maxf(x1, k.x * CH + CH); z0 = minf(z0, -k.y * CH - CH); z1 = maxf(z1, -k.y * CH)
	return [x0, z0, x1, z1]

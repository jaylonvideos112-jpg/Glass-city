class_name Terrain
## Coarse ground height (16 m grid from the LiDAR bare earth, data/terrain.bin) for "where is the ground here"
## questions: spawn spots, AI targets, street-level checks. Rendering and collision use the exact chunk meshes.
## Where the photoreal map exists, its own ground (data/photoreal/ground.bin, 8 m, made from the converted cells by
## tools/photoreal_ground.gd) is used first, so people, cars and spawns sit on the ground you see (2026-12-11).
static var _x0 := 0.0
static var _y0 := 0.0
static var _cell := 16.0
static var _w := 0
static var _h := 0
static var _g := PackedByteArray()
static var _loaded := false
static var _p_x0 := 0.0
static var _p_z0 := 0.0
static var _p_cell := 8.0
static var _p_w := 0
static var _p_h := 0
static var _p_g := PackedByteArray()
static var use_photoreal := true          # photoreal_map.gd turns it off with --no-photoreal

static func _load() -> void:
	_loaded = true
	var f := FileAccess.open("res://data/terrain.bin", FileAccess.READ)
	if f == null: return
	var b := f.get_buffer(f.get_length())
	if b.size() < 28 or b.slice(0, 4).get_string_from_ascii() != "TRZ1": return
	_x0 = b.decode_float(4); _y0 = b.decode_float(8); _cell = b.decode_float(12)
	_w = b.decode_s32(16); _h = b.decode_s32(20)
	var raw := b.decode_u32(24)
	_g = b.slice(28).decompress(raw, FileAccess.COMPRESSION_DEFLATE)
	if _g.size() != _w * _h * 2: _w = 0
	var pf := FileAccess.open("res://data/photoreal/ground.bin", FileAccess.READ)
	if pf:
		var pb := pf.get_buffer(pf.get_length())
		if pb.size() > 28 and pb.slice(0, 4).get_string_from_ascii() == "PRG1":
			_p_x0 = pb.decode_float(4); _p_z0 = pb.decode_float(8); _p_cell = pb.decode_float(12)
			_p_w = pb.decode_s32(16); _p_h = pb.decode_s32(20)
			_p_g = pb.slice(28).decompress(pb.decode_u32(24), FileAccess.COMPRESSION_DEFLATE)
			if _p_g.size() != _p_w * _p_h * 2: _p_w = 0

## Photoreal ground at (x, z), or NAN where the photoreal map has none (any of the 4 corners empty).
static func photoreal_height(x: float, z: float) -> float:
	if not _loaded: _load()
	if _p_w == 0 or not use_photoreal: return NAN
	var gx := (x - _p_x0) / _p_cell; var gz := (z - _p_z0) / _p_cell
	var i := floori(gx); var j := floori(gz)
	if i < 0 or j < 0 or i >= _p_w - 1 or j >= _p_h - 1: return NAN
	var a := _p_g.decode_u16((j * _p_w + i) * 2); var b := _p_g.decode_u16((j * _p_w + i + 1) * 2)
	var c := _p_g.decode_u16(((j + 1) * _p_w + i) * 2); var d := _p_g.decode_u16(((j + 1) * _p_w + i + 1) * 2)
	if a == 0 or b == 0 or c == 0 or d == 0: return NAN
	var fx := gx - i; var fz := gz - j
	return lerpf(lerpf(a, b, fx), lerpf(c, d, fx), fz) / 100.0 - 50.0

static func _at(i: int, j: int) -> float:
	i = clampi(i, 0, _w - 1); j = clampi(j, 0, _h - 1)
	return _g.decode_u16((j * _w + i) * 2) / 100.0 - 20.0

## Ground height (game y) at a world position (x east, z = -north). 0 if there is no terrain data.
static func height(p: Vector3) -> float:
	if not _loaded: _load()
	var ph := photoreal_height(p.x, p.z)
	if not is_nan(ph): return ph
	if _w == 0: return 0.0
	var gx := (p.x - _x0) / _cell - 0.5
	var gy := (-p.z - _y0) / _cell - 0.5
	var i := floori(gx); var j := floori(gy)
	var fx := gx - i; var fy := gy - j
	return lerpf(lerpf(_at(i, j), _at(i + 1, j), fx), lerpf(_at(i, j + 1), _at(i + 1, j + 1), fx), fy)

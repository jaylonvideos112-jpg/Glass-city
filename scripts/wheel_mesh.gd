extends RefCounted
## A road wheel: tyre with rounded shoulders and sidewall lettering band, a 5-spoke alloy rim with a dark barrel
## behind the spokes, and a centre cap. Axis along X, centred at the origin; one ArrayMesh with two surfaces
## (0 rubber, 1 alloy). Cached by radius.
static var _cache := {}
static var _rubber: StandardMaterial3D
static var _alloy: StandardMaterial3D

static var _steel: StandardMaterial3D

## A heavy-vehicle wheel (city bus): the same tyre, a steel disc wheel painted silver with ten hand holes, a raised
## hub with ten lug nuts. Surfaces: 0 rubber, 1 steel.
static func make_steel(r: float, width := 0.3) -> ArrayMesh:
	var key := "steel|%.2f|%.2f" % [r, width]
	if _cache.has(key): return _cache[key]
	var base := make(r, width)       # reuse the tyre surface
	if _steel == null:
		_steel = StandardMaterial3D.new(); _steel.albedo_color = Color(0.7, 0.71, 0.72); _steel.metallic = 0.6; _steel.roughness = 0.45
	var am := ArrayMesh.new()
	am.add_surface_from_arrays(Mesh.PRIMITIVE_TRIANGLES, base.surface_get_arrays(0))
	am.surface_set_material(0, base.surface_get_material(0))
	var N := 30
	var hw := width * 0.5
	var rim_r := r * 0.66
	var sa := SurfaceTool.new(); sa.begin(Mesh.PRIMITIVE_TRIANGLES)
	var sd := SurfaceTool.new(); sd.begin(Mesh.PRIMITIVE_TRIANGLES)      # dark: hand holes, the hub's shadow ring
	for side: float in [-1.0, 1.0]:
		var x: float = side * (hw - 0.05)      # dished in from the tyre face
		var holes := 10
		for i in N:
			var a0 := TAU * i / N; var a1 := TAU * (i + 1) / N
			# outer flange and disc between flange and hand-hole ring, the hand-hole ring, inner disc to the hub
			for ring in [[rim_r, rim_r * 0.84, 0.0], [rim_r * 0.84, rim_r * 0.62, 0.02], [rim_r * 0.5, r * 0.2, 0.03]]:
				var q := [Vector3(x - side * ring[2], cos(a0) * ring[0], sin(a0) * ring[0]), Vector3(x - side * ring[2], cos(a1) * ring[0], sin(a1) * ring[0]),
					Vector3(x - side * ring[2], cos(a1) * ring[1], sin(a1) * ring[1]), Vector3(x - side * ring[2], cos(a0) * ring[1], sin(a0) * ring[1])]
				_quad(sa, q, Vector3(side, 0, 0))
			# the hand-hole band: alternating steel web and dark holes
			var mid := (a0 + a1) * 0.5
			var hole: bool = fmod(mid / TAU * holes, 1.0) > 0.35 and fmod(mid / TAU * holes, 1.0) < 0.85
			var qh := [Vector3(x - side * 0.03, cos(a0) * rim_r * 0.62, sin(a0) * rim_r * 0.62), Vector3(x - side * 0.03, cos(a1) * rim_r * 0.62, sin(a1) * rim_r * 0.62),
				Vector3(x - side * 0.03, cos(a1) * rim_r * 0.5, sin(a1) * rim_r * 0.5), Vector3(x - side * 0.03, cos(a0) * rim_r * 0.5, sin(a0) * rim_r * 0.5)]
			_quad(sd if hole else sa, qh, Vector3(side, 0, 0))
			# raised hub: a short cylinder and its face
			var hr := r * 0.2
			var qc := [Vector3(x - side * 0.03, cos(a0) * hr, sin(a0) * hr), Vector3(x - side * 0.03, cos(a1) * hr, sin(a1) * hr),
				Vector3(x + side * 0.04, cos(a1) * hr * 0.9, sin(a1) * hr * 0.9), Vector3(x + side * 0.04, cos(a0) * hr * 0.9, sin(a0) * hr * 0.9)]
			_quad(sa, qc, Vector3(0, cos(mid), sin(mid)))
			var c := Vector3(x + side * 0.04, 0, 0)
			for pp in [c, c + Vector3(0, cos(a0), sin(a0)) * hr * 0.9, c + Vector3(0, cos(a1), sin(a1)) * hr * 0.9]:
				sa.set_normal(Vector3(side, 0, 0)); sa.add_vertex(pp)
		for k in 10:      # lug nuts on a ring
			var a := TAU * k / 10.0 + 0.3
			var cpos := Vector3(x - side * 0.01, cos(a) * r * 0.27, sin(a) * r * 0.27)
			var s2 := r * 0.025
			var q2 := [cpos + Vector3(side * 0.02, -s2, -s2), cpos + Vector3(side * 0.02, s2, -s2), cpos + Vector3(side * 0.02, s2, s2), cpos + Vector3(side * 0.02, -s2, s2)]
			_quad(sa, q2, Vector3(side, 0, 0))
	sa.commit(am); am.surface_set_material(1, _steel)
	sd.commit(am); am.surface_set_material(2, base.surface_get_material(0))
	_cache[key] = am
	return am

static func make(r: float, width := 0.24) -> ArrayMesh:
	var key := "%.2f|%.2f" % [r, width]
	if _cache.has(key): return _cache[key]
	if _rubber == null:
		_rubber = StandardMaterial3D.new(); _rubber.albedo_color = Color(0.05, 0.05, 0.055); _rubber.roughness = 0.9
		_alloy = StandardMaterial3D.new(); _alloy.albedo_color = Color(0.72, 0.73, 0.75); _alloy.metallic = 0.9; _alloy.roughness = 0.28
	var N := 28
	var hw := width * 0.5
	var am := ArrayMesh.new()
	# --- tyre: tread + rounded shoulders + sidewalls (inner radius = rim)
	var st := SurfaceTool.new(); st.begin(Mesh.PRIMITIVE_TRIANGLES)
	var rim_r := r * 0.66
	# profile across the tread from -x to +x: [x, radius, normal x, normal r]
	var prof := [[-hw, rim_r, -1.0, 0.0], [-hw, r * 0.9, -0.9, 0.3], [-hw * 0.82, r * 0.985, -0.4, 0.9], [-hw * 0.6, r, 0.0, 1.0],
		[hw * 0.6, r, 0.0, 1.0], [hw * 0.82, r * 0.985, 0.4, 0.9], [hw, r * 0.9, 0.9, 0.3], [hw, rim_r, 1.0, 0.0]]
	for i in N:
		var a0 := TAU * i / N; var a1 := TAU * (i + 1) / N
		for k in prof.size() - 1:
			var p0: Array = prof[k]; var p1: Array = prof[k + 1]
			var v := [_pt(p0, a0), _pt(p1, a0), _pt(p1, a1), _pt(p0, a1)]
			var n := [_nm(p0, a0), _nm(p1, a0), _nm(p1, a1), _nm(p0, a1)]
			for j in [0, 2, 1, 0, 3, 2]:
				st.set_normal(n[j]); st.add_vertex(v[j])
	st.commit(am)
	am.surface_set_material(0, _rubber)
	# --- alloy: dark barrel disc, 5 spokes, outer lip ring, centre cap (both sides so it reads either way round)
	var sa := SurfaceTool.new(); sa.begin(Mesh.PRIMITIVE_TRIANGLES)
	for side: float in [-1.0, 1.0]:
		var x: float = side * (hw - 0.03)
		# lip ring
		for i in N:
			var a0 := TAU * i / N; var a1 := TAU * (i + 1) / N
			var q := [Vector3(x, cos(a0) * rim_r, sin(a0) * rim_r), Vector3(x, cos(a1) * rim_r, sin(a1) * rim_r),
				Vector3(x, cos(a1) * rim_r * 0.88, sin(a1) * rim_r * 0.88), Vector3(x, cos(a0) * rim_r * 0.88, sin(a0) * rim_r * 0.88)]
			_quad(sa, q, Vector3(side, 0, 0))
			# recessed barrel (dark-ish metal look comes from the angle) between the spokes
			var b := [Vector3(x - side * 0.06, cos(a0) * rim_r * 0.88, sin(a0) * rim_r * 0.88), Vector3(x - side * 0.06, cos(a1) * rim_r * 0.88, sin(a1) * rim_r * 0.88),
				Vector3(x - side * 0.06, cos(a1) * r * 0.12, sin(a1) * r * 0.12), Vector3(x - side * 0.06, cos(a0) * r * 0.12, sin(a0) * r * 0.12)]
			_quad(sa, b, Vector3(side, 0, 0) * 0.3 + Vector3(0, cos((a0 + a1) * 0.5), sin((a0 + a1) * 0.5)) * 0.2)
		for k in 5:        # spokes: tapered, slightly dished
			var a := TAU * k / 5.0
			var d := Vector3(0, cos(a), sin(a)); var t := Vector3(0, -sin(a), cos(a))
			var w0 := r * 0.11; var w1 := r * 0.07
			var q2 := [Vector3(x - side * 0.01, 0, 0) + d * r * 0.14 - t * w0, Vector3(x - side * 0.04, 0, 0) + d * rim_r * 0.9 - t * w1,
				Vector3(x - side * 0.04, 0, 0) + d * rim_r * 0.9 + t * w1, Vector3(x - side * 0.01, 0, 0) + d * r * 0.14 + t * w0]
			_quad(sa, q2, Vector3(side, 0, 0))
		# centre cap
		for i in 10:
			var a0 := TAU * i / 10.0; var a1 := TAU * (i + 1) / 10.0
			var c := Vector3(x + side * 0.005, 0, 0)
			var tri := [c, c + Vector3(0, cos(a0), sin(a0)) * r * 0.15, c + Vector3(0, cos(a1), sin(a1)) * r * 0.15]
			for p in [tri[0], tri[1], tri[2], tri[0], tri[2], tri[1]]:
				sa.set_normal(Vector3(side, 0, 0)); sa.add_vertex(p)
	sa.commit(am)
	am.surface_set_material(1, _alloy)
	_cache[key] = am
	return am

static func _pt(p: Array, a: float) -> Vector3:
	return Vector3(p[0], cos(a) * p[1], sin(a) * p[1])

static func _nm(p: Array, a: float) -> Vector3:
	return Vector3(p[2], cos(a) * p[3], sin(a) * p[3]).normalized()

static func _quad(st: SurfaceTool, q: Array, n: Vector3) -> void:
	for j in [0, 1, 2, 0, 2, 3, 0, 2, 1, 0, 3, 2]:     # double-sided: cheap and never shows a hole
		st.set_normal(n.normalized()); st.add_vertex(q[j])

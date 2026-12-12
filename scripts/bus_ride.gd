extends Node
## The opening's bus ride (owner 2026-12-12: "After the hospital they catch the bus and it takes them to their side, all
## in one cutscene"; everyone wakes at the West hospital; the bus drops you at a stop in your turf; outside chase shots).
## Route per side: source_data/bus_ride.json (tools/make_bus_ride.gd: real roads from the hospital to a real bus stop
## in that side's turf). The ride is filmed as a few cinematic shots along the route with fades between them:
##   1. pulling away from the hospital (low tracking shot beside the bus)
##   2. middle of the route (wide, high chase from behind)
##   3. the last stretch into your neighbourhood (low front shot, the bus passing the camera)
##   4. at the stop: doors side, the bus pulls off and leaves you on the curb
## Each shot loads the city around it first (behind black). The player is hidden and parked on the bus meanwhile.
## await play(side) returns when you're standing at the stop.

signal finished
var main: Node
var R: Dictionary
var path: Array = []          # Vector3 points (y = ground)
var cum: Array = []           # distance along path at each point
var length := 0.0
var bus: Node3D
var shot := -1                # current shot (tests)
var shots_done := 0
var _fade: ColorRect
var fast := false             # tests: short shots

const SPEED := 12.0           # m/s on screen

func _ready() -> void:
	R = JSON.parse_string(FileAccess.get_file_as_string("res://source_data/bus_ride.json"))
	var ui := CanvasLayer.new(); ui.layer = 30; add_child(ui)
	_fade = ColorRect.new(); _fade.color = Color(0, 0, 0, 1); _fade.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	_fade.mouse_filter = Control.MOUSE_FILTER_IGNORE; ui.add_child(_fade)

func stop_for(side: String) -> Vector3:
	var s: Dictionary = R["sides"].get(side, R["sides"]["north"])
	return Vector3(float(s["stop"][0]), 0, float(s["stop"][1]))

func _build(side: String) -> void:
	var s: Dictionary = R["sides"].get(side, R["sides"]["north"])
	path = []; cum = []; length = 0.0
	for i in s["path"].size():
		var q: Array = s["path"][i]
		var p := Vector3(float(q[0]), 0, float(q[1]))
		if i > 0: length += p.distance_to(path[i - 1])
		path.append(p); cum.append(length)

## point and direction at distance d along the route
func at(d: float) -> Array:
	d = clampf(d, 0.0, length)
	var i := cum.bsearch(d)
	i = clampi(i, 1, path.size() - 1)
	var a: Vector3 = path[i - 1]; var b: Vector3 = path[i]
	var seg: float = maxf(float(cum[i]) - float(cum[i - 1]), 0.01)
	var p: Vector3 = a.lerp(b, clampf((d - float(cum[i - 1])) / seg, 0.0, 1.0))
	var dir: Vector3 = (b - a); dir.y = 0
	return [p, dir.normalized() if dir.length() > 0.01 else Vector3(0, 0, -1)]

func _ground(p: Vector3) -> float:
	return main.services._ground_y(p) if main.get("services") and main.services else Terrain.height(p)

func _make_bus() -> void:
	var tr = main.traffic
	var v: Dictionary = tr._type("bus")
	var paint := Color(tr.T["bus_paint"]) if tr.T.has("bus_paint") else Color(0.15, 0.35, 0.7)
	bus = Node3D.new(); bus.name = "OpeningBus"
	var mi := MeshInstance3D.new(); mi.mesh = tr.vehicle_mesh(v, paint)
	mi.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_ON
	bus.add_child(mi)
	if tr.has_model(v):          # the modelled bus has no wheels of its own
		var wr: float = tr.wheel_r(v)
		for az in [-1.0, 1.0]:
			for sx in [-1.0, 1.0]:
				var wm := MeshInstance3D.new(); wm.mesh = tr.WheelMesh.make(wr, 0.3)
				wm.position = Vector3(sx * (float(v["size"][1]) * 0.5 - 0.15), wr, az * float(v["size"][0]) * tr.axle_f(v))
				bus.add_child(wm)
	main.world.add_child(bus)

func _fade_to(a: float, t: float) -> void:
	var tw := create_tween(); tw.tween_property(_fade, "color:a", a, t if not fast else 0.01)
	await tw.finished

## load the city around a spot (behind black)
func _load_at(p: Vector3) -> void:
	main.streamer.load_now(p)
	if main.get("photoreal") and main.photoreal: main.photoreal.load_now(p)
	_park_player(p)
	for i in (5 if fast else 45): await get_tree().process_frame

func _park_player(p: Vector3) -> void:
	main.player.global_position = Vector3(p.x, _ground(p) + 1.0, p.z) - main.world_offset
	main.player.velocity = Vector3.ZERO

func _place_bus(d: float) -> Vector3:
	var pd := at(d)
	var p: Vector3 = pd[0]; var dir: Vector3 = pd[1]
	var right := dir.cross(Vector3.UP)
	p += right * 1.8                                   # drive in the right-hand lane
	p.y = _ground(p)
	var ahead := at(d + 6.0)[1] as Vector3
	var fwd := (dir + ahead).normalized()
	bus.global_transform = Transform3D(Basis.looking_at(fwd, Vector3.UP), p - main.world_offset)
	_park_player(p)
	return p

## one cinematic shot: the bus drives from d0 for `dur` seconds while the camera does `kind`
func _shot(d0: float, dur: float, kind: String, slow_to := -1.0) -> void:
	shot += 1
	await _load_at(at(d0)[0])
	var cam: Camera3D = main.camera
	var d := d0
	var t := 0.0
	var anchor := Vector3.ZERO
	var first := true
	if fast: dur = 0.2
	while t < dur:
		var dt := get_process_delta_time()
		t += dt
		var spd := SPEED
		if slow_to >= 0.0: spd = SPEED * clampf((slow_to - d) / 25.0, 0.0, 1.0) + 0.0
		d = minf(d + spd * dt, length)
		var p: Vector3 = _place_bus(d) - main.world_offset
		var fwd := -bus.global_transform.basis.z
		var right := fwd.cross(Vector3.UP)
		match kind:
			"side":           # low tracking shot beside the bus
				cam.global_position = p + right * 7.0 + Vector3(0, 1.4, 0) - fwd * 2.0
				cam.look_at(p + Vector3(0, 1.6, 0) + fwd * 2.0, Vector3.UP)
			"chase":          # wide, high, from behind
				cam.global_position = p - fwd * 22.0 + Vector3(0, 11.0, 0) + right * 4.0
				cam.look_at(p + fwd * 10.0, Vector3.UP)
			"front":          # camera planted ahead; the bus comes at it and passes
				if first: anchor = p + fwd * 45.0 + right * 6.0 + Vector3(0, 1.2, 0)
				cam.global_position = anchor
				cam.look_at(p + Vector3(0, 1.8, 0), Vector3.UP)
			"stop":           # curb side at the stop
				if first: anchor = p + right * 9.0 + fwd * 6.0 + Vector3(0, 1.7, 0)
				cam.global_position = anchor
				cam.look_at(p + Vector3(0, 1.5, 0), Vector3.UP)
		if first:
			first = false
			_fade_to(0.0, 0.6)          # (fades in while the bus is already moving)
		await get_tree().process_frame
	shots_done += 1
	await _fade_to(1.0, 0.5)

func play(side: String) -> void:
	_build(side)
	_make_bus()
	main.cam_override = true
	main.input_enabled = false
	main.player.model.visible = false
	main.player.set_physics_process(false)
	if main.get("hud") and main.hud: main.hud.visible = false
	_fade.color.a = 1.0
	var L := length
	await _shot(0.0, 7.0, "side")
	if L > 900.0: await _shot(L * 0.45, 7.0, "chase")
	await _shot(maxf(L - 200.0, L * 0.6), 9.0, "front")
	# at the stop: the bus pulls in, you step off, it drives away
	await _shot(maxf(L - 60.0, 0.0), 6.0, "stop", L)
	var stop := stop_for(side)
	var pd := at(length)
	var curb: Vector3 = stop + (pd[1] as Vector3).cross(Vector3.UP) * 4.5      # the sidewalk beside the stop
	bus.queue_free()
	main.player.set_physics_process(true)
	main.player.model.visible = true
	main.spawn_at(curb)
	main.player.model.rotation.y = atan2(-(pd[1] as Vector3).x, -(pd[1] as Vector3).z) + PI * 0.5
	main.cam_yaw = main.player.model.rotation.y
	main.cam_override = false
	if main.get("hud") and main.hud: main.hud.visible = true
	await _fade_to(0.0, 0.8)
	finished.emit()
	queue_free()

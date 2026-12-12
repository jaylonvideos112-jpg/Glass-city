extends Node
## Street life (GTA 6 feel, owner 2026-12-12): what people on the sidewalks do besides walk, how they react to you and to
## trouble, and small street events that happen around you. Data and lines: source_data/street_life.json.
##   scenes   a person stops for a while: "chat" (two people face each other and talk), "phone", "smoke", "stoop"
##            (sits on house steps in residential areas); state "scene" in pedestrians.gd, stepped here
##   react    bump into someone and they stumble and snap at you; walk past and they greet you on your own side's turf
##            or glare in enemy turf; when trouble starts (a knockdown, a fight, gunfire) people near it either run or
##            stop and film it on their phones
##   events   every minute or two, near you but out of the way: an argument that ends in a shove, a mugging (the robber
##            runs; knock him down and the victim pays you), a street preacher downtown (Brother Ezekiel's lot), a dice
##            game on a corner at night
##   bubbles  short speech lines over heads (Label3D), only close to you, a few at a time
## Nothing here is saved: it's all passing.

var main: Node
var D: Dictionary
var rng := RandomNumberGenerator.new()
var bubbles: Array = []        # [Label3D, ped dict, time left]
var event: Dictionary = {}     # the street event in progress
var _event_t := 40.0
var _scan_t := 0.0
var clock := 0.0               # seconds since start; a person's "sl_cool" is the clock time it may react again
var incidents := 0             # trouble seen (tests)
var films := 0                 # people who stopped to film (tests)

func _ready() -> void:
	D = JSON.parse_string(FileAccess.get_file_as_string("res://source_data/street_life.json"))
	rng.randomize()
	var ev: Array = D["events"]["every_s"]
	_event_t = rng.randf_range(ev[0], ev[1])

func _line(kind: String) -> String:
	var ls: Array = D["lines"].get(kind, [""])
	var s: String = ls[rng.randi() % ls.size()]
	var nm: String = main.rpg.char_name if main.rpg and main.rpg.char_name != "" else "you"
	var crew := ""
	if main.get("turf") and main.turf: crew = main.turf.crew_name(main.turf.crew_at(main.focus_world()))
	return s.replace("{name}", nm).replace("{crew}", crew if crew != "" else "We")

func _peds() -> Array:
	return main.peds.peds if main.get("peds") and main.peds else []

func _physics_process(dt: float) -> void:
	if main == null or main.cam_override or not main.get("peds") or main.peds == null: return
	_tick_bubbles(dt)
	clock += dt
	var me: Vector3 = main.player.global_position + main.world_offset
	if main.current_car == null: _bumps_and_greets(me)
	_scan_t -= dt
	if _scan_t <= 0.0:
		_scan_t = 0.5
		_start_scenes(me)
	_step_event(dt, me)

func cooling(p: Dictionary) -> bool: return float(p.get("sl_cool", -1.0)) > clock
func cool(p: Dictionary, s: float) -> void: p["sl_cool"] = clock + s

# ------------------------------------------------------------------ scenes
## pedestrians.gd hands every person in state "scene" to here each frame; returns the pose [act, t].
func step_scene(p: Dictionary, dt: float) -> void:
	p["scene_t"] = float(p.get("scene_t", 0.0)) - dt
	var kind: String = p.get("scene", "")
	var t := float(p.get("scene_age", 0.0)) + dt; p["scene_age"] = t
	if p.has("face"):
		var to: Vector3 = p["face"] - p["pos"]
		if to.length() > 0.1: p["yaw"] = lerp_angle(p["yaw"], atan2(-to.x, -to.z), clampf(dt * 6.0, 0.0, 1.0))
	match kind:
		"chat", "argue": p["scene_pose"] = [17.0, fmod(t * 0.35, 1.0)] if fmod(t, 5.0) < 1.6 else [0.0, 0.0]
		"phone", "film": p["scene_pose"] = [16.0, 0.0]
		"smoke": p["scene_pose"] = [16.0, 0.0] if fmod(t, 4.0) < 1.2 else [0.0, 0.0]
		"stoop": p["scene_pose"] = [20.0, 0.5]
		"dice": p["scene_pose"] = [18.0, 0.0]
		"preach": p["scene_pose"] = [17.0, fmod(t * 0.5, 1.0)]
		_: p["scene_pose"] = [0.0, 0.0]
	# talking: a line now and then
	if kind in ["chat", "argue", "preach", "dice", "phone"] and fmod(t, 3.2) < dt and rng.randf() < 0.6:
		say(p, _line({"chat": "chat", "argue": "argue", "preach": "preacher", "dice": "dice", "phone": "phone"}[kind]))
	if kind == "film" and t > 0.5 and fmod(t, 6.0) < dt and rng.randf() < 0.5: say(p, _line("film"))
	if p["scene_t"] <= 0.0: end_scene(p)

func begin_scene(p: Dictionary, kind: String, dur: float, face = null) -> void:
	if not (p["state"] in ["walk", "wait", "cross", "scene"]): return
	p["state"] = "scene"; p["scene"] = kind; p["scene_t"] = dur; p["scene_age"] = 0.0
	if face is Vector3: p["face"] = face
	else: p.erase("face")
	if kind == "stoop" and p.has("seat"): p["pos"] = p["seat"]

func end_scene(p: Dictionary) -> void:
	if p["state"] != "scene": return
	p["state"] = "walk"; p.erase("scene"); p.erase("face"); p.erase("scene_pose"); p.erase("seat")
	var tr = main.traffic
	if tr and p["edge"] < tr.edges.size():     # back onto the sidewalk where it stood
		var e: Dictionary = tr.edges[p["edge"]]
		p["s"] = clampf((p["pos"] - tr.npos[e["a"]]).dot(e["dir"]), 0.0, float(e["len"]))

func _start_scenes(me: Vector3) -> void:
	var S: Dictionary = D["scenes"]; var rmax: float = D["range_m"]
	var walkers := []
	for p in _peds():
		if p["state"] == "walk" and (p["pos"] - me).length() < rmax: walkers.append(p)
	for p in walkers:
		if p["state"] != "walk" or cooling(p): continue
		var r := rng.randf()
		if r < float(S["chat"]["chance"]):
			for o in walkers:
				if o != p and o["state"] == "walk" and (o["pos"] - p["pos"]).length() < float(S["chat"]["pair_m"]):
					var dur := rng.randf_range(S["chat"]["dur"][0], S["chat"]["dur"][1])
					begin_scene(p, "chat", dur, o["pos"]); begin_scene(o, "chat", dur, p["pos"])
					break
		elif r < float(S["chat"]["chance"]) + float(S["phone"]["chance"]):
			begin_scene(p, "phone", rng.randf_range(S["phone"]["dur"][0], S["phone"]["dur"][1]))
		elif r < float(S["chat"]["chance"]) + float(S["phone"]["chance"]) + float(S["smoke"]["chance"]):
			begin_scene(p, "smoke", rng.randf_range(S["smoke"]["dur"][0], S["smoke"]["dur"][1]))
		elif r < float(S["chat"]["chance"]) + float(S["phone"]["chance"]) + float(S["smoke"]["chance"]) + float(S["stoop"]["chance"]):
			var seat = _stoop_near(p["pos"], float(S["stoop"]["seat_m"]))
			if seat != null:
				p["seat"] = seat[0]
				begin_scene(p, "stoop", rng.randf_range(S["stoop"]["dur"][0], S["stoop"]["dur"][1]), seat[1])

## Front steps of a house near a point (the photoreal map's placed house steps), with a point to face (the street).
func _stoop_near(pos: Vector3, r: float):
	var P = main.get("photoreal")
	if P == null or not P.has_method("steps_near"): return null
	var best = null; var bd := r
	for st in P.steps_near(pos, r):
		var d: float = (st[0] - pos).length()
		if d < bd: bd = d; best = st
	return best

# ------------------------------------------------------------------ reactions
func _bumps_and_greets(me: Vector3) -> void:
	var R: Dictionary = D["react"]
	var v: Vector3 = main.player.velocity if "velocity" in main.player else Vector3.ZERO
	var spd := Vector2(v.x, v.z).length()
	for p in _peds():
		if cooling(p) or not (p["state"] in ["walk", "wait", "scene"]): continue
		var d: float = Vector2(p["pos"].x - me.x, p["pos"].z - me.z).length()
		if d < float(R["bump_m"]) and spd > float(R["bump_speed"]):
			# knocked off balance: a stumble, a step back, a few words
			p["react_t"] = 0.6
			var away: Vector3 = p["pos"] - me; away.y = 0
			if away.length() > 0.01: p["pos"] = p["pos"] + away.normalized() * 0.35
			if p["state"] == "scene": end_scene(p)
			say(p, _line("bump")); cool(p, 8.0)
		elif d < float(R["greet_m"]) and rng.randf() < float(R["greet_chance"]) * 0.02:
			var st: String = main.turf.status_at(me) if main.get("turf") and main.turf else "neutral"
			if st == "home":
				say(p, _line("greet_home")); p["react_t"] = 0.0; cool(p, 30.0)
				if p["state"] == "walk": begin_scene(p, "chat", 1.8, me)
			elif st == "enemy":
				say(p, _line("glare_enemy")); cool(p, 30.0)

## Something happened at pos (knockdown, fight, gunfire, crash): people near it run or stop and film.
var _last_inc := {}            # kind -> msec, so a burst of shots counts once
func incident(pos: Vector3, kind := "fight") -> void:
	var now := Time.get_ticks_msec()
	if now - int(_last_inc.get(kind, -100000)) < 2500: return
	_last_inc[kind] = now
	incidents += 1
	var R: Dictionary = D["react"]
	var lo: float = R["watch_m"][0]; var hi: float = R["watch_m"][1]
	var film_p: float = R["film_share"] * (0.4 if kind == "gunfire" else 1.0)
	for p in _peds():
		if not (p["state"] in ["walk", "wait", "cross", "scene"]): continue
		if p.get("scene", "") == "film": continue
		var d: float = (p["pos"] - pos).length()
		if d < lo and kind != "gunfire": continue      # (too close: pedestrians.gd already scattered them)
		if d > hi: continue
		var r := rng.randf()
		if r < film_p:
			if p["state"] == "scene": end_scene(p)
			p["state"] = "walk"
			begin_scene(p, "film", rng.randf_range(8.0, 18.0), pos)
			films += 1
		elif r < film_p + float(R["flee_share"]) and main.peds.has_method("_flee"):
			if p["state"] == "scene": end_scene(p)
			main.peds._flee(p, pos)

# ------------------------------------------------------------------ events
func _hour() -> float:
	return main.tod.hour() if main.get("tod") and main.tod and main.tod.has_method("hour") else 14.0

func _in_hours(h: float, w: Array) -> bool:
	var a: float = w[0]; var b: float = w[1]
	return (h >= a and h < b) or (h + 24.0 >= a and h + 24.0 < b)

func _step_event(dt: float, me: Vector3) -> void:
	if not event.is_empty():
		_run_event(dt, me); return
	_event_t -= dt
	if _event_t > 0.0: return
	var ev: Array = D["events"]["every_s"]
	_event_t = rng.randf_range(ev[0], ev[1])
	start_event(_pick_event(me), me)

func _pick_event(me: Vector3) -> String:
	var h := _hour(); var downtown := Vector2(me.x, me.z).length() < 1400.0
	var pool := []
	for k in D["events"]["kinds"]:
		var e: Dictionary = D["events"]["kinds"][k]
		if not _in_hours(h, e["hours"]): continue
		if e.get("downtown_only", false) and not downtown: continue
		if e.get("not_downtown", false) and downtown: continue
		for i in int(e["weight"]): pool.append(k)
	return pool[rng.randi() % pool.size()] if not pool.is_empty() else ""

## People for an event: walkers between near_m[0] and near_m[1] from you.
func _cast(me: Vector3, n: int) -> Array:
	var nr: Array = D["events"]["near_m"]
	var c := []
	for p in _peds():
		var d: float = (p["pos"] - me).length()
		if p["state"] == "walk" and d > float(nr[0]) and d < float(nr[1]): c.append(p)
	c.shuffle()
	if c.size() < n: return []
	var a: Dictionary = c[0]; var out := [a]
	c.sort_custom(func(x, y): return (x["pos"] - a["pos"]).length() < (y["pos"] - a["pos"]).length())
	for p in c:
		if out.size() >= n: break
		if p != a: out.append(p)
	return out

func start_event(kind: String, me: Vector3) -> bool:
	if kind == "": return false
	var E: Dictionary = D["events"]["kinds"][kind]
	match kind:
		"argument":
			var c := _cast(me, 2)
			if c.is_empty(): return false
			var a: Dictionary = c[0]; var b: Dictionary = c[1]
			b["pos"] = a["pos"] + Vector3(1.1, 0, 0.3)
			begin_scene(a, "argue", 30.0, b["pos"]); begin_scene(b, "argue", 30.0, a["pos"])
			event = {"kind": kind, "a": a, "b": b, "t": 0.0, "shove_at": rng.randf_range(7.0, 12.0)}
		"mugging":
			var c := _cast(me, 2)
			if c.is_empty(): return false
			var victim: Dictionary = c[0]; var robber: Dictionary = c[1]
			robber["robber"] = true; robber["fighter"] = true
			if main.peds.has_method("_flee"): main.peds._flee(robber, me)       # runs away from you
			robber["flee_t"] = 25.0
			begin_scene(victim, "argue", 12.0, robber["pos"])
			say(victim, _line("mug_victim"))
			event = {"kind": kind, "victim": victim, "robber": robber, "t": 0.0, "reward": rng.randi_range(E["reward"][0], E["reward"][1]), "xp": float(E["xp"])}
			if main.hud: main.hud.flash("Someone's been robbed nearby")
		"preacher":
			var c := _cast(me, 1)
			if c.is_empty(): return false
			begin_scene(c[0], "preach", 70.0, me)
			event = {"kind": kind, "a": c[0], "t": 0.0}
		"dice":
			var c := _cast(me, 3)
			if c.is_empty(): return false
			var mid: Vector3 = c[0]["pos"]
			for i in c.size():
				var ang := TAU * i / c.size()
				c[i]["pos"] = mid + Vector3(cos(ang), 0, sin(ang)) * 0.8
				begin_scene(c[i], "dice", 60.0, mid)
			event = {"kind": kind, "who": c, "t": 0.0}
	return true

func _run_event(dt: float, me: Vector3) -> void:
	event["t"] = float(event["t"]) + dt
	var t: float = event["t"]
	match event["kind"]:
		"argument":
			var a: Dictionary = event["a"]; var b: Dictionary = event["b"]
			if t >= float(event["shove_at"]) and not event.get("shoved", false):
				event["shoved"] = true
				say(a, _line("shove"))
				var push: Vector3 = (b["pos"] - a["pos"]); push.y = 0
				end_scene(a); end_scene(b)
				main.peds.knock_down(b, push.normalized() * 3.0)       # (scatters the people right there)
				incident(b["pos"], "fight")
			if t > float(event["shove_at"]) + 6.0: event = {}
		"mugging":
			var r: Dictionary = event["robber"]; var v: Dictionary = event["victim"]
			if r["state"] in ["down", "injured", "surrender", "fly"] or float(r.get("hp", 1.0)) <= 0.0:
				# caught: the victim gets the bag back and pays you
				say(v, _line("mug_thanks"))
				if main.get("money") and main.money: main.money.earn(int(event["reward"]), "Returned a stolen bag", false)
				if main.rpg: main.rpg.gain_xp(float(event["xp"]))
				if main.hud: main.hud.flash("Got the bag back  +$%d" % int(event["reward"]))
				r.erase("robber"); event = {}
			elif t > 40.0 or (r["pos"] - me).length() > 160.0:
				r.erase("robber"); event = {}                 # he got away
			elif fmod(t, 4.0) < dt: say(r, _line("mug_robber"))
		"preacher":
			if t > 70.0 or event["a"]["state"] != "scene": event = {}
		"dice":
			if t > 60.0: event = {}

# ------------------------------------------------------------------ speech bubbles
func say(p: Dictionary, text: String) -> void:
	if text == "" or not is_instance_valid(p.get("node")): return
	var me: Vector3 = main.player.global_position + main.world_offset
	if (p["pos"] - me).length() > float(D["bubble_m"]): return
	if bubbles.size() >= int(D["max_bubbles"]):
		var old = bubbles.pop_front()
		if is_instance_valid(old[0]): old[0].queue_free()
	for b in bubbles:          # one line per person at a time
		if b[1] == p and is_instance_valid(b[0]): b[0].text = text; b[2] = 3.0; return
	var l := Label3D.new()
	l.text = text; l.billboard = BaseMaterial3D.BILLBOARD_ENABLED; l.no_depth_test = true
	l.font_size = 36; l.pixel_size = 0.0045; l.outline_size = 10
	l.modulate = Color(1, 1, 1); l.outline_modulate = Color(0, 0, 0, 0.85)
	main.world.add_child(l)
	bubbles.append([l, p, 3.0])
	_place(l, p)

func _place(l: Label3D, p: Dictionary) -> void:
	l.global_position = Vector3(p["pos"].x, float(p.get("y", p["pos"].y)) + 2.15, p["pos"].z) - main.world_offset

func _tick_bubbles(dt: float) -> void:
	var keep := []
	for b in bubbles:
		b[2] -= dt
		if b[2] <= 0.0 or not is_instance_valid(b[0]):
			if is_instance_valid(b[0]): b[0].queue_free()
			continue
		_place(b[0], b[1])
		b[0].modulate.a = clampf(b[2] * 2.0, 0.0, 1.0)
		keep.append(b)
	bubbles = keep

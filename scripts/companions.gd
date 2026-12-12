extends Node
## Companions (owner 2026-12-12: "companions", Fallout / Skyrim). One person at a time rolls with you.
## Kinds in source_data/companions.json (generic roles until the owner names real companion characters):
## body, hp, damage, perk-like mods (rpg.mod names while they're with you), lines.
## They follow a few metres behind (run to catch up, warp if they fall far behind), ride along in your car (hidden,
## back out when you get out), fight anyone fighting you (their own punches; no crime for you), go down when hurt and
## get back up after a while (not killed), and talk now and then. Y: wait here / follow. Taking a block from a crew
## gets you the offer of a local who rolls with you (turf.block_taken). Saved as "companions".

var main: Node
var C: Dictionary
var rng := RandomNumberGenerator.new()
var who := ""                  # companion kind id, "" = alone
var node: Node3D = null
var pos := Vector3.ZERO        # world metres
var yaw := 0.0
var waiting := false
var hp := 100.0
var down_t := 0.0
var _hit_t := 0.0
var _talk_t := 30.0
var hits := 0                  # punches landed (tests)
var _bubble: Label3D

func _ready() -> void:
	C = JSON.parse_string(FileAccess.get_file_as_string("res://source_data/companions.json"))
	rng.randomize()
	if main.get("turf") and main.turf and main.turf.has_signal("block_taken"):
		main.turf.block_taken.connect(func(_k, _from):
			if who == "": recruit(C.get("block_offer", "block_muscle")))

func def() -> Dictionary:
	return C["kinds"].get(who, {})

func recruit(id: String) -> bool:
	if not C["kinds"].has(id): return false
	dismiss(false)
	who = id; hp = float(def()["hp"]); down_t = 0.0; waiting = false
	var me: Vector3 = main.player.global_position + main.world_offset
	pos = me + Vector3(1.5, 0, 1.5)
	_spawn()
	if main.hud: main.hud.flash("%s is rolling with you  (Y: wait / follow)" % def()["name"])
	say("join")
	return true

func dismiss(announce := true) -> void:
	if who != "" and announce and main.hud: main.hud.flash("%s heads home" % def()["name"])
	who = ""
	if is_instance_valid(node): node.queue_free()
	node = null

func _spawn() -> void:
	if is_instance_valid(node): node.queue_free()
	var v: String = def().get("variant", "m3")
	node = RigChar.create(v, {}) if RigChar.available(v) else Node3D.new()
	node.name = "Companion"
	main.world.add_child(node)
	_bubble = Label3D.new(); _bubble.billboard = BaseMaterial3D.BILLBOARD_ENABLED; _bubble.no_depth_test = true
	_bubble.font_size = 34; _bubble.pixel_size = 0.0045; _bubble.outline_size = 10; _bubble.position = Vector3(0, 2.15, 0)
	node.add_child(_bubble)

## a passing line ("join", "idle", "fight", "down", "wait", "follow")
func say(kind: String) -> void:
	var ls: Array = def().get("lines", {}).get(kind, [])
	if ls.is_empty() or not is_instance_valid(_bubble): return
	_bubble.text = ls[rng.randi() % ls.size()]
	_bubble.modulate.a = 1.0
	_bubble.set_meta("t", 3.0)

## rpg.mod multiplier while they're with you
func mod(name: String) -> float:
	if who == "" or down_t > 0.0: return 1.0
	return float(def().get("mods", {}).get(name, 1.0))

func toggle_wait() -> void:
	if who == "": return
	waiting = not waiting
	say("wait" if waiting else "follow")
	if main.hud: main.hud.flash("%s %s" % [def()["name"], "waits here" if waiting else "follows you"])

func _unhandled_input(e: InputEvent) -> void:
	if who != "" and e is InputEventKey and e.pressed and not e.echo and e.physical_keycode == KEY_Y and main.input_enabled:
		toggle_wait(); get_viewport().set_input_as_handled()

## someone in a fight with you, nearest to the companion
func _foe():
	var best = null; var bd := 25.0
	for p in main.peds.peds:
		if p["state"] != "fight": continue
		var d: float = (p["pos"] - pos).length()
		if d < bd: bd = d; best = p
	return best

func hurt(amount: float) -> void:
	if who == "" or down_t > 0.0: return
	hp -= amount
	if hp <= 0.0:
		down_t = float(def().get("down_s", 20.0)); say("down")
		if main.hud: main.hud.flash("%s is down" % def()["name"])

func _physics_process(dt: float) -> void:
	if who == "" or main.player == null: return
	if not is_instance_valid(node): _spawn()
	var me: Vector3 = main.player.global_position + main.world_offset
	if is_instance_valid(_bubble) and _bubble.has_meta("t"):
		var bt: float = float(_bubble.get_meta("t")) - dt
		_bubble.set_meta("t", bt); _bubble.modulate.a = clampf(bt * 2.0, 0.0, 1.0)
	# riding along
	if main.current_car != null:
		node.visible = false
		pos = me; return
	if not node.visible:
		node.visible = true
		pos = me + Basis(Vector3.UP, main.player.model.rotation.y) * Vector3(1.6, 0, 0.8)
	var speed := 0.0; var act := 0.0; var act_t := 0.0
	if down_t > 0.0:
		down_t -= dt
		if down_t <= 0.0: hp = float(def()["hp"]) * 0.5; say("follow")
		act = 21.0; act_t = 0.0
	else:
		var foe = _foe() if not waiting or (me - pos).length() < 12.0 else null
		var goal := pos
		if foe != null:
			var to: Vector3 = foe["pos"] - pos; to.y = 0
			var d := to.length()
			yaw = atan2(-to.x, -to.z)
			if d > 1.2: goal = foe["pos"] - to.normalized() * 1.0
			_hit_t -= dt
			if d < 1.5 and _hit_t <= 0.0:
				_hit_t = rng.randf_range(0.7, 1.2)
				_punch(foe, to.normalized())
				act = 1.0; act_t = 0.5
			if rng.randf() < dt * 0.15: say("fight")
			# the foe hits back sometimes
			if d < 1.5 and rng.randf() < dt * 0.5: hurt(rng.randf_range(4.0, 9.0))
		elif not waiting:
			var dist: float = (me - pos).length()
			if dist > 60.0: pos = me - Basis(Vector3.UP, main.player.model.rotation.y) * Vector3(0, 0, -2.5)   # caught up off-screen
			elif dist > 3.0: goal = me + (pos - me).normalized() * 2.2
			_talk_t -= dt
			if _talk_t <= 0.0: _talk_t = rng.randf_range(40.0, 90.0); say("idle")
		var mv: Vector3 = goal - pos; mv.y = 0
		if mv.length() > 0.15:
			var run: bool = mv.length() > 6.0 or foe != null
			speed = minf(mv.length() / dt, 5.5 if run else 1.6)
			pos += mv.normalized() * speed * dt
			if foe == null: yaw = lerp_angle(yaw, atan2(-mv.x, -mv.z), 1.0 - exp(-10.0 * dt))
	pos.y = Terrain.height(Vector3(pos.x, 0, pos.z))
	node.global_transform = Transform3D(Basis(Vector3.UP, yaw), pos - main.world_offset)
	if node is RigChar:
		(node as RigChar).update(dt, speed, true, 0.0)
		(node as RigChar).set_act(act, act_t)

func _punch(p: Dictionary, dir: Vector3) -> void:
	var cb = main.combat
	cb.ped_hp(p)
	var dmg: float = float(def()["damage"]) * rng.randf_range(0.8, 1.2)
	p["hp"] = float(p["hp"]) - dmg; p["react_t"] = 0.3
	hits += 1
	if float(p["hp"]) <= 0.0:
		main.peds.knock_down(p, dir * 5.0)
		cb.kos += 1
	elif p.has("ai"):
		p["ai"]["morale"] = float(p["ai"].get("morale", 1.0)) - dmg / maxf(float(p["hp_max"]), 1.0)

func get_save_data() -> Dictionary:
	return {"who": who, "waiting": waiting, "hp": hp}

func apply_save_data(d: Dictionary) -> void:
	var w: String = d.get("who", "")
	if w != "" and C["kinds"].has(w):
		recruit(w); waiting = bool(d.get("waiting", false)); hp = float(d.get("hp", hp))
	else: dismiss(false)

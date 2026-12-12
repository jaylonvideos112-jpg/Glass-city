extends Node3D
## The opening scene (owner, 2026-12-11: "like the hat guy scene at the beginning of Fallout 4 ... this is where
## you pick your side and starter perks"). New Game starts here instead of a menu screen.
##
##   1. You wake up in a hospital bed after a drive-by. Det. Ray Kowalczyk (in his hat) is at the bedside.
##   2. His questions build your character: your name, where you're from (your side: North / East / South / West
##      Toledo, with its three perks shown before you confirm), what you do for money (Hustler / Bruiser / Shooter,
##      with starting skills), and whether anybody wants you dead (flavour; the drive-by stays a mystery).
##   3. He leaves his card (he becomes a phone contact) and goes.
##   4. You get up and look in the bathroom mirror: body/face, hair colour and clothes colour.
##   5. You walk out of the hospital on your side; normal play starts.
## Lines live in source_data/opening.json (drafts the owner rewrites). The room is built in code, floating high
## above the side's hospital so the city streams in around where you'll walk out.
## Controls: Enter / Space / click to continue; Up/Down + Enter, number keys or a click to answer; type your name.
## Tests drive it with advance(), choose(i) and submit_text(t).

signal advanced
signal chosen(i: int)
signal finished

const RPG = preload("res://scripts/rpg.gd")
const SIDE_KEYS := ["north", "east", "south", "west"]
const CLASS_KEYS := ["hustler", "bruiser", "shooter"]
const MIRROR_BODIES := ["m1", "m2", "m3", "m4", "m5", "m6", "m7", "m8", "m9", "m10", "m11", "m12",
	"f1", "f2", "f3", "f4", "f5", "f6", "f7", "f8", "f9", "f10", "f11", "f12"]     # the 24 lifelike bodies (the old Schoolyard "p1" is gone)
const HAIR := [["Black", Color(0.06, 0.05, 0.04)], ["Dark brown", Color(0.2, 0.12, 0.07)], ["Brown", Color(0.36, 0.22, 0.12)],
	["Blonde", Color(0.75, 0.6, 0.35)], ["Red", Color(0.5, 0.18, 0.08)], ["Grey", Color(0.55, 0.55, 0.55)]]
const CLOTHES := [["As you came in", null], ["Black", Color(0.08, 0.08, 0.09)], ["Grey", Color(0.45, 0.46, 0.48)],
	["Navy", Color(0.1, 0.14, 0.3)], ["Red", Color(0.5, 0.08, 0.08)], ["Olive", Color(0.3, 0.32, 0.18)], ["White", Color(0.85, 0.85, 0.83)]]

var main: Node
var D: Dictionary
var stage := ""                 # "talk", "ask", "text", "mirror", "done"
var choices: Array = []
var sel := 0
var text := ""
var name_text := ""
var side := ""
var cls := ""
var mirror := {"row": 0, "body": 0, "hair": 0, "clothes": 0}
var detective: Node3D
var fast_ride := false          # tests: film the bus ride with short shots
var _ui: CanvasLayer
var _who: Label
var _line: Label
var _list: VBoxContainer
var _card: Label
var _card_bg: ColorRect
var _fade: ColorRect
const ROOM_UP := 500.0

func _ready() -> void:
	D = JSON.parse_string(FileAccess.get_file_as_string("res://source_data/opening.json"))
	process_mode = Node.PROCESS_MODE_ALWAYS
	_build_ui()

## Start the scene (call after adding it under main.world).
func begin() -> void:
	var hv: Vector2 = RPG.SIDES["west"]["hospital"]       # everyone wakes at MediPro (West); the bus takes you home
	var h := Vector3(hv.x, 0, hv.y)
	position = h - main.world_offset + Vector3(0, ROOM_UP, 0)
	main.streamer.load_now(h)
	_build_room()
	main.input_enabled = false
	main.cam_override = true
	main.player.model.visible = false
	main.player.global_position = to_global(Vector3(1.6, 0.1, 1.6))
	main.player.velocity = Vector3.ZERO; main.player.input_dir = Vector2.ZERO
	if main.hud: main.hud.visible = false
	Input.mouse_mode = Input.MOUSE_MODE_VISIBLE
	_bed_view()
	_indoor(true)
	_run.call_deferred()

## Indoors: the sun, the sky's ambient light, fog and bloom are for the street. Turn them down while you're in the
## room (the room's own lamps light it) and put them back when you walk out.
var _saved := {}
func _indoor(on: bool) -> void:
	var env: Environment = main.env
	if on:
		_saved = {"amb": env.ambient_light_energy, "glow": env.glow_intensity, "fog": env.fog_enabled, "exp": env.tonemap_exposure, "suns": []}
		env.ambient_light_energy = 0.08; env.glow_intensity = 0.05; env.fog_enabled = false; env.tonemap_exposure = 0.85
		for n in main.find_children("*", "DirectionalLight3D", true, false):
			if n.visible: _saved["suns"].append(n); n.visible = false
	elif not _saved.is_empty():
		env.ambient_light_energy = _saved["amb"]; env.glow_intensity = _saved["glow"]; env.fog_enabled = _saved["fog"]
		env.tonemap_exposure = _saved["exp"]
		for n in _saved["suns"]:
			if is_instance_valid(n): n.visible = true
		_saved = {}

# ------------------------------------------------------------------ the room
func _box(size: Vector3, pos: Vector3, col: Color, solid := false, emit := 0.0) -> void:
	var mi := MeshInstance3D.new(); var bm := BoxMesh.new(); bm.size = size; mi.mesh = bm; mi.position = pos
	var m := StandardMaterial3D.new(); m.albedo_color = col; m.roughness = 0.8
	if emit > 0.0: m.emission_enabled = true; m.emission = col; m.emission_energy_multiplier = emit
	mi.material_override = m; add_child(mi)
	if solid:
		var sb := StaticBody3D.new(); var cs := CollisionShape3D.new(); var sh := BoxShape3D.new(); sh.size = size
		cs.shape = sh; sb.position = pos; sb.add_child(cs); add_child(sb)

## The room: a photoreal patient room at MediPro Glass City Hospital (West Toledo), modelled in Blender by
## tools/photoreal/hospital_room.py -> assets/models/hospital_room.glb. Markers in the model place the cameras,
## the detective and the lights. Falls back to plain boxes if the model is missing.
var markers := {}
func _build_room() -> void:
	if ResourceLoader.exists("res://assets/models/hospital_room.glb"):
		var room: Node3D = (load("res://assets/models/hospital_room.glb") as PackedScene).instantiate()
		room.name = "HospitalRoom"; add_child(room)
		for n in room.find_children("MK_*", "", true, false): markers[str(n.name)] = n
		_box(Vector3(6, 0.2, 7), Vector3(0, -0.1, 0), Color(0, 0, 0), true)      # walkable floor
		get_child(get_child_count() - 2).visible = false                        # (its mesh stays hidden)
		_room_lights()
	else:
		_build_box_room()
	_place_detective()

func _mk(name: String, fallback: Vector3) -> Vector3:
	return (markers[name] as Node3D).position if markers.has(name) else fallback

## Ceiling LED troffers (soft shadows), daylight through the window, a warm fill from the bedside.
func _room_lights() -> void:
	for k in ["MK_lamp_1", "MK_lamp_2"]:
		var l := SpotLight3D.new(); l.position = _mk(k, Vector3(0, 2.5, 0)); l.rotation.x = -PI / 2
		l.spot_angle = 80.0; l.spot_range = 6.0; l.light_energy = 1.1; l.light_color = Color(1.0, 0.97, 0.92)
		l.shadow_enabled = true; l.light_size = 0.4; add_child(l)
	var w := OmniLight3D.new(); w.position = _mk("MK_window_light", Vector3(2.1, 1.7, -1.5)); w.omni_range = 5.5
	w.light_energy = 0.45; w.light_color = Color(0.82, 0.9, 1.0); add_child(w)
	var f := OmniLight3D.new(); f.position = Vector3(-0.2, 1.5, -1.2); f.omni_range = 3.0; f.light_energy = 0.3
	f.light_color = Color(1.0, 0.92, 0.82); add_child(f)
	var m := OmniLight3D.new(); m.position = _mk("MK_mirror_cam", Vector3(1.4, 1.6, 2.9)) + Vector3(0, 0.6, -0.3)
	m.omni_range = 2.5; m.light_energy = 0.8; add_child(m)

func _build_box_room() -> void:
	var wall := Color(0.52, 0.56, 0.52); var floor_c := Color(0.33, 0.34, 0.31)
	_box(Vector3(6, 0.2, 7), Vector3(0, -0.1, 0), floor_c, true)            # floor
	_box(Vector3(6, 0.2, 7), Vector3(0, 3.0, 0), Color(0.6, 0.6, 0.58))     # ceiling
	_box(Vector3(0.2, 3, 7), Vector3(-3, 1.5, 0), wall, true)
	_box(Vector3(0.2, 3, 7), Vector3(3, 1.5, 0), wall, true)
	_box(Vector3(6, 3, 0.2), Vector3(0, 1.5, -3.5), wall, true)
	_box(Vector3(6, 3, 0.2), Vector3(0, 1.5, 3.5), wall, true)
	_box(Vector3(0.05, 1.4, 1.8), Vector3(2.9, 1.7, -1.0), Color(0.75, 0.85, 1.0), false, 1.2)   # window, daylight
	_box(Vector3(0.08, 1.9, 0.5), Vector3(2.85, 1.55, -2.1), Color(0.35, 0.45, 0.5))           # curtain
	_box(Vector3(1.0, 2.2, 0.08), Vector3(-1.5, 1.1, 3.42), Color(0.45, 0.38, 0.3))            # door
	_box(Vector3(0.6, 0.8, 0.5), Vector3(-0.9, 0.4, -2.9), Color(0.6, 0.62, 0.6))              # bedside table
	_box(Vector3(2.2, 0.03, 0.04), Vector3(-1.9, 2.7, -1.2), Color(0.7, 0.7, 0.7))             # curtain rail
	_box(Vector3(1.0, 0.55, 2.1), Vector3(-1.9, 0.35, -1.2), Color(0.85, 0.87, 0.9))           # bed
	_box(Vector3(0.9, 0.12, 0.45), Vector3(-1.9, 0.7, -2.05), Color(0.95, 0.95, 0.95))         # pillow
	_box(Vector3(0.95, 0.08, 1.3), Vector3(-1.9, 0.66, -0.75), Color(0.55, 0.65, 0.75))        # blanket
	_box(Vector3(0.35, 0.25, 0.1), Vector3(-2.75, 1.5, -2.2), Color(0.1, 0.6, 0.3), false, 1.5) # heart monitor
	_box(Vector3(0.05, 1.9, 0.05), Vector3(-1.2, 0.95, -2.3), Color(0.7, 0.7, 0.72))           # IV pole
	_box(Vector3(1.2, 1.4, 0.04), Vector3(1.6, 1.55, 3.38), Color(0.7, 0.78, 0.82), false, 0.3) # bathroom mirror
	_box(Vector3(0.8, 0.85, 0.5), Vector3(1.6, 0.42, 3.1), Color(0.9, 0.9, 0.9))               # sink
	var l := OmniLight3D.new(); l.position = Vector3(0, 2.7, 0); l.omni_range = 9.0; l.light_energy = 0.9
	l.light_color = Color(1.0, 0.97, 0.9); add_child(l)
	var l2 := OmniLight3D.new(); l2.position = Vector3(1.6, 2.4, 2.4); l2.omni_range = 4.0; l2.light_energy = 0.8; add_child(l2)
	var l3 := OmniLight3D.new(); l3.position = Vector3(2.2, 1.7, -1.0); l3.omni_range = 5.0; l3.light_energy = 0.7
	l3.light_color = Color(0.8, 0.88, 1.0); add_child(l3)
	var l4 := OmniLight3D.new(); l4.position = Vector3(-1.6, 1.6, -1.6); l4.omni_range = 3.5; l4.light_energy = 0.9
	l4.light_color = Color(1.0, 0.93, 0.85); add_child(l4)          # soft light on the detective's face from the bed side

func _place_detective() -> void:
	# Det. Ray Kowalczyk: brown coat and his hat, standing at the bedside
	var v := "m2" if RigChar.available("m2") else "m1"
	if RigChar.available(v):
		detective = RigChar.create(v, {"uniform": Color(0.33, 0.26, 0.18)})
		detective.position = _mk("MK_det_spot", Vector3(-0.5, 0, -0.4))
		add_child(detective)
		face_bed()
		var hat := Node3D.new(); hat.name = "Hat"
		var brim := MeshInstance3D.new(); var bm := CylinderMesh.new(); bm.top_radius = 0.2; bm.bottom_radius = 0.2; bm.height = 0.02; brim.mesh = bm
		var crown := MeshInstance3D.new(); var cm := CylinderMesh.new(); cm.top_radius = 0.1; cm.bottom_radius = 0.12; cm.height = 0.13; crown.mesh = cm; crown.position.y = 0.07
		var hm := StandardMaterial3D.new(); hm.albedo_color = Color(0.18, 0.15, 0.12); hm.roughness = 0.9
		brim.material_override = hm; crown.material_override = hm
		bm.top_radius = 0.17; bm.bottom_radius = 0.17
		hat.add_child(brim); hat.add_child(crown); hat.position = Vector3(0, 1.75, 0)
		detective.add_child(hat)
		_fit_hat.call_deferred()

## Turn the detective to face the bed (RigChar models face -Z at rotation 0).
func face_bed() -> void:
	var to := _mk("MK_cam_bed", Vector3(-1.9, 0, -1.6)) - detective.position; to.y = 0
	detective.rotation.y = atan2(to.x, to.z) + PI

## Sit the hat on top of his head: the head bone's height plus a little, read from the posed skeleton.
func _fit_hat() -> void:
	var rc := detective as RigChar
	if rc == null or rc.skel == null: return
	var hb := rc.skel.find_bone("head")
	if hb < 0: return
	var head_g: Vector3 = rc.skel.global_transform * rc.skel.get_bone_global_pose(hb).origin
	var hat := detective.get_node("Hat") as Node3D
	hat.global_position = head_g + Vector3(0, 0.17, 0)

func _head_of_detective() -> Vector3:
	return to_global(detective.position + Vector3(0, 1.62, 0)) if detective else to_global(Vector3(-0.6, 1.62, -0.6))

func _bed_view() -> void:
	main.camera.global_position = to_global(_mk("MK_cam_bed", Vector3(-1.9, 1.05, -1.9)))
	main.camera.look_at(_head_of_detective(), Vector3.UP)
	main.camera.fov = 66.0

func _mirror_view() -> void:
	var stand := _mk("MK_mirror_stand", Vector3(1.6, 0, 2.2))
	var face := to_global(stand + Vector3(0, 1.55, 0))
	main.camera.global_position = to_global(_mk("MK_mirror_cam", Vector3(1.6, 1.6, 3.25)))
	main.camera.look_at(face, Vector3.UP)
	main.camera.fov = 45.0

# ------------------------------------------------------------------ UI
func _build_ui() -> void:
	_ui = CanvasLayer.new(); _ui.layer = 22; add_child(_ui)
	var root := Control.new(); root.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT); _ui.add_child(root)
	var panel := ColorRect.new(); panel.color = Color(0, 0, 0, 0.72); panel.anchor_top = 1.0; panel.anchor_bottom = 1.0
	panel.anchor_right = 1.0; panel.offset_top = -270; root.add_child(panel)
	_who = _lab(24, Color(1, 0.82, 0.3)); _who.position = Vector2(80, 18); panel.add_child(_who)
	_line = _lab(26, Color(0.95, 0.96, 1.0)); _line.position = Vector2(80, 56); _line.size = Vector2(1400, 80)
	_line.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART; panel.add_child(_line)
	_list = VBoxContainer.new(); _list.position = Vector2(100, 130); _list.add_theme_constant_override("separation", 6); panel.add_child(_list)
	_card_bg = ColorRect.new(); _card_bg.color = Color(0.02, 0.03, 0.05, 0.8); _card_bg.position = Vector2(980, 40)
	_card_bg.size = Vector2(590, 300); _card_bg.visible = false; root.add_child(_card_bg)
	_card = _lab(19, Color(0.92, 0.94, 0.97)); _card.position = Vector2(1000, 60); _card.size = Vector2(550, 280)
	_card.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART; root.add_child(_card)
	_fade = ColorRect.new(); _fade.color = Color(0, 0, 0, 1); _fade.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	_fade.mouse_filter = Control.MOUSE_FILTER_IGNORE; root.add_child(_fade)

func _lab(size: int, col: Color) -> Label:
	var l := Label.new(); l.add_theme_font_override("font", load("res://fonts/Inter-SemiBold.otf"))
	l.add_theme_font_size_override("font_size", size); l.add_theme_color_override("font_color", col)
	l.add_theme_color_override("font_outline_color", Color(0, 0, 0, 0.9)); l.add_theme_constant_override("outline_size", 5)
	return l

func _fill(s: String) -> String:
	return s.replace("{name}", name_text)

func _show(who: String, line: String, opts: Array) -> void:
	_who.text = who; _line.text = _fill(line)
	choices = opts; sel = 0
	_redraw()

func _redraw() -> void:
	for c in _list.get_children(): c.queue_free()
	if stage == "text":
		var t := _lab(24, Color(1, 0.82, 0.3)); t.text = "> " + text + "_   (type, then Enter)"; _list.add_child(t); return
	if stage == "mirror":
		var rows := [["Body", MIRROR_BODIES[mirror["body"]].to_upper()], ["Hair", HAIR[mirror["hair"]][0]], ["Clothes", CLOTHES[mirror["clothes"]][0]], ["Done", ""]]
		for i in rows.size():
			var l := _lab(24, Color(1, 0.82, 0.3) if i == mirror["row"] else Color(0.9, 0.9, 0.9))
			l.text = ("› " if i == mirror["row"] else "   ") + (rows[i][0] + ("  ‹ %s ›" % rows[i][1] if rows[i][1] != "" else ""))
			_list.add_child(l)
		return
	for i in choices.size():
		var l := _lab(24, Color(1, 0.82, 0.3) if i == sel else Color(0.9, 0.9, 0.9))
		l.text = "%d. %s" % [i + 1, choices[i]] if stage == "ask" else choices[i]
		l.mouse_filter = Control.MOUSE_FILTER_STOP
		l.gui_input.connect(func(ev):
			if ev is InputEventMouseButton and ev.pressed and ev.button_index == MOUSE_BUTTON_LEFT:
				if stage == "ask": choose(i)
				else: advance())
		_list.add_child(l)

# ------------------------------------------------------------------ driving the scene (keys, clicks, tests)
func advance() -> void:
	if stage == "talk": advanced.emit()

func choose(i: int) -> void:
	if stage == "ask" and i >= 0 and i < choices.size(): stage = ""; chosen.emit(i)

func submit_text(t: String) -> void:
	if stage == "text": text = t; stage = ""; advanced.emit()

func _input(e: InputEvent) -> void:
	if not (e is InputEventKey and e.pressed and not e.echo): return
	var k: int = e.physical_keycode
	match stage:
		"talk":
			if k in [KEY_ENTER, KEY_KP_ENTER, KEY_SPACE]: advance()
		"ask":
			if k == KEY_UP: sel = (sel - 1 + choices.size()) % choices.size(); _redraw()
			elif k == KEY_DOWN: sel = (sel + 1) % choices.size(); _redraw()
			elif k in [KEY_ENTER, KEY_KP_ENTER, KEY_SPACE]: choose(sel)
			elif k >= KEY_1 and k <= KEY_9: choose(k - KEY_1)
		"text":
			if k in [KEY_ENTER, KEY_KP_ENTER] and text.strip_edges() != "": submit_text(text)
			elif k == KEY_BACKSPACE: text = text.substr(0, text.length() - 1); _redraw()
			elif e.unicode > 31 and text.length() < 24: text += char(e.unicode); _redraw()
		"mirror":
			if k == KEY_UP: mirror["row"] = (mirror["row"] + 3) % 4
			elif k == KEY_DOWN: mirror["row"] = (mirror["row"] + 1) % 4
			elif k == KEY_LEFT: mirror_change(-1)
			elif k == KEY_RIGHT: mirror_change(1)
			elif k in [KEY_ENTER, KEY_KP_ENTER] and mirror["row"] == 3: stage = ""; advanced.emit()
			_redraw()
		_: return
	get_viewport().set_input_as_handled()

func say(who: String, line: String) -> void:
	stage = "talk"; _show(who, line, ["(continue)"])
	await advanced

func ask(who: String, line: String, opts: Array) -> int:
	stage = "ask"; _show(who, line, opts)
	var i: int = await chosen
	return i

func ask_text(who: String, line: String) -> String:
	stage = "text"; text = ""; _show(who, line, [])
	await advanced
	return text.strip_edges()

## Mirror: change the selected row by d and rebuild the player's look.
func mirror_change(d: int) -> void:
	match int(mirror["row"]):
		0: mirror["body"] = (mirror["body"] + d + MIRROR_BODIES.size()) % MIRROR_BODIES.size()
		1: mirror["hair"] = (mirror["hair"] + d + HAIR.size()) % HAIR.size()
		2: mirror["clothes"] = (mirror["clothes"] + d + CLOTHES.size()) % CLOTHES.size()
		_: return
	apply_look()

func apply_look() -> void:
	var ch := {"hair": HAIR[mirror["hair"]][1]}
	var cc = CLOTHES[mirror["clothes"]][1]
	if cc == null: main.player.look_dict.erase("uniform")
	else: ch["uniform"] = cc
	var v: String = MIRROR_BODIES[mirror["body"]]
	if not RigChar.available(v): v = "m1"
	main.player.set_appearance(v, ch)
	main.rpg.appearance = {"variant": v, "hair": mirror["hair"], "clothes": mirror["clothes"]}

func _side_card(s: String) -> String:
	var t := "%s\nPerks:\n" % RPG.SIDES[s]["label"]
	for p in RPG.SIDES[s]["perks"]: t += "  • %s: %s\n" % [RPG.PERKS[p]["label"], RPG.PERKS[p]["text"]]
	return t + "\nThe other three sides are enemy territory."

func _class_card(c: String) -> String:
	var t := "%s - %s\nStarting skills:\n" % [RPG.CLASSES[c]["label"], RPG.CLASSES[c]["blurb"]]
	for k in RPG.CLASSES[c]["skills"]: t += "  • %s +%d\n" % [RPG.skill_label(k), int(RPG.CLASSES[c]["skills"][k])]
	return t

func _fade_to(a: float, s := 0.8) -> void:
	var tw := create_tween(); tw.tween_property(_fade, "color:a", a, s)
	await tw.finished

# ------------------------------------------------------------------ the scene
func _run() -> void:
	await _fade_to(0.0, 1.5)
	var det := "Det. Ray Kowalczyk"
	for l in D["wake"]: await say(l[0], l[1])
	var nt: String = await ask_text(det, D["ask_name"])
	name_text = nt
	if name_text == "": name_text = "Nobody"
	await say(det, D["after_name"])
	while true:
		var opts := []
		for s in SIDE_KEYS: opts.append(D["sides"][s]["answer"])
		var si: int = await ask(det, D["ask_side"], opts)
		side = SIDE_KEYS[si]
		await say(det, D["sides"][side]["reply"])
		_card.text = _side_card(side); _card_bg.visible = true
		var ok: int = await ask(det, D["confirm_side"], [D["confirm_yes"], D["confirm_no"]])
		_card.text = ""; _card_bg.visible = false
		if ok == 0: break
	while true:
		var opts2 := []
		for c in CLASS_KEYS: opts2.append(D["classes"][c]["answer"])
		var ci: int = await ask(det, D["ask_class"], opts2)
		cls = CLASS_KEYS[ci]
		await say(det, D["classes"][cls]["reply"])
		_card.text = _class_card(cls); _card_bg.visible = true
		var ok2: int = await ask(det, "So that's you.", [D["confirm_class_yes"], D["confirm_class_no"]])
		_card.text = ""; _card_bg.visible = false
		if ok2 == 0: break
	var eo := []
	for e in D["enemies"]: eo.append(e[0])
	var ei: int = await ask(det, D["ask_enemies"], eo)
	await say(det, D["enemies"][ei][1])
	# the character exists from here
	main.rpg.create(name_text, cls, side)
	if main.money: main.money.cash = main.rpg.start_cash()
	if main.phone: main.phone.add_contact("Det. Ray Kowalczyk (his card)", "detective")
	for l in D["card"]: await say(l[0], l[1])
	if detective: detective.visible = false
	# the bathroom mirror
	main.player.global_position = to_global(_mk("MK_mirror_stand", Vector3(1.6, 0, 2.2)) + Vector3(0, 0.1, 0))
	main.player.model.visible = true
	main.player.model.rotation.y = PI
	_mirror_view()
	stage = "mirror"; _show("", D["mirror_prompt"], [])
	await advanced
	await _fade_to(1.0, 0.8)
	_leave()

func _leave() -> void:
	_indoor(false)
	if _ui: _ui.visible = false
	# the bus home: one cutscene from the hospital to a stop in your turf (bus_ride.gd)
	var ride = load("res://scripts/bus_ride.gd").new(); ride.main = main
	ride.fast = fast_ride
	main.add_child(ride)
	await ride.play(main.rpg.side)
	main.cam_override = false
	main.input_enabled = true
	if main.hud: main.hud.visible = true; main.hud.flash(D["leave"])
	if main.objective:   # first thread of "your own rise": the detective's card points downtown
		var o: Dictionary = D.get("first_objective", {})
		var at = o.get("at", [186.3, 0.0, -353.5])
		main.objective.set_objective(o.get("text", "Find out who shot you"), o.get("detail", "Det. Kowalczyk, downtown police station"), Vector3(at[0], at[1], at[2]))
	if main.get("quests") and main.quests: main.quests.start("who_shot_you")     # the same thread as a tracked quest (quests.json)
	stage = "done"
	finished.emit()
	queue_free()

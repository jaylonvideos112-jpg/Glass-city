extends Node
## Talking with choices and skill checks (owner 2026-12-12: "talk with choices and speech checks", Fallout / Skyrim).
## Speakers (source_data/dialogues.json) stand in the world near where they belong and are built when you come
## within 120 m; E within 2.5 m talks. The conversation panel shows who's talking, the line and numbered choices
## (1-9 or click; Esc leaves). Skill checks show their odds, e.g. "[Speech 64%]": chance = 50% + (skill - dc) x 1.2%,
## clamped 10-95% (a starting character with 5 in a skill still has ~26% against dc 25); a pass or fail goes to a different node, and either way the skill gets a little use.
## Effects (flags, xp, cash, items, quest stages, companions) are listed in the JSON's _doc. Flags are saved here
## ("dialogue"); quests.gd reads them.

var main: Node
var D: Dictionary
var rng := RandomNumberGenerator.new()
var flags := {}
var used := {}                 # "tree/node/choice index" -> true for once-only choices
var talking := ""              # speaker id while a conversation is open
var node_id := ""
var shown: Array = []          # visible choices this node: [choice dict, index]
var speakers := {}             # id -> Node3D in the world
var last_roll := {}            # last skill check (tests): {skill, chance, pass}
var _ui: CanvasLayer
var _who: Label
var _line: Label
var _list: VBoxContainer
var _t := 0.0

func _ready() -> void:
	D = JSON.parse_string(FileAccess.get_file_as_string("res://source_data/dialogues.json"))
	rng.randomize()
	_build_ui()

func _me() -> Vector3:
	return main.player.global_position + main.world_offset

func _present(sp: Dictionary) -> bool:
	var w: Dictionary = sp.get("when", {})
	if w.has("flag") and not flags.has(w["flag"]): return false
	if w.has("quest") and main.get("quests") and main.quests and main.quests.stage_of(w["quest"]) != w.get("stage", ""): return false
	return true

func _process(dt: float) -> void:
	_t -= dt
	if _t > 0.0 or main.player == null: return
	_t = 0.5
	var me := _me()
	for id in D["speakers"]:
		var sp: Dictionary = D["speakers"][id]
		var at := Vector3(float(sp["at"][0]), 0, float(sp["at"][1]))
		var want: bool = Vector2(at.x - me.x, at.z - me.z).length() < 120.0 and _present(sp)
		if want and not speakers.has(id): _spawn(id, sp)
		elif not want and speakers.has(id) and talking != id:
			if is_instance_valid(speakers[id]): speakers[id].queue_free()
			speakers.erase(id)
	for id in speakers:          # keep them on the ground as the origin moves
		var n = speakers[id]
		if is_instance_valid(n):
			var sp2: Dictionary = D["speakers"][id]
			var x := float(sp2["at"][0]); var z := float(sp2["at"][1])
			n.global_position = Vector3(x, Terrain.height(Vector3(x, 0, z)), z) - main.world_offset

func _spawn(id: String, sp: Dictionary) -> void:
	var look := {}
	for k in sp.get("look", {}):
		var v = sp["look"][k]
		look[k] = Color(v[0], v[1], v[2]) if v is Array else v
	var n: Node3D
	if RigChar.available(sp.get("variant", "m1")):
		n = RigChar.create(sp.get("variant", "m1"), look)
	else:
		n = Node3D.new()
	n.name = "Speaker_" + id
	main.world.add_child(n)
	var x := float(sp["at"][0]); var z := float(sp["at"][1])
	n.global_position = Vector3(x, Terrain.height(Vector3(x, 0, z)), z) - main.world_offset
	n.rotation.y = deg_to_rad(float(sp.get("yaw", 0.0)))
	if sp.get("hat", false): _add_hat(n)
	var tag := Label3D.new(); tag.text = sp["name"]; tag.billboard = BaseMaterial3D.BILLBOARD_ENABLED
	tag.font_size = 30; tag.pixel_size = 0.004; tag.outline_size = 8; tag.position = Vector3(0, 2.25, 0)
	tag.visibility_range_end = 14.0
	n.add_child(tag)
	speakers[id] = n

func _add_hat(n: Node3D) -> void:
	var hat := Node3D.new(); hat.name = "Hat"
	var hm := StandardMaterial3D.new(); hm.albedo_color = Color(0.18, 0.15, 0.12); hm.roughness = 0.9
	var brim := MeshInstance3D.new(); var bm := CylinderMesh.new(); bm.top_radius = 0.17; bm.bottom_radius = 0.17; bm.height = 0.02
	brim.mesh = bm; brim.material_override = hm
	var crown := MeshInstance3D.new(); var cm := CylinderMesh.new(); cm.top_radius = 0.1; cm.bottom_radius = 0.12; cm.height = 0.13
	crown.mesh = cm; crown.position.y = 0.07; crown.material_override = hm
	hat.add_child(brim); hat.add_child(crown); hat.position = Vector3(0, 1.8, 0)
	n.add_child(hat)

## E: talk to whoever's right here. true if a conversation started.
func try_talk() -> bool:
	if talking != "" or main.current_car != null: return false
	var me := _me()
	for id in speakers:
		var n = speakers[id]
		if not is_instance_valid(n): continue
		var p: Vector3 = n.global_position + main.world_offset
		if Vector2(p.x - me.x, p.z - me.z).length() < 2.5:
			start(id); return true
	return false

func start(id: String) -> void:
	talking = id
	main.input_enabled = false
	Input.mouse_mode = Input.MOUSE_MODE_VISIBLE
	_go("start")

func close() -> void:
	talking = ""; node_id = ""
	_ui.visible = false
	main.input_enabled = true
	Input.mouse_mode = Input.MOUSE_MODE_CAPTURED

func _tree() -> Dictionary:
	return D["trees"][D["speakers"][talking]["tree"]]

func _fill(s: String) -> String:
	var nm: String = main.rpg.char_name if main.get("rpg") and main.rpg and main.rpg.char_name != "" else "kid"
	return s.replace("{name}", nm)

func chance(c: Dictionary) -> float:
	var sk: float = float(main.rpg.skill(c["skill"])) if main.get("rpg") and main.rpg else 10.0
	return clampf(0.5 + (sk - float(c["dc"])) * 0.012, 0.1, 0.95)

func _visible(c: Dictionary, key: String) -> bool:
	if c.get("once", false) and used.has(key): return false
	if c.has("need") and not flags.has(c["need"]): return false
	if c.has("not") and flags.has(c["not"]): return false
	if c.has("need_cash") and (not main.get("money") or main.money.cash < int(c["need_cash"])): return false
	if c.has("quest_stage"):
		if not (main.get("quests") and main.quests and main.quests.stage_of(c["quest_stage"][0]) == c["quest_stage"][1]): return false
	return true

func _label_of(c: Dictionary) -> String:
	var t: String = c["text"]
	if c.has("check"):
		var sk: String = c["check"]["skill"]
		var tag := "[%s]" % main.rpg.skill_label(sk) if main.get("rpg") and main.rpg else "[%s]" % sk.capitalize()
		var pct := "[%s %d%%]" % [tag.trim_prefix("[").trim_suffix("]"), roundi(chance(c["check"]) * 100.0)]
		t = (t.replace(tag, pct) if t.begins_with(tag) else pct + " " + t)
	return t

func _go(id: String) -> void:
	if id == "end" or talking == "":
		close(); return
	node_id = id
	var n: Dictionary = _tree()[id]
	shown = []
	var cs: Array = n.get("choices", [])
	for i in cs.size():
		if _visible(cs[i], "%s/%s/%d" % [talking, id, i]): shown.append([cs[i], i])
	if shown.is_empty(): shown.append([{"text": "(Leave)", "to": "end"}, -1])
	_ui.visible = true
	_who.text = n.get("who", D["speakers"][talking]["name"])
	_line.text = _fill(n["line"])
	for c in _list.get_children(): c.queue_free()
	for k in shown.size():
		var l := Label.new(); l.add_theme_font_size_override("font_size", 23)
		var chk: bool = shown[k][0].has("check")
		l.add_theme_color_override("font_color", Color(1.0, 0.82, 0.3) if chk else Color(0.92, 0.93, 0.95))
		l.add_theme_color_override("font_outline_color", Color(0, 0, 0, 0.9)); l.add_theme_constant_override("outline_size", 5)
		l.text = "%d. %s" % [k + 1, _label_of(shown[k][0])]
		l.mouse_filter = Control.MOUSE_FILTER_STOP
		var kk := k
		l.gui_input.connect(func(ev):
			if ev is InputEventMouseButton and ev.pressed and ev.button_index == MOUSE_BUTTON_LEFT: choose(kk))
		_list.add_child(l)

## pick the k-th visible choice (0-based)
func choose(k: int) -> void:
	if talking == "" or k < 0 or k >= shown.size(): return
	var c: Dictionary = shown[k][0]
	if c.get("once", false): used["%s/%s/%d" % [talking, node_id, int(shown[k][1])]] = true
	for fx in c.get("do", []): effect(fx)
	var nxt: String = c.get("to", "end")
	if c.has("check"):
		var ch := chance(c["check"])
		var ok := rng.randf() < ch
		last_roll = {"skill": c["check"]["skill"], "chance": ch, "pass": ok}
		if main.get("rpg") and main.rpg: main.rpg.use(c["check"]["skill"], 2.0 if ok else 1.0)
		if main.get("hud") and main.hud: main.hud.flash(("%s check passed" if ok else "%s check failed") % main.rpg.skill_label(c["check"]["skill"]))
		nxt = c["pass"] if ok else c["fail"]
	_go(nxt)

func effect(fx: Dictionary) -> void:
	if fx.has("flag"): flags[fx["flag"]] = true
	if fx.has("unflag"): flags.erase(fx["unflag"])
	if fx.has("xp") and main.rpg: main.rpg.gain_xp(float(fx["xp"]))
	if fx.has("cash") and main.money: main.money.earn(int(fx["cash"]), "Conversation", false)
	if fx.has("take_cash") and main.money: main.money.spend(int(fx["take_cash"]), "Conversation")
	if fx.has("item") and main.inventory: main.inventory.give(fx["item"][0], int(fx["item"][1]))
	if fx.has("take_item") and main.inventory:
		var it: String = fx["take_item"][0]
		main.inventory.take(main.inventory.cat_of(it), it, int(fx["take_item"][1]))
	if fx.has("quest") and main.get("quests") and main.quests: main.quests.set_stage(fx["quest"][0], fx["quest"][1])
	if fx.has("companion") and main.get("companions") and main.companions: main.companions.recruit(fx["companion"])
	if main.get("quests") and main.quests: main.quests.check()

func _unhandled_input(e: InputEvent) -> void:
	if talking == "" or not (e is InputEventKey and e.pressed and not e.echo): return
	if e.physical_keycode == KEY_ESCAPE: close()
	elif e.physical_keycode >= KEY_1 and e.physical_keycode <= KEY_9: choose(e.physical_keycode - KEY_1)
	get_viewport().set_input_as_handled()

func _build_ui() -> void:
	_ui = CanvasLayer.new(); _ui.layer = 21; _ui.visible = false; add_child(_ui)
	var panel := ColorRect.new(); panel.color = Color(0, 0, 0, 0.74)
	panel.anchor_top = 1.0; panel.anchor_bottom = 1.0; panel.anchor_right = 1.0; panel.offset_top = -280
	_ui.add_child(panel)
	_who = Label.new(); _who.add_theme_font_size_override("font_size", 24); _who.add_theme_color_override("font_color", Color(1, 0.82, 0.3))
	_who.position = Vector2(80, 16); panel.add_child(_who)
	_line = Label.new(); _line.add_theme_font_size_override("font_size", 25); _line.position = Vector2(80, 52)
	_line.size = Vector2(1400, 90); _line.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART; panel.add_child(_line)
	_list = VBoxContainer.new(); _list.position = Vector2(100, 140); _list.add_theme_constant_override("separation", 5)
	panel.add_child(_list)

func get_save_data() -> Dictionary:
	return {"flags": flags.duplicate(), "used": used.duplicate()}

func apply_save_data(d: Dictionary) -> void:
	flags = d.get("flags", {}); used = d.get("used", {})

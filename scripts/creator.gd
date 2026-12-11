extends CanvasLayer
## Character creator (owner, 2026-12-11). New Game opens it from the title screen (menu.gd).
## Pick a name, a class (Hustler / Bruiser / Shooter) and your hometown side (North / East / South / West Toledo);
## the right-hand panel shows what each gives you. Start: the RPG profile is created (rpg.gd), starting cash is
## set (Nest Egg = more), and you wake up in the hospital on your side after a drive-by, with Det. Ray Kowalczyk
## waiting (the story's opening; the scene itself comes later).
## Appearance (face, body, hair, tattoos) is the next step: it will use the GC character builder's sliders.
##
## Keys: Up/Down move between rows, Left/Right change the choice, type for the name, Enter starts. Mouse works too.

signal done

var main: Node
var rows := ["name", "class", "side", "start"]
var sel := 0
var cls_i := 0
var side_i := 0
var name_text := ""
var _root: Control
var _list: VBoxContainer
var _detail: Label

const CLASS_KEYS := ["hustler", "bruiser", "shooter"]
const SIDE_KEYS := ["north", "east", "south", "west"]

func _ready() -> void:
	layer = 25
	process_mode = Node.PROCESS_MODE_ALWAYS
	_root = Control.new(); _root.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT); add_child(_root)
	var shade := ColorRect.new(); shade.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	shade.color = Color(0.02, 0.03, 0.05, 0.82); _root.add_child(shade)
	var title := _label("WHO ARE YOU?", 64, "res://fonts/InterDisplay-Black.otf"); title.position = Vector2(90, 60)
	_root.add_child(title)
	_list = VBoxContainer.new(); _list.position = Vector2(96, 190); _list.add_theme_constant_override("separation", 18)
	_root.add_child(_list)
	_detail = _label("", 20, "res://fonts/Inter-SemiBold.otf"); _detail.position = Vector2(760, 190)
	_detail.size = Vector2(760, 600); _detail.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	_root.add_child(_detail)
	if main: main.input_enabled = false
	Input.mouse_mode = Input.MOUSE_MODE_VISIBLE
	_build()

func _label(t: String, size: int, font: String) -> Label:
	var l := Label.new(); l.text = t
	l.add_theme_font_override("font", load(font)); l.add_theme_font_size_override("font_size", size)
	l.add_theme_color_override("font_color", Color(0.94, 0.96, 1.0))
	l.add_theme_color_override("font_outline_color", Color(0, 0, 0, 0.8)); l.add_theme_constant_override("outline_size", 5)
	return l

func _row_text(r: String) -> String:
	match r:
		"name": return "Name:  %s%s" % [name_text, "_" if rows[sel] == "name" else ""]
		"class": return "Class:  ‹ %s ›" % RPG.CLASSES[CLASS_KEYS[cls_i]]["label"]
		"side": return "From:  ‹ %s ›" % RPG.SIDES[SIDE_KEYS[side_i]]["label"]
		"start": return "Start"
	return r

const RPG = preload("res://scripts/rpg.gd")

func _build() -> void:
	for c in _list.get_children(): c.queue_free()
	for i in rows.size():
		var l := _label(_row_text(rows[i]), 34, "res://fonts/Inter-Bold.otf")
		if i == sel: l.add_theme_color_override("font_color", Color(1, 0.82, 0.3))
		l.mouse_filter = Control.MOUSE_FILTER_STOP
		l.gui_input.connect(func(ev):
			if ev is InputEventMouseButton and ev.pressed:
				sel = i
				if ev.button_index == MOUSE_BUTTON_LEFT: _change(1)
				elif ev.button_index == MOUSE_BUTTON_RIGHT: _change(-1)
				_build())
		_list.add_child(l)
	_detail.text = detail_text()

## The right-hand panel: class blurb and starting skills, side perks, and where you start.
func detail_text() -> String:
	var c: Dictionary = RPG.CLASSES[CLASS_KEYS[cls_i]]
	var s: Dictionary = RPG.SIDES[SIDE_KEYS[side_i]]
	var t := "%s - %s\nStarting skills: " % [c["label"], c["blurb"]]
	var parts := []
	for k in c["skills"]: parts.append("%s +%d" % [RPG.skill_label(k), int(c["skills"][k])])
	t += ", ".join(parts) + "\n\n%s perks:\n" % s["label"]
	for p in s["perks"]: t += "  • %s: %s\n" % [RPG.PERKS[p]["label"], RPG.PERKS[p]["text"]]
	t += "\nThe other three sides are enemy territory.\nYou start in the hospital on your side after a drive-by. Nobody knows who did it."
	return t

func _change(d: int) -> void:
	match rows[sel]:
		"class": cls_i = (cls_i + d + CLASS_KEYS.size()) % CLASS_KEYS.size()
		"side": side_i = (side_i + d + SIDE_KEYS.size()) % SIDE_KEYS.size()
		"start": if d > 0: start()

func _input(e: InputEvent) -> void:
	if not (e is InputEventKey and e.pressed): return
	var k: int = e.physical_keycode
	if k == KEY_UP: sel = (sel - 1 + rows.size()) % rows.size()
	elif k == KEY_DOWN or k == KEY_TAB: sel = (sel + 1) % rows.size()
	elif k == KEY_LEFT: _change(-1)
	elif k == KEY_RIGHT: _change(1)
	elif k == KEY_ENTER or k == KEY_KP_ENTER:
		if rows[sel] == "start" or rows[sel] == "name": start(); get_viewport().set_input_as_handled(); return
		_change(1)
	elif rows[sel] == "name":
		if k == KEY_BACKSPACE: name_text = name_text.substr(0, name_text.length() - 1)
		elif e.unicode > 31 and name_text.length() < 24: name_text += char(e.unicode)
	get_viewport().set_input_as_handled()
	_build()

## Create the character and drop them into the world. Also callable directly (tests).
func start() -> void:
	var c: String = CLASS_KEYS[cls_i]; var s: String = SIDE_KEYS[side_i]
	if main == null: return
	main.rpg.create(name_text, c, s)
	if main.money: main.money.cash = main.rpg.start_cash()
	main.spawn_at(main.rpg.start_point())
	main.input_enabled = true
	if main.hud: main.hud.flash("You wake up in the hospital. Someone shot at you last night. A detective is waiting.")
	done.emit()
	queue_free()

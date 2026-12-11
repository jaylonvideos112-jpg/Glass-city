extends CanvasLayer
## Character sheet (L; K is the car dealership catalogue): name, class, side, level and XP, your side's perks, and all 16 skills by group.
## With unspent level-up points, Up/Down picks a skill and Enter (or a click) puts a point into it. L or Esc closes.

var main: Node
var open := false
var sel := 0
var _root: Control
var _text: RichTextLabel
const RPG = preload("res://scripts/rpg.gd")

func _ready() -> void:
	layer = 18
	_root = Control.new(); _root.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT); add_child(_root)
	var bg := ColorRect.new(); bg.color = Color(0.02, 0.03, 0.05, 0.86); bg.position = Vector2(60, 50); bg.size = Vector2(980, 800)
	_root.add_child(bg)
	_text = RichTextLabel.new(); _text.bbcode_enabled = true; _text.position = Vector2(90, 70); _text.size = Vector2(930, 770)
	_text.add_theme_font_override("normal_font", load("res://fonts/Inter-SemiBold.otf"))
	_text.add_theme_font_override("bold_font", load("res://fonts/Inter-Bold.otf"))
	_text.add_theme_font_size_override("normal_font_size", 19); _text.add_theme_font_size_override("bold_font_size", 22)
	_text.mouse_filter = Control.MOUSE_FILTER_PASS
	_root.add_child(_text)
	_root.visible = false

func skill_list() -> Array:
	var out := []
	for g in RPG.GROUPS: out.append_array(RPG.GROUPS[g])
	return out

func toggle() -> void:
	open = not open
	_root.visible = open
	if main: main.input_enabled = not open
	if open: refresh()

func refresh() -> void:
	var r = main.rpg
	var t := "[b]%s[/b]\n" % r.summary()
	t += "XP %d / %d" % [int(r.xp), int(r.level_cost(r.level))]
	if r.skill_points > 0: t += "    [color=#ffd24d]%d skill points: Up/Down then Enter[/color]" % r.skill_points
	t += "\n\n[b]Perks[/b]\n"
	for p in r.perks: t += "  %s: %s\n" % [RPG.PERKS[p]["label"], RPG.PERKS[p]["text"]]
	var i := 0
	for g in RPG.GROUPS:
		t += "\n[b]%s[/b]\n" % g.capitalize()
		for s in RPG.GROUPS[g]:
			var line := "  %-14s %3d   %s" % [RPG.skill_label(s), r.skill(s), _bar(float(r.skill_xp[s]) / r.skill_cost(r.skill(s)))]
			t += ("[color=#ffd24d]› %s[/color]\n" % line.strip_edges()) if (r.skill_points > 0 and i == sel) else line + "\n"
			i += 1
	_text.text = t

func _bar(f: float) -> String:
	var n := int(clampf(f, 0.0, 1.0) * 10.0)
	return "■".repeat(n) + "□".repeat(10 - n)

func _unhandled_input(e: InputEvent) -> void:
	if not (e is InputEventKey and e.pressed and not e.echo): return
	if main == null or main.rpg == null or not main.rpg.created: return
	var k: int = e.physical_keycode
	if k == KEY_L or (open and k == KEY_ESCAPE):
		toggle(); get_viewport().set_input_as_handled(); return
	if not open: return
	var n := skill_list().size()
	if k == KEY_UP: sel = (sel - 1 + n) % n
	elif k == KEY_DOWN: sel = (sel + 1) % n
	elif k == KEY_ENTER or k == KEY_KP_ENTER: main.rpg.spend_point(skill_list()[sel])
	get_viewport().set_input_as_handled()
	refresh()

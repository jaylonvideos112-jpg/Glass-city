extends Node
## Categorized inventory (Bible section 3): weapons, food, misc, valuables, ammo, parts (crafting), junk.
## CARRY WEIGHT (owner 2026-12-12, Fallout / Skyrim): every item has a weight (source_data/items.json; guns from
## weapons.gd count by "weapon_weight", reserve ammo too). Capacity = base + Strength skill x per_strength_kg.
## Over capacity you walk at 60% and can't sprint; over 130% you crawl at 30%. I opens the list (weight shown);
## a number eats a food item; Shift+D drops all junk; M switches to crafting (crafting.gd). Saved as section "inventory".

var main: Node
const CATS := ["weapons", "food", "misc", "valuables", "ammo", "parts", "junk"]
var items := {"weapons": {}, "food": {}, "misc": {}, "valuables": {}, "ammo": {}, "parts": {}, "junk": {}}   # category -> {item: count}
var I: Dictionary = {}        # items.json
var _over := 0                # 0 fine, 1 slow, 2 crawl (to flash once on change)
var fish_log := {}            # species -> biggest kg caught (collecting)
var open := false
var _label: Label
var _food_order: Array = []

func _ready() -> void:
	I = JSON.parse_string(FileAccess.get_file_as_string("res://source_data/items.json"))
	if main.get("hud") and main.hud: _label = main.hud.overlay_label()

func add(cat: String, item: String, n := 1) -> void:
	if not items.has(cat): items[cat] = {}
	items[cat][item] = int(items[cat].get(item, 0)) + n

## add by item name, category from items.json
func give(item: String, n := 1) -> void:
	add(cat_of(item), item, n)

func cat_of(item: String) -> String:
	return I["items"].get(item, {}).get("cat", "misc")

func take(cat: String, item: String, n := 1) -> bool:
	if int(items.get(cat, {}).get(item, 0)) < n: return false
	items[cat][item] = int(items[cat][item]) - n
	if items[cat][item] <= 0: items[cat].erase(item)
	return true

func count(cat: String, item: String) -> int:
	return int(items.get(cat, {}).get(item, 0))

# ------------------------------------------------------------------ carry weight
func weight() -> float:
	var w := 0.0
	for cat in items:
		for it in items[cat]:
			w += float(I["items"].get(it, {}).get("weight", 0.5)) * int(items[cat][it])
	var wp = main.get("weapons")
	if wp:
		var ww: Dictionary = I["weapon_weight"]
		for g in wp.owned:
			if g != "fists" and wp.owned[g]: w += float(ww.get(g, ww["_default"]))
		for a in wp.ammo: w += int(wp.ammo[a]) * (0.02 if String(a).contains("rifle") else 0.012)
	if main.get("crafting") and main.crafting: w += main.crafting.gear_weight()
	return w

func capacity() -> float:
	var c: Dictionary = I["carry"]
	var st: float = float(main.rpg.skill("strength")) if main.get("rpg") and main.rpg else 15.0
	return float(c["base_kg"]) + st * float(c["per_strength_kg"])

## 0 = fine, 1 = overloaded (slow, no sprint), 2 = crawling
func load_level() -> int:
	var r := weight() / maxf(capacity(), 1.0)
	return 2 if r > float(I["carry"]["crawl_over"]) else (1 if r > float(I["carry"]["slow_over"]) else 0)

func speed_mult() -> float:
	match load_level():
		1: return float(I["carry"]["slow_mult"])
		2: return float(I["carry"]["crawl_mult"])
	return 1.0

var _chk := 0.0
func _process(dt: float) -> void:
	_chk -= dt
	if _chk > 0.0 or main.player == null: return
	_chk = 0.5
	var lv := load_level()
	if "carry_mult" in main.player: main.player.carry_mult = speed_mult()
	if lv != _over and main.get("hud") and main.hud:
		main.hud.flash(["Load is fine again", "Overloaded - too heavy to run (I to drop junk)", "Way too heavy - you can barely move"][lv])
	_over = lv

func value_of(item: String) -> float:
	return float(I["items"].get(item, {}).get("value", 0.0))

func drop_junk() -> int:
	var n := 0
	for it in items["junk"].keys(): n += int(items["junk"][it])
	items["junk"].clear()
	return n

## food items and what eating them does (needs.gd food kinds)
const FOOD_KIND := {"Snack": "snack", "Fish fillet": "fish_meal", "Groceries (1 meal)": "home_meal"}

func eat_item(item: String) -> bool:
	var kind: String = FOOD_KIND.get(item, "")
	if kind == "" or not take("food", item): return false
	main.needs.eat(kind)
	main.hud.flash("Ate %s" % item.to_lower())
	return true

var crafting_view := false
func refresh() -> void:
	if _label == null: return
	_label.visible = open
	if not open: return
	if crafting_view and main.get("crafting") and main.crafting:
		_label.text = "\n".join(main.crafting.lines() + ["Carrying %.1f / %.0f kg" % [weight(), capacity()]])
		return
	var lines := ["INVENTORY  ·  I = close  ·  number = eat  ·  Shift+D = drop all junk",
		"Carrying %.1f / %.0f kg%s" % [weight(), capacity(), ["", "  OVERLOADED", "  WAY TOO HEAVY"][load_level()]]]
	_food_order = []
	for cat in CATS:
		if items.get(cat, {}).is_empty() and not (cat in ["food", "misc", "weapons"]): continue
		lines.append(cat.capitalize() + ":")
		if items[cat].is_empty(): lines.append("   (empty)")
		for it in items[cat]:
			if cat == "food" and FOOD_KIND.has(it):
				_food_order.append(it)
				lines.append("   %d. %s x%d" % [_food_order.size(), it, items[cat][it]])
			else: lines.append("   %s x%d" % [it, items[cat][it]])
	if not fish_log.is_empty():
		lines.append("Fish caught (best): " + ", ".join(fish_log.keys().map(func(k): return "%s %.1f kg" % [k, fish_log[k]])))
	lines.append(main.needs.status() if main.needs else "")
	_label.text = "\n".join(lines)

func _unhandled_input(e: InputEvent) -> void:
	if not (e is InputEventKey and e.pressed and not e.echo): return
	if e.physical_keycode == KEY_I:
		open = not open; crafting_view = false; refresh(); get_viewport().set_input_as_handled()
	elif e.physical_keycode == KEY_M and (main.current_car == null or open):
		if open and crafting_view: open = false; crafting_view = false
		else: open = true; crafting_view = true
		refresh(); get_viewport().set_input_as_handled()
	elif open and crafting_view and e.physical_keycode >= KEY_0 and e.physical_keycode <= KEY_9:
		var n: int = 9 if e.physical_keycode == KEY_0 else e.physical_keycode - KEY_1
		main.crafting.pick(n); refresh(); get_viewport().set_input_as_handled()
	elif open and e.physical_keycode == KEY_D and e.shift_pressed:
		var n := drop_junk()
		main.hud.flash("Dropped %d junk" % n); refresh(); get_viewport().set_input_as_handled()
	elif open and e.physical_keycode >= KEY_1 and e.physical_keycode <= KEY_9:
		var n: int = e.physical_keycode - KEY_1
		if n < _food_order.size(): eat_item(_food_order[n])
		refresh(); get_viewport().set_input_as_handled()

func get_save_data() -> Dictionary:
	return {"items": items, "fish_log": fish_log}

func apply_save_data(d: Dictionary) -> void:
	var it: Dictionary = d.get("items", {})
	for cat in CATS: items[cat] = it.get(cat, {})
	fish_log = d.get("fish_log", {})

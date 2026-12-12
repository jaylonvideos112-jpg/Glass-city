extends Node
## Looting (owner 2026-12-12: "loot and carry weight" like Fallout / Skyrim). E searches what's at your feet:
##   people you knocked down or out (down / injured / hands up): pockets roll the "body" table; crew fighters roll
##     "crew", cops "cop". Once per person. Going through someone's pockets in view of others is a crime
##     (police "theft") if anyone's within 20 m.
##   trash cans (the street furniture's metal cans): the "trash" table, once per can per game day.
## Cash goes straight into your pocket; items into the inventory (they weigh something: inventory.gd).
## Tables and items: source_data/items.json. A line on the HUD says what you found.

var main: Node
var I: Dictionary
var rng := RandomNumberGenerator.new()
var searched_cans := {}        # "x,z" (rounded) -> game day searched
var found_log: Array = []      # last finds (tests / HUD)

func _ready() -> void:
	I = JSON.parse_string(FileAccess.get_file_as_string("res://source_data/items.json"))
	rng.randomize()

func _me() -> Vector3:
	return main.player.global_position + main.world_offset

## the nearest searchable thing: ["body", ped] or ["trash", world pos] or []
func nearest() -> Array:
	var me := _me()
	var best := []; var bd := 1.9
	if main.get("peds") and main.peds:
		for p in main.peds.peds:
			if not (p["state"] in ["down", "injured", "surrender"]) or p.get("looted", false): continue
			var d: float = Vector2(p["pos"].x - me.x, p["pos"].z - me.z).length()
			if d < bd: bd = d; best = ["body", p]
	if best.is_empty():
		bd = 1.6
		for mmi in get_tree().root.find_children("furniture_trash", "MultiMeshInstance3D", true, false):
			if not mmi.is_visible_in_tree(): continue
			var mm: MultiMesh = mmi.multimesh
			for i in mm.instance_count:
				var w: Vector3 = mmi.global_transform * mm.get_instance_transform(i).origin + main.world_offset
				var d := Vector2(w.x - me.x, w.z - me.z).length()
				if d < bd and absf(w.y - me.y) < 2.0: bd = d; best = ["trash", w]
	return best

func _day() -> int:
	return int(main.tod.total_hours / 24.0) if main.get("tod") and main.tod else 0

func _can_key(w: Vector3) -> String:
	return "%d,%d" % [roundi(w.x), roundi(w.z)]

## E: search what's here. Returns true if something was searched (so E does nothing else).
func try_search() -> bool:
	if main.current_car != null: return false
	var n := nearest()
	if n.is_empty(): return false
	if n[0] == "body":
		var p: Dictionary = n[1]
		var table := "cop" if p.get("cop", false) else ("crew" if p.has("crew") or p.get("fighter", false) else "body")
		p["looted"] = true
		_give(roll(table), "Searched their pockets")
		_witnessed(p["pos"])
	else:
		var key := _can_key(n[1])
		if int(searched_cans.get(key, -1)) == _day():
			if main.hud: main.hud.flash("Already went through this one today")
			return true
		searched_cans[key] = _day()
		_give(roll("trash"), "Went through the trash")
	return true

## roll a loot table: {"cash": int, "items": {name: n}}
func roll(table: String) -> Dictionary:
	var T: Dictionary = I["loot"][table]
	var out := {"cash": rng.randi_range(int(T["cash"][0]), int(T["cash"][1])), "items": {}}
	var tab: Array = T["table"]
	for r in int(T["rolls"]):
		for e in tab:
			if rng.randf() < float(e[1]) / float(T["rolls"]):
				out["items"][e[0]] = int(out["items"].get(e[0], 0)) + rng.randi_range(int(e[2]), int(e[3]))
	return out

func _give(got: Dictionary, what: String) -> void:
	var parts := []
	if int(got["cash"]) > 0:
		if main.get("money") and main.money: main.money.earn(int(got["cash"]), what, false)
		parts.append("$%d" % int(got["cash"]))
	for it in got["items"]:
		var n: int = got["items"][it]
		if I["items"].get(it, {}).get("cat", "") == "ammo" and main.get("weapons") and main.weapons:
			var kind := "pistol" if it.begins_with("Pistol") else "rifle"
			main.weapons.ammo[kind] = int(main.weapons.ammo.get(kind, 0)) + n     # rounds go to the gun's reserve
		elif main.get("inventory") and main.inventory: main.inventory.give(it, n)
		parts.append(it if n == 1 else "%s x%d" % [it, n])
	found_log = parts
	if main.hud: main.hud.flash(what + ": " + (", ".join(parts) if not parts.is_empty() else "nothing"))

func _witnessed(at: Vector3) -> void:
	if not (main.get("police") and main.police and main.get("peds") and main.peds): return
	for o in main.peds.peds:
		if o["state"] in ["walk", "wait", "cross", "scene"] and (o["pos"] - at).length() < 20.0:
			if main.police.has_method("report"): main.police.report("theft", at)
			return

func get_save_data() -> Dictionary:
	return {"cans": searched_cans}

func apply_save_data(d: Dictionary) -> void:
	searched_cans = d.get("cans", {})

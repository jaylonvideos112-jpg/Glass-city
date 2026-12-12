extends Node
## Crafting and upgrades (owner 2026-12-12, Fallout / Skyrim: "crafting and upgrades for guns, cars and gear").
## Recipes in source_data/crafting.json use the parts you loot (loot.gd: trash cans, pockets). Some work anywhere
## (bandages, a shiv, wraps); "bench" recipes only at your own place (within bench_m of the home you rent or own).
## What a recipe makes:
##   item        into the inventory
##   weapon      given if you don't own it yet (a shiv = the knife)
##   weapon_mod  a crafted upgrade on a weapon you own; fx multiply like gun-store attachments (weapons.gd
##               mods_for reads crafted mods too; melee dmg in combat.gd)
##   gear        worn kit; its fx multiply rpg.mod(...) numbers (damage_taken, melee_damage, sprint); it weighs
##               something (inventory weight)
##   car_mod     one level (max 3) of the auto shops' engine / brakes / suspension on the car you're in or next to
## UI: M opens the crafting list (in the inventory panel), a number makes it (0 = the 10th). Saved as "crafting".

var main: Node
var R: Dictionary
var weapon_mods := {}     # weapon id -> {mod id: fx}
var gear := {}            # gear id -> {"fx": {}, "weight": kg}
var open := false
var _order: Array = []
var made := 0

func _ready() -> void:
	R = JSON.parse_string(FileAccess.get_file_as_string("res://source_data/crafting.json"))

func at_bench() -> bool:
	var H = main.get("homes")
	if H == null or H.home.is_empty(): return false
	var l: Dictionary = H.listing(int(H.home["id"]))
	if l.is_empty(): return false
	var me: Vector3 = main.player.global_position + main.world_offset
	return Vector2(float(l["x"]) - me.x, float(l["z"]) - me.z).length() < float(R["bench_m"])

func _near_car():
	if main.current_car != null: return main.current_car
	var best = null; var bd := 6.0
	for c in main.cars:
		if not is_instance_valid(c): continue
		var d: float = (c.global_position - main.player.global_position).length()
		if d < bd: bd = d; best = c
	return best

## "" if it can be made now, otherwise why not
func why_not(id: String) -> String:
	var r: Dictionary = R["recipes"][id]
	var inv = main.inventory
	if r.get("bench", false) and not at_bench(): return "needs your workbench (at home)"
	if r.has("skill") and main.rpg and main.rpg.skill(r["skill"][0]) < int(r["skill"][1]):
		return "needs %s %d" % [main.rpg.skill_label(r["skill"][0]), int(r["skill"][1])]
	if r.has("requires_weapon") and not main.weapons.owned.get(r["requires_weapon"], false): return "needs a " + str(r["requires_weapon"])
	var mk: Dictionary = r["makes"]
	if mk.has("weapon_mod") and weapon_mods.get(mk["weapon_mod"], {}).has(mk["mod"]): return "already done"
	if mk.has("gear") and gear.has(mk["gear"]): return "already have it"
	if mk.has("weapon") and main.weapons.owned.get(mk["weapon"], false): return "already have one"
	if mk.has("car_mod"):
		var c = _near_car()
		if c == null: return "needs a car right here"
		if int(c.upgrades.get(mk["car_mod"], 0)) >= 3: return "car already at level 3"
	for it in r["needs"]:
		var have: int = inv.count(inv.cat_of(it), it)
		if have < int(r["needs"][it]): return "needs %s x%d (have %d)" % [it, int(r["needs"][it]), have]
	return ""

func craft(id: String) -> bool:
	var w := why_not(id)
	if w != "":
		if main.hud: main.hud.flash("Can't make that: " + w)
		return false
	var r: Dictionary = R["recipes"][id]
	var inv = main.inventory
	for it in r["needs"]: inv.take(inv.cat_of(it), it, int(r["needs"][it]))
	var mk: Dictionary = r["makes"]
	if mk.has("item"): inv.give(mk["item"])
	elif mk.has("weapon"): main.weapons.owned[mk["weapon"]] = true
	elif mk.has("weapon_mod"):
		if not weapon_mods.has(mk["weapon_mod"]): weapon_mods[mk["weapon_mod"]] = {}
		weapon_mods[mk["weapon_mod"]][mk["mod"]] = mk["fx"]
	elif mk.has("gear"): gear[mk["gear"]] = {"fx": mk["fx"], "weight": float(mk.get("weight", 0.0)), "name": r["name"]}
	elif mk.has("car_mod"):
		var c = _near_car()
		c.upgrades[mk["car_mod"]] = int(c.upgrades.get(mk["car_mod"], 0)) + 1
		c.apply_spec()
	made += 1
	if main.rpg: main.rpg.gain_xp(10.0)
	if main.hud: main.hud.flash("Made: " + r["name"])
	return true

## crafted weapon upgrades (weapons.gd mods_for multiplies these in)
func mods_for(id: String) -> Dictionary:
	var out := {}
	for m in weapon_mods.get(id, {}):
		var fx: Dictionary = weapon_mods[id][m]
		for k in fx: out[k] = float(out.get(k, 1.0)) * float(fx[k])
	return out

## worn gear multiplies rpg.mod(name)
func gear_mod(name: String) -> float:
	var m := 1.0
	for g in gear:
		if gear[g]["fx"].has(name): m *= float(gear[g]["fx"][name])
	return m

func gear_weight() -> float:
	var w := 0.0
	for g in gear: w += float(gear[g].get("weight", 0.0))
	return w

func lines() -> Array:
	_order = []
	var out := ["CRAFTING  ·  number = make (0 = 10th)  ·  M = close" + ("  ·  at your workbench" if at_bench() else "")]
	for id in R["recipes"]:
		var r: Dictionary = R["recipes"][id]
		_order.append(id)
		var need := []
		for it in r["needs"]: need.append("%s x%d" % [it, int(r["needs"][it])])
		var w := why_not(id)
		out.append("   %d. %s  [%s]%s" % [_order.size(), r["name"], ", ".join(need), ("  - " + w) if w != "" else "  - ready"])
	return out

func pick(n: int) -> void:
	if n >= 0 and n < _order.size(): craft(_order[n])

func get_save_data() -> Dictionary:
	return {"weapon_mods": weapon_mods.duplicate(true), "gear": gear.duplicate(true)}

func apply_save_data(d: Dictionary) -> void:
	weapon_mods = d.get("weapon_mods", {}); gear = d.get("gear", {})

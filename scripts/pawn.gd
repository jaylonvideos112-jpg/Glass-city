extends Node
## Pawn shop (owner 2026-12-12): "Cash Now Regret Later" at a real pawn shop spot downtown. Its sign stands on the curb
## when you're within 260 m; E at the sign sells every valuable and every junk item worth anything, at the items.json
## value x the offer (55% + 0.3% per Bartering point, max 85%). Bartering gets a little use per sale.
## Data: source_data/pawn_shops.json.

const Signs := preload("res://scripts/signs.gd")
var main: Node
var P: Dictionary
var _signs := {}
var _t := 0.0
var sold_total := 0

func _ready() -> void:
	P = JSON.parse_string(FileAccess.get_file_as_string("res://source_data/pawn_shops.json"))

func offer() -> float:
	var b: float = float(main.rpg.skill("bartering")) if main.get("rpg") and main.rpg else 10.0
	return minf(0.85, 0.55 + 0.003 * b)

func _process(dt: float) -> void:
	_t -= dt
	if _t > 0.0 or main.player == null or main.get("jobs") == null or main.jobs == null: return
	_t = 1.0
	var f: Vector3 = main.focus_world()
	for i in P["shops"].size():
		var s: Dictionary = P["shops"][i]
		var near: bool = Vector2(float(s["x"]) - f.x, float(s["z"]) - f.z).length() < 260.0
		if near and not _signs.has(i):
			var c: Dictionary = main.jobs._curb(Vector3(float(s["x"]), 0, float(s["z"])))
			if c.is_empty(): continue
			var sg: Node3D = Signs.make("PAWN", s["name"], "We buy anything · E to sell", Color(0.85, 0.65, 0.1), 2.6)
			main.world.add_child(sg)
			var y: float = main.services._ground_y(c["pos"]) if main.services else 0.0
			sg.global_position = Vector3(c["pos"].x, y, c["pos"].z) - main.world_offset
			sg.look_at(sg.global_position - c["face"], Vector3.UP)
			_signs[i] = sg
		elif not near and _signs.has(i):
			_signs[i].queue_free(); _signs.erase(i)

func near_shop() -> bool:
	for i in _signs:
		var n: Node3D = _signs[i]
		if is_instance_valid(n) and n.global_position.distance_to(main.player.global_position) < 3.0: return true
	return false

## sell valuables and junk; returns the cash paid (0 if there was nothing)
func sell_all() -> int:
	var inv = main.inventory
	var total := 0.0; var n := 0
	for cat in ["valuables", "junk"]:
		for it in inv.items[cat].keys():
			var v: float = inv.value_of(it)
			if v <= 0.0: continue
			var k: int = int(inv.items[cat][it])
			total += v * k * offer(); n += k
			inv.items[cat].erase(it)
	var paid := int(round(total))
	if n == 0:
		if main.hud: main.hud.flash("Nothing they'd buy")
		return 0
	if paid > 0 and main.money: main.money.earn(paid, "Pawn shop", false)
	if main.rpg: main.rpg.use("bartering", 1.0 + n * 0.1)
	sold_total += paid
	if main.hud: main.hud.flash("Sold %d things for $%d (%d%% of value)" % [n, paid, roundi(offer() * 100.0)])
	return paid

func try_key() -> bool:
	if main.current_car != null or not near_shop(): return false
	sell_all()
	return true

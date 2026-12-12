extends Node
## Quests (owner 2026-12-12, Fallout / Skyrim systems). source_data/quests.json: each quest is a list of stages; the
## current stage of the tracked quest drives the HUD objective (objective.gd: text, detail, compass marker). A stage
## ends when its condition holds (a dialogue flag, reaching a spot, having an item); the last stage pays its reward.
## Clue spots ("clues") are searched with E like loot (loot.gd asks here first) and give a quest item once.
## The opening's "Find out who shot you" is the first stage of "who_shot_you": walking out of the hospital starts it.
## Saved as "quests": {quest id: stage id or "done"}, the tracked quest, clues taken.

var main: Node
var Q: Dictionary
var state := {}           # quest id -> current stage id, or "done"
var tracked := ""
var clues_taken := {}
var _t := 0.0

func _ready() -> void:
	Q = JSON.parse_string(FileAccess.get_file_as_string("res://source_data/quests.json"))

func stage_of(id: String) -> String:
	return state.get(id, "")

func _stage(id: String, sid: String) -> Dictionary:
	for s in Q["quests"][id]["stages"]:
		if s["id"] == sid: return s
	return {}

func start(id: String) -> void:
	if state.has(id): return
	set_stage(id, Q["quests"][id]["stages"][0]["id"])

func set_stage(id: String, sid: String) -> void:
	state[id] = sid
	tracked = id
	_show()
	if main.get("hud") and main.hud and sid != "done":
		main.hud.flash("%s: %s" % [Q["quests"][id]["name"], _stage(id, sid).get("text", "")])

func _show() -> void:
	var ob = main.get("objective")
	if ob == null or tracked == "" or not state.has(tracked): return
	var sid: String = state[tracked]
	if sid == "done":
		ob.clear(); return
	var s := _stage(tracked, sid)
	var at = null
	if s.has("at"): at = Vector3(float(s["at"][0]), 0, float(s["at"][1]))
	ob.set_objective(s["text"], s.get("detail", ""), at)

func _met(cond: Dictionary) -> bool:
	if cond.has("flag"): return main.get("dialogue") != null and main.dialogue.flags.has(cond["flag"])
	if cond.has("item"):
		var inv = main.inventory
		return inv.count(inv.cat_of(cond["item"][0]), cond["item"][0]) >= int(cond["item"][1])
	if cond.has("reach"):
		var me: Vector3 = main.player.global_position + main.world_offset
		return Vector2(float(cond["reach"][0]) - me.x, float(cond["reach"][1]) - me.z).length() < float(cond["reach"][2])
	return false

## advance any quest whose current stage is done (called by dialogue effects and twice a second)
func check() -> void:
	for id in state.keys():
		var sid: String = state[id]
		if sid == "done": continue
		var stages: Array = Q["quests"][id]["stages"]
		for i in stages.size():
			if stages[i]["id"] != sid: continue
			if not _met(stages[i].get("done", {})): break
			if i + 1 < stages.size():
				set_stage(id, stages[i + 1]["id"])
			else:
				_reward(stages[i].get("reward", {}))
				state[id] = "done"
				if main.hud: main.hud.flash("Quest done: " + Q["quests"][id]["name"])
				if tracked == id: _show()
			break

func _reward(r: Dictionary) -> void:
	if r.has("xp") and main.rpg: main.rpg.gain_xp(float(r["xp"]))
	if int(r.get("cash", 0)) > 0 and main.money: main.money.earn(int(r["cash"]), "Quest", false)
	for it in r.get("items", {}): main.inventory.give(it, int(r["items"][it]))

func _process(dt: float) -> void:
	_t -= dt
	if _t > 0.0 or main.player == null: return
	_t = 0.5
	check()

## E near a clue spot of a stage you're on: take the clue. true if it handled the key.
func try_clue() -> bool:
	var me: Vector3 = main.player.global_position + main.world_offset
	for cid in Q["clues"]:
		if cid.begins_with("_") or clues_taken.has(cid): continue
		var c: Dictionary = Q["clues"][cid]
		if stage_of(c["quest"]) != c["stage"]: continue
		if Vector2(float(c["at"][0]) - me.x, float(c["at"][1]) - me.z).length() > 2.5: continue
		clues_taken[cid] = true
		main.inventory.give(c["item"])
		if main.hud: main.hud.flash(c.get("line", "Found " + c["item"]))
		check()
		return true
	return false

func get_save_data() -> Dictionary:
	return {"state": state.duplicate(), "tracked": tracked, "clues": clues_taken.duplicate()}

func apply_save_data(d: Dictionary) -> void:
	state = d.get("state", {}); tracked = d.get("tracked", ""); clues_taken = d.get("clues", {})
	_show()

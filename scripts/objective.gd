extends Node
## Current objective (2026-12-11): the one line the HUD always shows under the compass, with an optional world marker
## (a gold diamond on the compass and a dot on the minimap). A stand-in until the quest system exists: quests will call
## the same set_objective() / clear(). Saved as world-state section "objective".

signal changed

var main: Node
var text := ""
var detail := ""                 # small second line (who / where)
var has_target := false
var target := Vector3.ZERO       # world metres (x east, z south)

func set_objective(t: String, d := "", at = null) -> void:
	text = t; detail = d
	has_target = at is Vector3
	if has_target: target = at
	changed.emit()
	if main and main.hud and t != "": main.hud.objective_banner(t)

func clear() -> void:
	text = ""; detail = ""; has_target = false
	changed.emit()

## Metres from the player to the marker (-1 when there is none).
func distance() -> float:
	if not has_target or main == null or main.player == null: return -1.0
	var p: Vector3 = main.focus_world()
	return Vector2(target.x - p.x, target.z - p.z).length()

func get_save_data() -> Dictionary:
	return {"text": text, "detail": detail, "has_target": has_target, "target": [target.x, target.y, target.z]}

func apply_save_data(d: Dictionary) -> void:
	text = d.get("text", ""); detail = d.get("detail", ""); has_target = d.get("has_target", false)
	var t: Array = d.get("target", [0, 0, 0]); target = Vector3(t[0], t[1], t[2])
	changed.emit()

extends SceneTree
## Dev tool (2026-12-12): saves the people's mocap clips (from char_m1.glb, retargeted from CMU mocap by
## tools/blender/rigged_people.py) as a standalone AnimationLibrary, assets/models/anim_people.res, so character models
## built without the mocap files (no BVH on this machine) share the same clips (RigChar loads it when a model has none).
## usage: godot --headless --path . -s tools/extract_anims.gd
func _init() -> void:
	var s = load("res://assets/models/char_m1.glb").instantiate()
	var ap: AnimationPlayer = s.find_children("*", "AnimationPlayer", true, false)[0]
	var lib := AnimationLibrary.new()
	for a in ap.get_animation_list(): lib.add_animation(a, ap.get_animation(a).duplicate(true))
	print("saved ", ResourceSaver.save(lib, "res://assets/models/anim_people.res"), " clips ", lib.get_animation_list().size())
	quit()

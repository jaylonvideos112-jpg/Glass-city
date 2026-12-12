extends Node
## RPG layer (owner, 2026-12-10/11: "Skyrim/Fallout mixed with GTA"): who you are, how you grow, and what your
## side of town gives you. Saved as world-state section "rpg".
##
##   * Profile: name, class (Hustler / Bruiser / Shooter) and hometown side (North / East / South / West Toledo),
##     picked in the hospital opening scene (scripts/opening.gd).
##   * 16 skills in four groups. Skills rise by use (`use(skill, amount)`); every skill gain also gives character XP.
##   * Character levels: each level gives SKILL_POINTS_PER_LEVEL points to spend on skills (character sheet, L).
##   * Perks: three per side (owner, 2026-12-11, "3 perks each side"); other systems ask `mod(name)` for their
##     multipliers, so a perk is just a number here.
##   * Territory: `side_at(world_pos)` says whose side a spot is on (approximate: nearest side centre, downtown
##     neutral) so other systems can treat everything outside your own side as enemy territory.

signal leveled_up(level: int)
signal skill_up(skill: String, level: int)

var main: Node

const SKILL_POINTS_PER_LEVEL := 5
const SKILL_MAX := 100

const GROUPS := {
	"combat": ["pistols", "long_guns", "melee", "fists"],
	"street": ["speech", "bartering", "intimidation", "dealing"],
	"stealth": ["sneaking", "lockpicking", "pickpocketing", "hacking"],
	"body": ["stamina", "strength", "driving", "swimming"],
}

const CLASSES := {
	"hustler": {"label": "Hustler", "blurb": "Talking, trading, stealing.",
		"skills": {"speech": 15, "bartering": 15, "pickpocketing": 10, "dealing": 10, "lockpicking": 5}},
	"bruiser": {"label": "Bruiser", "blurb": "Fists, melee, toughness.",
		"skills": {"fists": 15, "melee": 15, "strength": 15, "intimidation": 10, "stamina": 5}},
	"shooter": {"label": "Shooter", "blurb": "Guns and aim.",
		"skills": {"pistols": 20, "long_guns": 15, "sneaking": 10, "driving": 5}},
}

## Hometown sides. `hospital` = where the game opens (you wake up after a drive-by); `centre` = rough middle of
## the side for side_at(). Game coords (x east, z south), from lat/lon with build_city.py's projection.
const SIDES := {
	"north": {"label": "North Toledo", "hospital": Vector2(-1214, -1302), "centre": Vector2(-175, -4141),
		"perks": ["best_guns", "old_neighbourhood", "steady_hand"]},
	"east": {"label": "East Toledo", "hospital": Vector2(1067, 1384),   # Woodville Road Health Center (owner 2026-12-12)
			 "centre": Vector2(3984, 312),
		"perks": ["dealer", "tough_as_iron", "grease_monkey"]},
	"south": {"label": "South Toledo", "hospital": Vector2(-6787, 3896), "centre": Vector2(-3502, 3651),
		"perks": ["street_network", "block_loyalty", "fast_feet"]},
	"west": {"label": "West Toledo", "hospital": Vector2(-4974, -2549), "centre": Vector2(-6829, -3028),
		"perks": ["nest_egg", "clean_record", "more_athletic"]},
}
const DOWNTOWN_R := 1200.0      # around the map origin nobody's side

const PERKS := {
	"best_guns": {"label": "Best Guns", "text": "The best gun ability of the four sides.",
		"mods": {"gun_damage": 1.15, "gun_accuracy": 1.15}},
	"old_neighbourhood": {"label": "Old Neighbourhood", "text": "Shop owners and churches look out for you: cheaper food, tips about trouble.",
		"mods": {"food_price": 0.8}},
	"steady_hand": {"label": "Steady Hand", "text": "Less weapon sway and faster reloads.",
		"mods": {"gun_sway": 0.6, "reload_time": 0.8}},
	"dealer": {"label": "Dealer", "text": "Better drug deals and more drug resistance.",
		"mods": {"drug_price": 1.2, "drug_resist": 1.5}},
	"tough_as_iron": {"label": "Tough as Iron", "text": "More health, harder punches.",
		"mods": {"damage_taken": 0.8, "melee_damage": 1.2}},
	"grease_monkey": {"label": "Grease Monkey", "text": "Cheaper car repairs, better at fixing and modding cars.",
		"mods": {"repair_price": 0.6}},
	"street_network": {"label": "Street Network", "text": "Locals pass you rumours and quests; better neighbourhood prices.",
		"mods": {"home_prices": 0.9}},
	"block_loyalty": {"label": "Block Loyalty", "text": "Your crew jumps in when you're attacked on your side of town.",
		"mods": {"crew_backup": 1.0}},
	"fast_feet": {"label": "Fast Feet", "text": "Faster running and more stamina.",
		"mods": {"sprint": 1.12, "stamina": 1.2}},
	"nest_egg": {"label": "Nest Egg", "text": "More starting money and a nicer apartment.",
		"mods": {"start_cash": 1.0}},
	"clean_record": {"label": "Clean Record", "text": "Police are slower to suspect you; wanted levels drop faster.",
		"mods": {"witness": 0.75, "heat_decay": 1.5}},
	"more_athletic": {"label": "More Athletic", "text": "Better body stats.",
		"mods": {"stamina": 1.15, "sprint": 1.05, "damage_taken": 0.95}},
}
const START_CASH := 200
const NEST_EGG_CASH := 2500

var created := false
var char_name := ""
var cls := ""
var side := ""
var level := 1
var xp := 0.0
var skill_points := 0
var skills := {}          # skill -> level (1..100)
var skill_xp := {}        # skill -> progress toward next level
var perks: Array = []
var appearance := {}      # hospital mirror: {"variant", "hair", "clothes"} (opening.gd indexes)

func _init() -> void:
	_reset_skills()

func _reset_skills() -> void:
	skills.clear(); skill_xp.clear()
	for g in GROUPS:
		for s in GROUPS[g]:
			skills[s] = 1; skill_xp[s] = 0.0

## Set up a new character. Returns false for an unknown class or side.
func create(n: String, c: String, s: String) -> bool:
	if not CLASSES.has(c) or not SIDES.has(s): return false
	char_name = n.strip_edges() if n.strip_edges() != "" else "Nobody"
	cls = c; side = s
	level = 1; xp = 0.0; skill_points = 0
	_reset_skills()
	for k in CLASSES[c]["skills"]: skills[k] = 1 + int(CLASSES[c]["skills"][k])
	perks = (SIDES[s]["perks"] as Array).duplicate()
	created = true
	return true

## Multiplier (or flag) from your perks and skills. Unknown names give 1.0.
func mod(name: String) -> float:
	var m := 1.0
	for p in perks:
		var pm: Dictionary = PERKS[p]["mods"]
		if pm.has(name): m *= float(pm[name])
	match name:      # skills scale the same numbers a little (level 100 = the bonus below)
		"melee_damage": m *= 1.0 + 0.5 * (skill("fists") - 1) / 99.0
		"gun_damage": m *= 1.0 + 0.4 * (skill("pistols") - 1) / 99.0
		"sprint": m *= 1.0 + 0.1 * (skill("stamina") - 1) / 99.0
		"damage_taken": m *= 1.0 - 0.25 * (skill("strength") - 1) / 99.0
	if main and main.get("crafting") and main.crafting: m *= main.crafting.gear_mod(name)     # worn crafted gear
	if main and main.get("companions") and main.companions: m *= main.companions.mod(name)     # who's with you
	return m

func has_perk(p: String) -> bool:
	return perks.has(p)

func skill(s: String) -> int:
	return int(skills.get(s, 1))

## XP needed for skill level L -> L+1 (Skyrim-like: slower as it rises).
func skill_cost(lv: int) -> float:
	return 10.0 + lv * 2.5

## XP for character level L -> L+1.
func level_cost(lv: int) -> float:
	return 100.0 + lv * 60.0

## Practise a skill. Amount is in "uses" (one punch landed = 1; driving gives 1 per 100 m).
func use(s: String, amount := 1.0) -> void:
	if not skills.has(s) or amount <= 0.0: return
	var lv := int(skills[s])
	if lv >= SKILL_MAX: return
	skill_xp[s] = float(skill_xp[s]) + amount
	while lv < SKILL_MAX and float(skill_xp[s]) >= skill_cost(lv):
		skill_xp[s] = float(skill_xp[s]) - skill_cost(lv)
		lv += 1
		skills[s] = lv
		skill_up.emit(s, lv)
		gain_xp(5.0 + lv * 0.5)
		if main and main.hud: main.hud.flash("%s %d" % [skill_label(s), lv])

## Character XP from skill gains and from events (fights won, jobs, quests).
func gain_xp(amount: float) -> void:
	if amount <= 0.0: return
	xp += amount
	while xp >= level_cost(level):
		xp -= level_cost(level)
		level += 1
		skill_points += SKILL_POINTS_PER_LEVEL
		leveled_up.emit(level)
		if main and main.hud: main.hud.flash("LEVEL %d - %d skill points to spend (L)" % [level, skill_points])

## Spend a level-up point on a skill (+1 level). Returns false if no points or maxed.
func spend_point(s: String) -> bool:
	if skill_points <= 0 or not skills.has(s) or int(skills[s]) >= SKILL_MAX: return false
	skills[s] = int(skills[s]) + 1
	skill_points -= 1
	skill_up.emit(s, int(skills[s]))
	return true

static func skill_label(s: String) -> String:
	return s.replace("_", " ").capitalize()

## Which side a world position (game coords, not rebased) is on: "north"/"east"/"south"/"west" or "" downtown.
func side_at(p: Vector3) -> String:
	if main and main.get("turf") and main.turf: return main.turf.side_at(p)     # turf map (crews' streets, city limits)
	var v := Vector2(p.x, p.z)
	if v.length() < DOWNTOWN_R: return ""
	var best := ""; var bd := INF
	for s in SIDES:
		var d := v.distance_to(SIDES[s]["centre"])
		if d < bd: bd = d; best = s
	return best

## True when standing in another side's territory (everything outside your own side is enemy ground).
func in_enemy_territory(p: Vector3) -> bool:
	var s := side_at(p)
	return created and s != "" and s != side

func start_cash() -> int:
	return NEST_EGG_CASH if has_perk("nest_egg") else START_CASH

## Where a new character ends the opening: the bus stop in their side's turf (bus_ride.json); everyone wakes at the
## West hospital first and the bus brings them here.
func start_point() -> Vector3:
	var R = JSON.parse_string(FileAccess.get_file_as_string("res://source_data/bus_ride.json"))
	if R is Dictionary and R["sides"].has(side):
		var s: Array = R["sides"][side]["stop"]
		return Vector3(float(s[0]), 0, float(s[1]))
	var h: Vector2 = SIDES.get(side, SIDES["north"])["hospital"]
	return Vector3(h.x, 0, h.y)

func summary() -> String:
	if not created: return "No character"
	return "%s - %s from %s - level %d" % [char_name, CLASSES[cls]["label"], SIDES[side]["label"], level]

func get_save_data() -> Dictionary:
	return {"created": created, "name": char_name, "class": cls, "side": side, "level": level, "xp": xp,
		"skill_points": skill_points, "skills": skills.duplicate(), "skill_xp": skill_xp.duplicate(), "perks": perks.duplicate(), "appearance": appearance}

func apply_save_data(d: Dictionary) -> void:
	created = bool(d.get("created", false))
	char_name = str(d.get("name", "")); cls = str(d.get("class", "")); side = str(d.get("side", ""))
	level = int(d.get("level", 1)); xp = float(d.get("xp", 0.0)); skill_points = int(d.get("skill_points", 0))
	_reset_skills()
	var sk: Dictionary = d.get("skills", {}); var sx: Dictionary = d.get("skill_xp", {})
	for s in skills:
		if sk.has(s): skills[s] = int(sk[s])
		if sx.has(s): skill_xp[s] = float(sx[s])
	perks = (d.get("perks", []) as Array).duplicate()
	if perks.is_empty() and SIDES.has(side): perks = (SIDES[side]["perks"] as Array).duplicate()
	appearance = d.get("appearance", {})
	if not appearance.is_empty() and main and main.player: _apply_appearance.call_deferred()

func _apply_appearance() -> void:
	var O = load("res://scripts/opening.gd")
	var ch := {"hair": O.HAIR[int(appearance.get("hair", 0))][1]}
	var cc = O.CLOTHES[int(appearance.get("clothes", 0))][1]
	if cc != null: ch["uniform"] = cc
	var pv := str(appearance.get("variant", "m1"))
	main.player.set_appearance("m1" if pv == "p1" else pv, ch)      # old saves with the Schoolyard body get a lifelike one

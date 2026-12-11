extends Node
## Turf and crews (owner, 2026-12-11): the city is cut into 200 m blocks, each held by one of the 16 crews
## (source_data/crews.json). The starting map is source_data/turf_blocks.json (tools/pipeline/make_turf.py): inside the
## Toledo city limits every block goes to the nearest crew anchor (snapped onto the real street the crew is named for),
## so side borders follow the crews' streets; downtown and the outskirt towns are nobody's turf.
##
##   * Your side's blocks are safe. Anywhere else is enemy territory: the longer you hang around on foot, the more
##     the local crew notices you (alert 0..1, shown on the HUD). When it fills, two or three locals turn out to be
##     that crew and come for you.
##   * Take a block: knock down TAKE_KOS of its crew there and it flips to your side (XP). Keep going and you can
##     take the whole map.
##   * Crews take blocks back: every few game hours one of your captured blocks gets hit. If you're far away it falls
##     back to them (you get a text); if you're close, they come at you on that block and you have to hold it.
## Saved as world-state section "turf". Other systems ask crew_at(pos) / side_at(pos) / owner_of(block).

signal block_taken(block: Vector2i, from_crew: String)
signal block_lost(block: Vector2i, to_crew: String)

var main: Node
var D: Dictionary
var G: Dictionary           # turf_blocks.json grid
var crew_ids: Array = []    # crew index -> id
var crews := {}             # id -> crew dict (with "xz": Vector2 anchor in game coords)
var owners := {}            # Vector2i block -> crew id or "player" (only blocks that changed hands)
var pressure := {}          # Vector2i block -> crew members knocked down there since you started on it
var alert := 0.0            # how much the local crew has noticed you (0..1)
var hostiles: Array = []    # ped dicts turned into crew members after you
var here_block := Vector2i(999999, 999999)
var here_crew := ""
var _t := 0.0
var _retake_h := 0.0        # game hours until the next retake attempt
var rng := RandomNumberGenerator.new()

const TAKE_KOS := 4
const ALERT_RISE_S := 30.0  # seconds on foot in enemy turf until the crew comes
const ALERT_FALL_S := 12.0
const RETAKE_EVERY_H := Vector2(3.0, 7.0)

const LAT0 := 41.6528
const LON0 := -83.5379
const R := 6378137.0

func _ready() -> void:
	D = JSON.parse_string(FileAccess.get_file_as_string("res://source_data/crews.json"))
	var c := cos(deg_to_rad(LAT0))
	for cr in D["crews"]:
		var lat: float = cr["anchor"][0]; var lon: float = cr["anchor"][1]
		var x := (lon - LON0) * PI / 180.0 * R * c
		var y := (lat - LAT0) * PI / 180.0 * R
		cr["xz"] = Vector2(x, -y)
		crews[cr["id"]] = cr
		crew_ids.append(cr["id"])
	G = JSON.parse_string(FileAccess.get_file_as_string("res://source_data/turf_blocks.json"))
	rng.randomize()
	_retake_h = rng.randf_range(RETAKE_EVERY_H.x, RETAKE_EVERY_H.y)

func block_of(p: Vector3) -> Vector2i:
	var b: float = D["block_m"]
	return Vector2i(floori(p.x / b), floori(p.z / b))

func block_centre(k: Vector2i) -> Vector3:
	var b: float = D["block_m"]
	return Vector3((k.x + 0.5) * b, 0, (k.y + 0.5) * b)

## The crew that originally holds a block ("" for downtown / outside the city).
func home_crew(k: Vector2i) -> String:
	var i := k.x - int(G["bx0"]); var j := k.y - int(G["bz0"])
	if i < 0 or j < 0 or i >= int(G["w"]) or j >= int(G["h"]): return ""
	var c: int = String(G["rows"][j]).unicode_at(i)
	return "" if c == 46 else crew_ids[c - 97]

## Who holds a block now: a crew id, "player" (taken by you) or "".
func owner_of(k: Vector2i) -> String:
	return owners[k] if owners.has(k) else home_crew(k)

func crew_at(p: Vector3) -> String:
	return owner_of(block_of(p))

## The side a position belongs to now ("north"/"east"/"south"/"west" or "").
func side_at(p: Vector3) -> String:
	var o := crew_at(p)
	if o == "player": return main.rpg.side if main and main.rpg else ""
	return crews[o]["side"] if crews.has(o) else ""

func crew_name(id: String) -> String:
	if id == "player": return "Your crew"
	return crews[id]["name"] if crews.has(id) else ""

## Short HUD line for a position: "EAST TOLEDO · Stark Ave Blocc".
func label_at(p: Vector3) -> String:
	var o := crew_at(p)
	if o == "": return "DOWNTOWN" if Vector2(p.x, p.z).length() < float(D["downtown_m"]) else "NO MAN'S LAND"
	var s := side_at(p)
	var side_label: String = main.rpg.SIDES[s]["label"].to_upper() if main and main.rpg and main.rpg.SIDES.has(s) else s.to_upper()
	return "%s · %s" % [side_label, crew_name(o)]

## "home", "enemy" or "neutral" for the HUD colour.
func status_at(p: Vector3) -> String:
	var s := side_at(p)
	if s == "": return "neutral"
	return "home" if main and main.rpg and main.rpg.created and s == main.rpg.side else "enemy"

func _physics_process(dt: float) -> void:
	if main == null or main.rpg == null or not main.rpg.created or main.cam_override: return
	var p: Vector3 = main.player.global_position + main.world_offset
	if main.current_car: p = main.current_car.global_position + main.world_offset
	here_block = block_of(p)
	here_crew = owner_of(here_block)
	# the local crew notices you: on foot in enemy turf the alert rises, elsewhere it falls
	if status_at(p) == "enemy" and main.current_car == null and not main.dying:
		alert = minf(1.0, alert + dt / ALERT_RISE_S)
		if alert >= 1.0 and _active_hostiles() == 0: _crew_comes(here_crew, p, rng.randi_range(2, 3))
	else:
		alert = maxf(0.0, alert - dt / ALERT_FALL_S)
	_count_knockdowns()
	_t += dt
	if _t > 1.0:
		_t = 0.0
		if main.tod: _tick_retake(1.0 * main.tod.time_scale * 24.0 / float(main.tod.sec_per_day))

func _active_hostiles() -> int:
	var n := 0
	for h in hostiles:
		if h.get("state", "") == "fight": n += 1
	return n

## Turn a few nearby locals into crew members coming for you.
func _crew_comes(crew: String, at: Vector3, n: int) -> int:
	if main.peds == null or main.combat == null or crew == "" or crew == "player": return 0
	var cands := []
	for p in main.peds.peds:
		if p["state"] in ["walk", "wait", "cross"] and (p["pos"] - at).length() < 45.0: cands.append(p)
	cands.sort_custom(func(a, b): return (a["pos"] - at).length() < (b["pos"] - at).length())
	var made := 0
	for p in cands.slice(0, n):
		p["crew"] = crew; p["fighter"] = true; p["called"] = true
		if rng.randf() < 0.3: p["gun"] = "pistol"
		main.combat.start_fight(p)
		hostiles.append(p)
		made += 1
	if made > 0: alert = 0.5          # they're here; it builds again only after you deal with them
	if made > 0 and main.hud: main.hud.flash("%s spotted you on their block" % crew_name(crew))
	return made

## Crew members knocked down in a block they hold add up to taking it.
func _count_knockdowns() -> void:
	var keep := []
	for h in hostiles:
		var st: String = h.get("state", "")
		var down: bool = st in ["down", "injured", "surrender", "dead"] or float(h.get("hp", 1.0)) <= 0.0
		if down and not h.get("turf_counted", false):
			h["turf_counted"] = true
			var k := block_of(h["pos"])
			var o := owner_of(k)
			if o != "player" and o != "":
				pressure[k] = int(pressure.get(k, 0)) + 1
				if main.rpg: main.rpg.gain_xp(15.0)
				if int(pressure[k]) >= TAKE_KOS: take_block(k)
				elif main.hud: main.hud.flash("%d / %d to take this block" % [int(pressure[k]), TAKE_KOS])
		if st in ["fight", "down", "injured", "surrender"] and main.peds.peds.has(h): keep.append(h)   # they can get back up
	hostiles = keep

## The block is yours.
func take_block(k: Vector2i) -> void:
	var from := owner_of(k)
	owners[k] = "player"; pressure.erase(k)
	alert = 0.0
	if main.rpg: main.rpg.gain_xp(120.0)
	block_taken.emit(k, from)
	if main.hud: main.hud.flash("You took this block from %s" % crew_name(from))

func blocks_taken() -> Array:
	var out := []
	for k in owners:
		if owners[k] == "player": out.append(k)
	return out

## Every few game hours a crew tries to take one of your blocks back.
func _tick_retake(game_h: float) -> void:
	var mine := blocks_taken()
	if mine.is_empty(): return
	_retake_h -= game_h
	if _retake_h > 0.0: return
	_retake_h = rng.randf_range(RETAKE_EVERY_H.x, RETAKE_EVERY_H.y)
	var k: Vector2i = mine[rng.randi() % mine.size()]
	retake(k)

func retake(k: Vector2i) -> void:
	var crew := home_crew(k)
	if crew == "": return
	var p: Vector3 = main.player.global_position + main.world_offset
	var c := block_centre(k)
	if Vector2(p.x - c.x, p.z - c.z).length() < 300.0:
		_crew_comes(crew, p, 3)              # you're here: hold it
		if main.phone: main.phone.notify("%s are hitting your block. Hold it." % crew_name(crew))
	else:
		owners.erase(k)
		block_lost.emit(k, crew)
		if main.phone: main.phone.notify("%s took a block back while you were gone." % crew_name(crew))

func get_save_data() -> Dictionary:
	var o := {}
	for k in owners: o["%d,%d" % [k.x, k.y]] = owners[k]
	var pr := {}
	for k in pressure: pr["%d,%d" % [k.x, k.y]] = pressure[k]
	return {"owners": o, "pressure": pr, "retake_h": _retake_h}

func apply_save_data(d: Dictionary) -> void:
	owners.clear(); pressure.clear()
	for s in d.get("owners", {}):
		var a: PackedStringArray = s.split(","); owners[Vector2i(int(a[0]), int(a[1]))] = d["owners"][s]
	for s in d.get("pressure", {}):
		var a: PackedStringArray = s.split(","); pressure[Vector2i(int(a[0]), int(a[1]))] = int(d["pressure"][s])
	_retake_h = float(d.get("retake_h", _retake_h))

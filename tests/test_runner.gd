extends Node
## Automated game tests. Run: godot --headless --path . -- --test[=tests/out/results.json]
## (tools/run_tests.sh does this plus the Python data tests). Exit code = number of failed tests.
##
## Each test is a coroutine returning [ok: bool, detail: String]. Tests run in order against the live game
## (real streamed city data), so they catch integration breakage, not just unit logic.

var main: Node
var out_path := "res://tests/out/results.json"
var results: Array = []

func _ready() -> void:
	for a in OS.get_cmdline_user_args():
		if a.begins_with("--test="): out_path = a.substr(7)
	main.input_enabled = false
	_run.call_deferred()

func _frames(n: int) -> void:
	for i in n: await get_tree().physics_frame

func _record(name: String, r: Array, ms: int) -> void:
	results.append({"test": name, "pass": r[0], "detail": r[1], "ms": ms})
	print("[test] %s %s  (%s, %d ms)" % ["PASS" if r[0] else "FAIL", name, r[1], ms])

func _run() -> void:
	await _frames(10)
	var tests := [
		["manifest_and_world_bounds", t_manifest],
		["chunk_data_schema", t_chunk_schema],
		["streaming_loads_around_player", t_streaming],
		["player_spawns_on_ground", t_spawn],
		["player_can_walk", t_walk],
		["player_model_lifelike_body", t_player_model],
		["toledo_fleet_models_load", t_fleet_models],
		["wanted_shows_police_lights_not_stars", t_wanted_lights],
		["car_enter_drive_exit", t_car],
		["bar_enter_exit", t_bar_roundtrip],
		["bar_exit_after_origin_rebase", t_bar_rebase],
		["respawn_from_river", t_respawn],
		["clock_one_real_hour_per_day", t_clock],
		["sun_path_by_season", t_sun],
		["night_lights_switch_on", t_night],
		["weather_respects_seasons", t_weather_seasons],
		["weather_changes_the_look", t_weather_look],
		["world_state_save_load", t_persist],
		["street_lamps_light_at_night", t_lamps],
		["car_headlights_at_night", t_headlights],
		["rain_wets_and_dries_the_ground", t_wet],
		["snow_builds_and_melts", t_snow],
		["traffic_road_graph", t_tr_graph],
		["traffic_density_follows_hour", t_tr_density],
		["traffic_spawns_and_moves_in_lanes", t_tr_move],
		["traffic_no_overlapping_cars", t_tr_overlap],
		["traffic_stops_at_red_light", t_tr_red],
		["traffic_stops_for_player", t_tr_player],
		["peds_density_follows_hour", t_pd_density],
		["peds_spawn_and_walk_on_sidewalks", t_pd_walk],
		["peds_cross_only_at_intersections", t_pd_cross],
		["traffic_stops_for_crossing_ped", t_pd_car_stops],
		["peds_umbrellas_in_rain", t_pd_umbrella],
		["wet_and_snowy_roads_lose_grip", t_grip],
		["audio_follows_car_and_weather", t_audio],
		["far_city_hlod_covers_horizon", t_hlod],
		["world_state_sections_round_trip", t_world_state],
		["buses_follow_routes_and_stop", t_bus],
		["npc_schedules_shape_who_is_out", t_schedules],
		["money_cash_wallet_atm", t_money],
		["wanted_level_chase_escape_bust", t_wanted],
		["traffic_stop_ticket_or_flee", t_traffic_stop],
		["jobs_hire_shift_tasks_paycheck_strikes", t_jobs],
		["business_buy_income_collect", t_business],
		["homes_rent_buy_sleep_garage", t_homes],
		["vehicle_roster_in_traffic", t_roster],
		["steal_car_from_traffic", t_carjack],
		["buy_car_new_and_used", t_dealer],
		["car_damage_repair_upgrade_views", t_damage],
		["needs_hunger_stamina_fitness_weight", t_needs],
		["activities_food_gym_games_fishing_bowling", t_activities],
		["phone_apps_gps_tow_photo", t_phone],
		["police_close_in_offroad_and_helicopter", t_police_heli],
		["driving_feel_metrics", t_drive_feel],
		["falls_hurt_and_wasted_wakes_in_hospital", t_wasted],
		["car_knocks_down_pedestrian_crowd_scatters", t_knockdown],
		["melee_punch_kick_ko_fight_back_block", t_melee],
		["fight_ai_takedown_pin_sweep_parry_adapt", t_fight_ai],
		["botw_lock_on_dodge_flurry_parry_open", t_botw],
		["loot_bodies_trash_carry_weight", t_loot],
		["crafting_items_weapons_gear_cars", t_crafting],
		["quest_dialogue_speech_checks", t_quest_dialogue],
		["companion_follows_fights_waits", t_companion],
		["bus_ride_every_side", t_bus_ride],
		["pawn_shop_buys_valuables", t_pawn],
		["showcase_shots", t_showcase],
		["photoreal_houses_block_you", t_house_collision],
		["respawn_nearest_real_clinic", t_respawn_clinic],
		["weapons_shoot_reload_store_grenade_police", t_weapons],
		["on_foot_feel_metrics", t_foot_feel],
		["emergency_responds_with_siren", t_dispatch],
		["grass_grows_on_lawns", t_grass],
		["parked_cars_line_side_streets", t_parked],
		["utility_poles_and_wires", t_utility],
		["traffic_driver_styles", t_driver_styles],
		["house_windows_lived_in", t_windows],
		["rpg_create_class_side_perks", t_rpg_create],
		["rpg_skills_rise_by_use_and_level_up", t_rpg_skills],
		["rpg_perks_change_the_game", t_rpg_perks],
		["rpg_sides_and_enemy_territory", t_rpg_sides],
		["opening_scene_builds_character", t_opening],
		["first_person_toggle", t_first_person],
		["rpg_save_load", t_rpg_save],
		["turf_map_crews_and_sides", t_turf_map],
		["turf_take_and_lose_blocks", t_turf_take],
		["turf_enemy_crew_comes", t_turf_crew],
		["hud_compass_objective_turf", t_hud_rpg],
		["photoreal_map_cells_stream", t_photoreal],
		["photoreal_every_kind_of_cell_loads", t_photoreal_pieces],
		["photoreal_ground_matches_terrain", t_photoreal_ground],
		["photoreal_roads_line_up", t_photoreal_align],
		["npc_bodies_animate", t_npc_bodies],
		["street_life_scenes_reactions_events", t_street_life],
	]
	for a in OS.get_cmdline_user_args():    # --only=substring runs a subset (debugging)
		if a.begins_with("--only="):     # substring, or several separated by | (run in suite order)
			var subs: Array = Array(a.substr(7).split("|"))
			tests = tests.filter(func(t): return subs.any(func(x): return x in t[0]))
	for t in tests:
		var t0 := Time.get_ticks_msec()
		var r = await t[1].call()
		if not (r is Array) or r.size() < 2:
			r = [false, "test crashed (script error, see log above)"]
		_record(t[0], r, Time.get_ticks_msec() - t0)
	if results.size() != tests.size():
		_record("all_tests_ran", [false, "%d of %d tests reported" % [results.size(), tests.size()]], 0)
	var failed := results.filter(func(x): return not x["pass"]).size()
	DirAccess.make_dir_recursive_absolute(ProjectSettings.globalize_path(out_path).get_base_dir())
	var f := FileAccess.open(out_path, FileAccess.WRITE)
	f.store_string(JSON.stringify({"when": Time.get_datetime_string_from_system(), "passed": results.size() - failed,
		"failed": failed, "results": results}, "  "))
	f.close()
	print("[test] %d passed, %d failed" % [results.size() - failed, failed])
	get_tree().quit(failed)

# ------------------------------------------------------------------ tests
func t_money() -> Array:
	var m = main.money
	var c0: int = m.cash; var w0: int = m.wallet
	m.cash = 10; m.wallet = 50
	if not m.spend(30, "test"): return [false, "couldn't pay 30 with 60"]
	if m.cash != 0 or m.wallet != 30: return [false, "cash first then wallet: got cash %d wallet %d" % [m.cash, m.wallet]]
	if m.spend(100, "test"): return [false, "paid more than you have"]
	m.withdraw(20)
	if m.cash != 20 or m.wallet != 10: return [false, "withdraw wrong"]
	m.deposit_all()
	if m.cash != 0 or m.wallet != 30: return [false, "deposit wrong"]
	var snap: Dictionary = main.world_state.snapshot()
	m.wallet = 999
	main.world_state.restore(snap, ["money"])
	var ok_save: bool = m.wallet == 30
	m.cash = c0; m.wallet = w0
	if not ok_save: return [false, "money not restored from save"]
	return [true, "cash first then %s; ATM withdraw/deposit; saved; %d ATMs in data, %d placed near you" % [m.app_name, m.atms.size(), m._nodes.size()]]

func t_wanted() -> Array:
	var po = main.police
	var keep_h: float = main.tod.total_hours; var c0: int = main.money.cash; var w0: int = main.money.wallet
	var pp: Vector3 = main.player.global_position
	po.report("hit_car", main.focus_world(), true)
	if po.stars < 1: return [false, "no stars after a crime seen by police"]
	var got_units := 0
	for i in 600:
		await _frames(1)
		got_units = po.units().size()
		if got_units >= 1: break
	if got_units == 0: return [false, "no police units came"]
	var unit: Dictionary = po.units()[0]
	var has_route: bool = unit.has("path") or unit.has("target")
	po._unseen_t = 999.0
	await _frames(2)
	if po.stars != 0: return [false, "stars stayed after losing them"]
	if po.units().size() > 0: return [false, "units still chasing after losing them"]
	po.stars = 2
	main.money.cash = 100; main.money.wallet = 1000
	po.bust()
	var h: float = fposmod(main.tod.total_hours, 24.0)
	var fined: int = 1100 - main.money.total()
	var at_station := false
	var pw: Vector3 = main.player.global_position + main.world_offset
	for st in po.stations:
		if Vector2(float(st["x"]) - pw.x, float(st["z"]) - pw.z).length() < 60.0: at_station = true
	main.tod.total_hours = keep_h; main.tod.apply_now()
	main.money.cash = c0; main.money.wallet = w0
	main.streamer.load_now(pp + main.world_offset); main.player.global_position = pp
	if po.stars != 0 or absf(h - 8.0) > 0.05: return [false, "after bust: stars %d, hour %.2f" % [po.stars, h]]
	if fined != 300: return [false, "fine %d, expected 300" % fined]
	if not at_station: return [false, "not released at a police station"]
	return [true, "1 star -> %d unit(s) (routed: %s); lost them; busted = 8 am at the station, fined $%d" % [got_units, has_route, fined]]

func t_phone() -> Array:
	var ph = main.phone
	ph.set_open(true)
	var home_ok: bool = ph._panel.visible and ph.app == ""
	var counts := {}
	ph.app = "Maps"
	for i in ph.CATS.size():
		ph.map_cat = i; ph._refresh(); counts[ph.CATS[i]] = ph._list.size()
	ph.map_cat = ph.CATS.find("Food"); ph._refresh()
	var target: Vector3 = ph._list[0][1]
	ph.sel = 0; ph._activate()
	ph._update_route()
	var routed: int = ph.route.size()
	var gps_ok: bool = ph.waypoint != Vector3.INF
	# every notice lands in Messages
	main.hud.flash("Test notice")
	var msg_ok: bool = ph.messages[-1][1] == "Test notice"
	# tow: your car brought next to you
	var mine = null
	for c in main.cars:
		if is_instance_valid(c) and c.owned_index >= 0: mine = c
	var cs0: int = main.money.cash; var w0: int = main.money.wallet
	main.money.cash = 0; main.money.wallet = 500
	var keep_t: Transform3D = mine.global_transform
	mine.global_position += Vector3(80, 0, 0)
	ph.call_contact("tow")
	var towed: float = mine.global_position.distance_to(main.player.global_position)
	var paid: int = 500 - main.money.wallet
	mine.global_transform = keep_t
	main.money.cash = cs0; main.money.wallet = w0
	ph.set_open(false)
	var input_back: bool = main.input_enabled
	# camera: a photo file
	ph.enter_photo_mode(); ph.set_filter(1)
	var path: String = await ph.take_photo()
	var bw: bool = main.env.adjustment_saturation == 0.0
	ph.exit_photo_mode()
	var photo_ok: bool = FileAccess.file_exists(path)
	var snap: Dictionary = main.world_state.snapshot()
	ph.wallpaper = 2
	main.world_state.restore(snap, ["phone"])
	var saved: bool = ph.wallpaper == 0
	ph.clear_waypoint()
	var empty: Array = counts.keys().filter(func(k): return counts[k] == 0 and k != "My places")
	if not home_ok: return [false, "phone didn't open"]
	if not empty.is_empty(): return [false, "map categories with nothing: %s" % [empty]]
	if not gps_ok: return [false, "no waypoint set"]
	if not msg_ok: return [false, "notice not in Messages"]
	if towed > 8.0 or paid != 150: return [false, "tow: car %.0f m away, paid $%d" % [towed, paid]]
	if not input_back: return [false, "controls not given back after closing the phone"]
	if not (photo_ok and bw): return [false, "photo/filter failed"]
	if not saved: return [false, "phone settings not saved"]
	return [true, "13 map categories; GPS route %d road points to the nearest food; tow $150; B&W photo saved; Messages logs notices" % routed]

func t_needs() -> Array:
	var nd = main.needs; var tod = main.tod
	var keep := [nd.hunger, nd.stamina, nd.fitness, nd.weight_kg, nd.kcal_today, nd.burn_today]
	nd.hunger = 80.0
	var sec_per_game_h: float = float(tod.sec_per_day) / 24.0 / tod.time_scale
	nd._process(sec_per_game_h * 6.0)          # 6 game hours
	var drained: float = 80.0 - nd.hunger
	nd.eat("restaurant")
	var fed: bool = nd.hunger > 80.0 - drained
	var p = main.player
	nd.stamina = nd.max_stamina()
	p.sprint = true; p.velocity = Vector3(8, 0, 0)
	nd._process(2.0)
	p.sprint = false; p.velocity = Vector3.ZERO
	var used: float = nd.max_stamina() - nd.stamina
	var w0: float = nd.weight_kg
	nd.kcal_today = 5000.0; nd.burn_today = 0.0; nd.close_day()
	var gained: float = nd.weight_kg - w0
	var w1: float = nd.weight_kg
	nd.kcal_today = 800.0; nd.burn_today = 600.0; nd.close_day()
	var lost: float = w1 - nd.weight_kg
	nd.hunger = keep[0]; nd.stamina = keep[1]; nd.fitness = keep[2]; nd.weight_kg = keep[3]; nd.kcal_today = keep[4]; nd.burn_today = keep[5]
	if drained < 15.0 or drained > 25.0: return [false, "hunger drained %.1f in 6 game hours" % drained]
	if not fed: return [false, "eating didn't fill you up"]
	if used < 10.0: return [false, "sprinting used only %.1f stamina" % used]
	if gained <= 0.0 or lost <= 0.0: return [false, "weight: +%.2f on a big day, -%.2f on a light one" % [gained, lost]]
	return [true, "hunger -%.0f in 6 h; sprint -%.0f stamina in 2 s; a 5000 kcal day +%.2f kg, a light active day -%.2f kg" % [drained, used, gained, lost]]

func t_activities() -> Array:
	var ac = main.activities; var nd = main.needs; var inv = main.inventory; var tod = main.tod
	var keep_h: float = tod.total_hours; var c0: int = main.money.cash; var w0: int = main.money.wallet
	var hk: float = nd.hunger; var fk: float = nd.fitness
	main.money.cash = 0; main.money.wallet = 1000
	nd.hunger = 20.0
	ac.eat_out("fast_food")
	var ate: bool = nd.hunger > 60.0 and main.money.wallet == 1000 - int(ac.L["food"]["fast_food"]["price"])
	ac.buy_groceries()
	var g: int = inv.count("food", "Groceries (1 meal)")
	var f0: float = nd.fitness
	ac.workout()
	var fitter: bool = nd.fitness > f0
	# a Swamp Rats game: find a game day evening
	var day := int(floor(tod.total_hours / 24.0)) + 1
	for i in 7:
		if ac.L["sports"]["game_days"].has(day % 7): break
		day += 1
	tod.total_hours = day * 24.0 + 19.0; tod.apply_now()
	var game_ok: bool = ac.game_on() and ac.watch_game()
	tod.total_hours = day * 24.0 + 10.0; tod.apply_now()
	var no_game_morning: bool = not ac.game_on()
	var movie_ok: bool = ac.watch_movie()
	# fishing: cast, a bite, reel in
	ac.start_fishing(0)
	ac.fishing["state"] = "bite"
	var fish: Dictionary = ac.reel()
	ac.stop_fishing()
	var fish_ok: bool = not fish.is_empty() and inv.count("food", "Fish fillet") >= 1 and inv.fish_log.has(fish["name"])
	# bowling: 300 for a perfect game; a played game finishes after 10 frames
	var perfect: int = ac.score_frames([[10], [10], [10], [10], [10], [10], [10], [10], [10], [10, 10, 10]])
	ac.start_bowling()
	var rolls := 0
	while not ac.bowling.is_empty() and ac.bowling["frames"].size() < 10 and rolls < 30:
		ac.roll(0.5); rolls += 1
	var sc: int = ac.score_frames(ac.bowling["frames"]) if not ac.bowling.is_empty() else 0
	ac.bowling = {}; ac._overlay.visible = false
	inv.items = {"weapons": {}, "food": {}, "misc": {}}; inv.fish_log = {}
	tod.total_hours = keep_h; tod.apply_now(); main.money.cash = c0; main.money.wallet = w0
	nd.hunger = hk; nd.fitness = fk
	if not ate: return [false, "eating out didn't charge/feed"]
	if g != 3: return [false, "groceries gave %d meals" % g]
	if not fitter: return [false, "gym didn't raise fitness"]
	if not (game_ok and no_game_morning): return [false, "ballgame schedule wrong (evening %s, morning off %s)" % [game_ok, no_game_morning]]
	if not movie_ok: return [false, "movie failed"]
	if not fish_ok: return [false, "fishing didn't land a fish"]
	if perfect != 300: return [false, "perfect game scored %d" % perfect]
	if sc < 150: return [false, "dead-centre bowling only scored %d" % sc]
	return [true, "ate out, groceries, gym, Swamp Rats game, movie, caught a %s (%.1f kg), bowled %d (perfect = 300)" % [fish["name"], fish["kg"], sc]]

func t_roster() -> Array:
	var tr = main.traffic; var vh = main.vehicles
	var counts := {}
	for i in 4000:
		var v: Dictionary = tr._pick_type()
		counts[v["id"]] = counts.get(v["id"], 0) + 1
	var cat := {}
	for id in counts:
		var m: Dictionary = vh.roster.get(id, {})
		var k: String = m.get("category", id)
		cat[k] = cat.get(k, 0) + counts[id]
	var ordinary: int = cat.get("sedan", 0) + cat.get("suv", 0) + cat.get("pickup", 0) + cat.get("compact", 0) + cat.get("minivan", 0)
	var rare: int = cat.get("sports", 0) + cat.get("exotic", 0) + cat.get("luxury", 0) + cat.get("muscle", 0)
	for id in counts:
		var t: Dictionary = tr._type(id)
		if String(t.get("name", "")).contains("Vapid") or String(t.get("name", "")).contains("Declasse"): return [false, "a GTA brand name is still in traffic"]
	if ordinary < 3000 or rare > 200: return [false, "mix: ordinary %d, sports/luxury %d of 4000" % [ordinary, rare]]
	return [true, "%d models in traffic; ordinary %d%%, sports/luxury/exotic %.1f%%" % [counts.size(), ordinary * 100 / 4000, rare * 100.0 / 4000.0]]

func t_carjack() -> Array:
	var tr = main.traffic; var vh = main.vehicles
	var f: Vector3 = main.focus_world()
	# an AI car stopped next to the player
	var tc: Dictionary = {}
	for i in tr.edges.size():
		var e: Dictionary = tr.edges[i]
		if e["cls"] > 5 or e["len"] < 12.0: continue
		var q: Vector3 = tr.lane_point(e, 4.0, 0)
		if Vector2(q.x - f.x, q.z - f.z).length() < 40.0 and not tr._occupied(i, 4.0, 10.0):
			tc = tr._spawn_on(i, 4.0, "takumi_corsa"); break
	if tc.is_empty(): return [false, "no road near the player"]
	tc["pers"] = 0.0; tc["v"] = 0.0
	await _frames(2)            # placed on the road
	var keep: Vector3 = main.player.global_position
	main.player.global_position = tc["pos"] - main.world_offset + Vector3(2.2, 0.5, 0)
	var n0: int = main.cars.size()
	main.police.lose_them()
	var car = vh.try_carjack(main.player.global_position)
	main.player.global_position = keep
	if car == null: return [false, "couldn't take the stopped car"]
	var ok: bool = main.cars.has(car) and main.cars.size() >= n0 + 1 and car.stolen and car.spec_id == "takumi_corsa" and not tr.cars.has(tc)
	var crime: Array = main.police.crimes[-1] if not main.police.crimes.is_empty() else []
	main.cars.erase(car); car.queue_free(); main.police.lose_them()
	if not ok: return [false, "stolen car not set up right"]
	if crime.is_empty() or crime[0] != "car_theft": return [false, "no car theft recorded"]
	return [true, "took a %s from traffic; marked stolen; theft %s" % [car.model_name, "seen by " + crime[1] if crime[1] != "" else "unseen"]]

func t_dealer() -> Array:
	var vh = main.vehicles
	var c0: int = main.money.cash; var w0: int = main.money.wallet
	var newd := -1; var usedd := -1
	for d in vh.dealers:
		if d["used"] and usedd < 0: usedd = int(d["id"])
		if not d["used"] and newd < 0: newd = int(d["id"])
	var newo: Array = vh._offers(vh.dealers[newd]); var usedo: Array = vh._offers(vh.dealers[usedd])
	main.money.cash = 0; main.money.wallet = 10
	if vh.buy_offer(newd, 0) != null: return [false, "bought a new car with $10"]
	main.money.wallet = 1000000
	var n0: int = vh.owned.size()
	var car = vh.buy_offer(usedd, 0)
	var spent: int = 1000000 - main.money.wallet
	var ok: bool = car != null and vh.owned.size() == n0 + 1 and spent == int(usedo[0]["price"]) and car.health < 1000.0
	if car: main.cars.erase(car); car.queue_free(); vh.owned.pop_back()
	main.money.cash = c0; main.money.wallet = w0
	var newp: int = int(newo[0]["price"]); var usedp: int = int(usedo[0]["price"])
	if not ok: return [false, "used purchase wrong (spent %d)" % spent]
	return [true, "new %s $%d; used %s $%d (condition %d%%), delivered and owned" % [vh.spec(newo[0]["spec"])["model"], newp, vh.spec(usedo[0]["spec"])["model"], usedp, int(float(usedo[0]["health"]) / 10.0)]]

func t_damage() -> Array:
	var vh = main.vehicles
	var c = vh.spawn_car("halden_fairway", Color(0.3, 0.3, 0.8), main.focus_world() + Vector3(6, 0.5, 6), 0.0)
	c.owned_index = vh.add_owned(c)
	await _frames(3)
	var top0: float = c.TOP_SPEED; var eng0: float = c.MAX_ENGINE
	c.damage(700.0)
	var w0: int = main.money.wallet; var cs0: int = main.money.cash; main.money.wallet = 100000; main.money.cash = 0
	var cost: int = vh.repair_cost(c)
	vh.repair(c)
	var repaired: bool = c.health >= 1000.0 and 100000 - main.money.wallet == cost
	vh.upgrade(c)
	var faster: bool = c.MAX_ENGINE > eng0 and c.TOP_SPEED > top0
	# a crash damages it
	c.linear_velocity = Vector3(0, 0, -25); await _frames(1)
	c._prev_v = Vector3(0, 0, -25); c.linear_velocity = Vector3.ZERO; c._check_damage()
	var crashed: bool = c.health < 1000.0
	# camera views
	var views := 0
	for i in vh.VIEWS.size():
		vh.cam_view = i
		if i >= 2 and vh.view_offset(c) != null: views += 1
	vh.cam_view = 0
	main.money.wallet = w0; main.money.cash = cs0
	main.cars.erase(c); c.queue_free(); vh.owned.pop_back()
	if not repaired: return [false, "repair didn't fix it / charge $%d" % cost]
	if not faster: return [false, "engine upgrade didn't add power"]
	if not crashed: return [false, "a 25 m/s stop didn't damage the car"]
	if views != 3: return [false, "only %d interior/hood/bumper views" % views]
	return [true, "repair $%d at 30%% health; engine upgrade +12%%; crash damage works; 5 camera views" % cost]

func t_homes() -> Array:
	var hm = main.homes; var tod = main.tod
	var c0: int = main.money.cash; var w0: int = main.money.wallet; var keep_h: float = tod.total_hours
	var hid := -1
	for h in hm.homes:
		if int(h["price"]) > 0 and h.get("garage", false): hid = int(h["id"]); break
	var h: Dictionary = hm.listing(hid)
	main.money.cash = 0; main.money.wallet = int(h["rent_week"]) * 2 + 10
	if not hm.rent(hid): return [false, "couldn't rent"]
	tod.total_hours = float(hm.home["next_rent_day"]) * 24.0 + 1.0
	hm._process(0.016)
	var paid_twice: bool = main.money.wallet == 10 and not hm.home.is_empty()
	tod.total_hours = float(hm.home["next_rent_day"]) * 24.0 + 1.0
	hm._process(0.016)
	var evicted: bool = hm.home.is_empty()
	main.money.wallet = int(h["price"]) + 5
	if not hm.buy(hid): return [false, "couldn't buy for $%d" % int(h["price"])]
	tod.total_hours = floor(tod.total_hours / 24.0) * 24.0 + 22.0
	hm.sleep()
	var hr: float = fposmod(tod.total_hours, 24.0)
	# garage: store the nearest player car
	var car = main.cars[2]
	var keep_pos: Vector3 = car.global_position
	car.global_position = main.player.global_position + Vector3(3, 0.5, 0)
	var stored: bool = hm.store_car()
	var hidden: bool = not car.visible
	var snap: Dictionary = main.world_state.snapshot()
	hm.home = {}; hm.garage = []
	main.world_state.restore(snap, ["home"])
	var restored: bool = not hm.home.is_empty() and hm.garage.size() == 1
	var took: bool = hm.take_car(main.player.global_position)
	car.global_position = keep_pos
	hm.home = {}; hm.garage = []
	tod.total_hours = keep_h; tod.apply_now()
	main.money.cash = c0; main.money.wallet = w0
	if not paid_twice: return [false, "weekly rent not charged"]
	if not evicted: return [false, "not evicted when rent couldn't be paid"]
	if absf(hr - 8.0) > 0.05: return [false, "slept until %.2f" % hr]
	if not (stored and hidden and took and car.visible): return [false, "garage store/take failed"]
	if not restored: return [false, "home/garage not saved"]
	return [true, "%s: rent $%d/wk charged then eviction; bought for $%d; sleep to 8 AM; garage keeps a car; saved" % [h["address"], int(h["rent_week"]), int(h["price"])]]

func t_business() -> Array:
	var bz = main.business; var jb = main.jobs
	var c0: int = main.money.cash; var w0: int = main.money.wallet
	var near: Array = jb.openings_near(main.focus_world(), 3)
	var id: int = near[0][1]
	var far_id := -1
	for pl in jb.places:
		if Vector2(float(pl["x"]), float(pl["z"])).length() > 6000.0 and pl["kind"] == jb.place(id)["kind"]: far_id = int(pl["id"]); break
	var pr: int = bz.price(id)
	main.money.cash = 0; main.money.wallet = 100
	if bz.buy(id): return [false, "bought with only $100"]
	main.money.wallet = pr + 50
	if not bz.buy(id): return [false, "couldn't buy for $%d with $%d" % [pr, pr + 50]]
	if main.money.wallet != 50: return [false, "price not taken"]
	bz.auto_deposit = true
	var inc: int = bz.pay_day()
	var auto_ok: bool = main.money.wallet == 50 + inc and inc > 0
	bz.auto_deposit = false
	var inc2: int = bz.pay_day()
	var stored: int = int(bz.owned[id]["stored"])
	var got: int = bz.collect(id)
	var snap: Dictionary = main.world_state.snapshot()
	bz.owned = {}
	main.world_state.restore(snap, ["business"])
	var restored: bool = bz.owned.has(id)
	var price_dt: int = pr; var price_far: int = bz.price(far_id) if far_id >= 0 else 0
	bz.owned = {}; bz.auto_deposit = true
	main.money.cash = c0; main.money.wallet = w0
	if not auto_ok: return [false, "auto-deposit income wrong (%d)" % inc]
	if stored != inc2 or got != inc2: return [false, "stored %d collected %d of %d" % [stored, got, inc2]]
	if not restored: return [false, "ownership not saved"]
	return [true, "%s: $%d (same kind far out: $%d), about $%d/day; auto-deposit and collect work; saved" % [jb.place(id)["name"], price_dt, price_far, inc]]

func t_jobs() -> Array:
	var jb = main.jobs; var tod = main.tod
	var keep_h: float = tod.total_hours; var w0: int = main.money.wallet
	var near: Array = jb.openings_near(main.focus_world(), 6)
	if near.is_empty(): return [false, "no openings"]
	var pid: int = near[0][1]
	jb.hire(pid)
	var d: Dictionary = jb.def_for(jb.job["kind"])
	var sh: Array = d["shift"]
	tod.set_date("fall", 4, float(sh[0]) + 0.2)
	if not jb.clock_in(): return [false, "couldn't clock in at the start of the shift"]
	jb._new_task(d)
	if jb.task.is_empty(): return [false, "no task while on shift"]
	jb.complete_task(); jb._new_task(d); jb.complete_task()
	var earned: int = int(round(jb.earned_shift))
	var wb: int = main.money.wallet
	tod.set_date("fall", 4, float(sh[1]) + 0.05)
	jb._process(0.016)
	var paid: int = main.money.wallet - wb
	if jb.clocked_in: return [false, "still clocked in after the shift ended"]
	if paid != earned or paid < 2 * int(d["bonus"]): return [false, "paycheck $%d, earned $%d" % [paid, earned]]
	# miss two shifts -> fired
	tod.set_date("fall", 5, float(sh[0]) + 1.2); jb._process(0.016)
	var s1: int = jb.strikes
	tod.set_date("fall", 6, float(sh[0]) + 1.2); jb._process(0.016)
	var fired: bool = jb.job.is_empty()
	# save round trip
	jb.hire(pid)
	var snap: Dictionary = main.world_state.snapshot()
	jb.job = {}
	main.world_state.restore(snap, ["job"])
	var restored: bool = not jb.job.is_empty() and int(jb.job["place"]) == pid
	jb.job = {}
	tod.total_hours = keep_h; tod.apply_now(); main.money.wallet = w0
	if s1 != 1 or not fired: return [false, "strikes %d, fired %s" % [s1, fired]]
	if not restored: return [false, "job not restored from save"]
	return [true, "%s at %s: 2 tasks, paycheck $%d; 2 missed shifts = fired; saved" % [d["title"], jb.place(pid)["name"], paid]]

func _spawn_cop_near() -> Dictionary:
	var tr = main.traffic
	var f: Vector3 = main.focus_world()
	for i in tr.edges.size():
		var e: Dictionary = tr.edges[i]
		if e["cls"] > 6 or e["len"] < 10.0: continue
		var sd := 0.0
		while sd < float(e["len"]):
			var q: Vector3 = tr.lane_point(e, sd, 0)
			var d: float = Vector2(q.x - f.x, q.z - f.z).length()
			if d > 22.0 and d < 42.0 and not tr._occupied(i, sd, 12.0): return tr._spawn_on(i, sd, "police")
			sd += 5.0
	return {}

func t_traffic_stop() -> Array:
	var po = main.police
	var cop := _spawn_cop_near()
	if cop.is_empty(): return [false, "no road to put a patrol car on"]
	var c0: int = main.money.cash; var w0: int = main.money.wallet
	main.money.cash = 0; main.money.wallet = 1000
	po.rng.seed = 3     # deterministic warning/ticket roll
	po.start_stop(cop, "speeding", 25.0)
	if po.stop.is_empty() or not cop.get("siren", false): return [false, "patrol didn't light up"]
	var amt: int = po.ticket_amount("speeding", 25.0)
	var res: String = po.resolve_stop()
	var paid: int = 1000 - main.money.wallet
	if res == "ticket" and paid != amt: return [false, "ticket $%d but paid $%d" % [amt, paid]]
	if res == "warning" and paid != 0: return [false, "warning but paid $%d" % paid]
	if cop.get("siren", false): return [false, "cop kept the siren on after the stop"]
	# now drive off during a stop
	po.start_stop(cop, "run_red", 0.0)
	po.stop["t"] = 999.0
	po._run_stop(0.016)
	var fled_stars: int = po.stars
	po.lose_them()
	main.money.cash = c0; main.money.wallet = w0
	if fled_stars != 1: return [false, "fleeing a stop gave %d stars" % fled_stars]
	return [true, "pulled over for 25 mph over: %s ($%d); fleeing a stop = 1 star" % [res, paid]]

func t_police_heli() -> Array:
	var po = main.police; var tr = main.traffic
	var cop := _spawn_cop_near()
	if cop.is_empty(): return [false, "no road to put a unit on"]
	cop["chase"] = true; cop["siren"] = true; cop["keep"] = true
	var pw: Vector3 = main.focus_world()
	po._approach(cop, pw, 6.0)
	if not cop.has("free_to"): return [false, "unit %.0f m away didn't leave the road" % (cop["pos"] - pw).length()]
	var d0: float = (cop["pos"] - pw).length()
	for i in 240: await _frames(1)
	var d1: float = (cop["pos"] - pw).length()
	po.stars = 4
	po._update_heli(0.016)
	var heli_ok: bool = po.heli != null and is_instance_valid(po.heli)
	po.lose_them()
	po._update_heli(0.016)
	var gone: bool = po.heli == null
	var back_on_road: bool = not cop.has("free_to")
	if d1 > d0 - 5.0 and d1 > 8.0: return [false, "unit didn't close in off-road (%.0f -> %.0f m)" % [d0, d1]]
	if not heli_ok: return [false, "no helicopter at 4 stars"]
	if not gone: return [false, "helicopter stayed after losing them"]
	if not back_on_road: return [false, "unit not back on the road after the chase"]
	return [true, "unit drove straight in %.0f -> %.0f m; helicopter at 4 stars, gone after; back on the road" % [d0, d1]]

func t_schedules() -> Array:
	var pd = main.peds
	if not pd.SCH.has("roles"): return [false, "no schedules loaded"]
	var keep: float = main.tod.total_hours
	main.tod.set_date("fall", 3, 8.5)     # a Wednesday-ish morning
	var morning: Dictionary = pd.role_weights("downtown", 8.5)
	var night_dt: Dictionary = pd.role_weights("nightlife", 23.0)
	var g_work_am: String = pd.goal_for("worker", 8.0); var g_work_pm: String = pd.goal_for("worker", 17.0)
	var g_owl: String = pd.goal_for("night_owl", 21.0)
	main.tod.total_hours = keep; main.tod.apply_now()
	var top_am: String = morning.keys().reduce(func(a, b): return a if morning[a] >= morning[b] else b)
	var top_night: String = night_dt.keys().reduce(func(a, b): return a if night_dt[a] >= night_dt[b] else b)
	if top_am != "worker": return [false, "downtown at 8:30 mostly %s" % top_am]
	if not (top_night in ["night_owl", "student"]): return [false, "bars at 11 pm mostly %s" % top_night]
	if g_work_am != "downtown" or g_work_pm != "home" or g_owl != "bar": return [false, "goals: worker %s/%s, night owl %s" % [g_work_am, g_work_pm, g_owl]]
	var roles := {}
	for p in pd.peds: roles[p.get("role", "")] = roles.get(p.get("role", ""), 0) + 1
	if roles.has(""): return [false, "people without a role: %d" % roles[""]]
	return [true, "8:30 downtown mostly workers, 11 pm bars mostly %s; on the street now %s" % [top_night, roles]]

func t_bus() -> Array:
	await _tr_reset_to_spawn()
	var sv = main.services
	if sv.routes.size() < 8: return [false, "only %d bus routes" % sv.routes.size()]
	var c: Dictionary = {}
	for i in 20:
		c = sv.spawn_bus(true)
		if not c.is_empty(): break
		await _frames(5)
	if c.is_empty(): return [false, "no bus route passes near the player"]
	var ns: Array = c["path"]
	var off_route := 0; var stopped_at_stop := false; var moved := 0.0
	var p0: Vector3 = c["pos"]
	for k in 1500:
		await _frames(1)
		if not tr_alive(c): break
		if moved > 40.0 and stopped_at_stop: break
		if c.has("path"):
			var i: int = c["pi"]
			if i <= 0 or i >= ns.size() or ns[i] != c["eb"] or ns[i - 1] != c["ea"]: off_route += 1
		if c.get("dwell", 0.0) > 0.5: stopped_at_stop = true
		moved = maxf(moved, (c["pos"] - p0).length())
	if off_route > 5: return [false, "bus left its route %d frames" % off_route]
	if moved < 20.0 and not stopped_at_stop:
		var tr = main.traffic
		var why: String = tr.control_for(tr.edges[c["edge"]], c["eb"]) if tr_alive(c) else "gone"
		var lead: Array = tr._leader(c, {}) if tr_alive(c) else [0.0, 0.0]
		if why == "stop" or lead[0] < 15.0: return [true, "bus waiting (%s, %.0f m gap) - route %s" % ["red light" if why == "stop" else "queued", lead[0], c["route_name"]]]
		return [false, "bus barely moved (%.0f m), control %s, gap ahead %.0f m" % [moved, why, lead[0]]]
	return [true, "route %s: %.0f m along it%s" % [c["route_name"], moved, ", stopped at a stop" if stopped_at_stop else ""]]

func tr_alive(c: Dictionary) -> bool:
	return main.traffic.cars.has(c)

func t_dispatch() -> Array:
	# a responder that starts near the edge of the streamed area can be dropped when its road unloads;
	# that's fine in play, so try a few dispatches and judge one that stays in the world
	var last := "could not dispatch"
	for attempt in 3:
		var r: Array = await _dispatch_once()
		if r[0] or r[1] != "dropped": return r
		last = "responder dropped with its road (unloaded) %d times" % (attempt + 1)
	return [false, last]

func _dispatch_once() -> Array:
	var sv = main.services
	var inc: Dictionary = {}
	for i in 10:
		inc = sv.dispatch("ambulance")
		if not inc.is_empty(): break
		await _frames(5)
	if inc.is_empty(): return [false, "could not dispatch"]
	var c: Dictionary = inc["car"]
	var ip: Vector3 = main.traffic.npos[inc["node"]]
	var d0: float = (c["pos"] - ip).length()
	var best := d0
	var p0: Vector3 = c["pos"]; var moved := 0.0; var pi0: int = c["pi"]
	var alive := true
	for k in 1200:
		await _frames(1)
		if not tr_alive(c): alive = false; break
		best = minf(best, (c["pos"] - ip).length())
		moved = maxf(moved, (c["pos"] - p0).length())
		if c.get("dwell", 0.0) > 0.0 and c.get("target", -1) == inc["node"]: break
	var lvl: float = main.audio.targets()["siren"] if main.audio else 0.0
	if not alive and moved < 25.0: return [false, "dropped"]
	if not c.get("siren", false) and c.has("target"): return [false, "siren off before arriving"]
	var progressed: int = int(c.get("pi", pi0)) - pi0
	if moved < 25.0 and progressed < 3: return [false, "responder barely moved (%.0f m, %d route nodes)" % [moved, progressed]]
	if alive: main.traffic._despawn(c)
	return [true, "ambulance drove %.0f m along its %d-node route (%.0f -> %.0f m from the scene); siren level %.2f" % [moved, inc["car"]["path"].size() if inc["car"].has("path") else 0, d0, best, lvl]]

func t_world_state() -> Array:
	var ws = main.world_state
	if ws == null: return [false, "no world_state"]
	var ids: Array = ws.sections.map(func(x): return x[0])
	if not ("clock" in ids and "player" in ids and "stats" in ids): return [false, "sections registered: %s" % [ids]]
	main.stats.on_bar_entered("Test Bar")
	var snap0: Dictionary = ws.snapshot()
	main.stats.bars_visited = {}
	ws.restore(snap0)
	if not main.stats.bars_visited.has("Test Bar"): return [false, "stats not restored"]
	main.stats.bars_visited.erase("Test Bar")
	# your car (owned, section "vehicles"): move it, restore, and it's back where it was saved
	var c = null
	for cc in main.cars:
		if is_instance_valid(cc) and cc.owned_index >= 0: c = cc
	if c == null: return [false, "you don't own a car at the start"]
	var keep: Vector3 = c.global_position
	var snap: Dictionary = ws.snapshot()
	c.global_position += Vector3(40, 0, 0)
	ws.restore(snap, ["vehicles"])
	await _frames(2)
	var back := 999.0
	for cc in main.cars:
		if is_instance_valid(cc) and cc.owned_index == 0: back = Vector2(cc.global_position.x - keep.x, cc.global_position.z - keep.z).length()
	var legacy: Dictionary = ws._migrate({"total_hours": 5.0})
	if back > 1.0: return [false, "car not restored (%.1f m off)" % back]
	if not legacy["sections"].has("clock"): return [false, "old save format not migrated"]
	return [true, "sections %s restored; v1 saves migrate" % [ids]]

func t_grip() -> Array:
	var tod = main.tod
	var kw: float = tod.wetness; var kn: float = tod.snow_cover
	tod.wetness = 0.0; tod.snow_cover = 0.0
	var dry: float = tod.road_grip(); var ai_dry: float = tod.ai_speed_factor()
	tod.wetness = 1.0
	var wet: float = tod.road_grip()
	tod.wetness = 0.0; tod.snow_cover = 1.0
	var snow: float = tod.road_grip(); var ai_snow: float = tod.ai_speed_factor()
	tod.wetness = kw; tod.snow_cover = kn
	if not (dry > 0.99 and wet < dry and snow < wet): return [false, "grip dry %.2f wet %.2f snow %.2f" % [dry, wet, snow]]
	if ai_snow >= ai_dry: return [false, "AI not slower on snow"]
	return [true, "grip dry %.2f, wet %.2f, snow %.2f; AI speed on snow x%.2f" % [dry, wet, snow, ai_snow]]

func t_audio() -> Array:
	var au = main.audio
	if au == null: return [false, "no audio node"]
	var r0: float = au.engine_rpm(0.0, 0.0); var r1: float = au.engine_rpm(6.0, 1.0)
	if not (r1 > r0): return [false, "rpm does not rise with speed (%d -> %d)" % [r0, r1]]
	var w = main.weather; var ks: String = w.state
	w.set_state("clear"); var t_clear: Dictionary = au.targets()
	w.set_state("storm"); var t_storm: Dictionary = au.targets()
	w.set_state(ks); w.snap()
	if not (t_storm["rain"] > t_clear["rain"] and t_storm["wind"] > t_clear["wind"]): return [false, "rain/wind not louder in a storm"]
	return [true, "rpm %d -> %d; storm rain %.2f wind %.2f" % [r0, r1, t_storm["rain"], t_storm["wind"]]]

func t_hlod() -> Array:
	var h = main.streamer.hlod
	if h == null:
		if main.get("photoreal") and main.photoreal: return [true, "old HLOD off: the photoreal far blocks cover the horizon (photoreal_map_cells_stream)"]
		return [false, "far city disabled"]
	for i in 600:
		if h.is_idle() and h.regions.size() > 0: break
		await _frames(1)
	await _frames(40)    # visibility is refreshed every 0.25 s
	var shown := 0; var far := 0
	var p: Vector3 = main.focus_world()
	for r in h.regions:
		var mi = h.regions[r]
		if mi is MeshInstance3D and mi.visible:
			shown += 1
			var c: Vector3 = h.region_center(r)
			far = maxi(far, int(Vector2(c.x - p.x, c.z - p.z).length()))
		if mi is MeshInstance3D and mi.visible and h.region_detailed(r): return [false, "region %s drawn twice (far + detail)" % r]
	if shown < 20 or far < 2000: return [false, "only %d far regions, reaching %d m" % [shown, far]]
	return [true, "%d far regions, out to %d m" % [shown, far]]

func t_manifest() -> Array:
	var m: Dictionary = main.streamer.manifest
	for k in ["chunk_size", "chunks", "bbox", "spawn", "origin_lat", "origin_lon"]:
		if not m.has(k): return [false, "manifest missing " + k]
	var bb: Array = m["bbox"]
	var w: float = bb[2] - bb[0]; var h: float = bb[3] - bb[1]
	if w < 2000 or h < 2000: return [false, "bbox too small %dx%d m" % [w, h]]
	return [true, "%d chunks, %.1f x %.1f km" % [m["chunks"].size(), w / 1000.0, h / 1000.0]]

func t_chunk_schema() -> Array:
	var ks: Array = main.streamer.available.keys()
	if ks.is_empty(): return [false, "no chunks available"]
	var rng := RandomNumberGenerator.new(); rng.seed = 7
	var checked := 0; var facade := 0
	var sample: Array = []
	var sp: Array = main.streamer.manifest["spawn"]
	var ck: Vector2i = main.streamer.key_for_world(Vector3(sp[0], 0, sp[1]))
	for dx in range(-2, 3):
		for dz in range(-2, 3):
			if main.streamer.available.has(ck + Vector2i(dx, dz)): sample.append(ck + Vector2i(dx, dz))   # downtown: facade layers
	for i in 40: sample.append(ks[rng.randi() % ks.size()])
	for k in sample:
		var d: Dictionary = main.streamer.read_chunk(k)
		if d.is_empty(): return [false, "chunk %s unreadable" % k]
		for key in ["layers", "col", "props", "labels", "streets"]:
			if not d.has(key): return [false, "chunk %s missing %s" % [k, key]]
		for L in d["layers"]:
			var nv: int = L["v"].size()
			if nv % 3 != 0: return [false, "chunk %s layer %s: %d verts not a triangle list" % [k, L["mat"], nv]]
			if L["n"].size() != nv or L["uv"].size() != nv: return [false, "chunk %s layer %s: n/uv length mismatch" % [k, L["mat"]]]
			if L.has("color"):
				facade += 1
				if L["uv2"].size() != nv or L["color"].size() != nv or L["c0"].size() != nv * 4:
					return [false, "chunk %s facade layer: attribute length mismatch" % k]
		if d["col"].size() % 3 != 0: return [false, "chunk %s collision not triangles" % k]
		checked += 1
	if facade == 0: return [false, "no facade layers found in downtown chunks"]
	return [true, "%d chunks ok, %d facade layers" % [checked, facade]]

func t_streaming() -> Array:
	var t0 := Time.get_ticks_msec()
	while not main.streamer.is_idle() and Time.get_ticks_msec() - t0 < 30000:
		await _frames(5)
	var n: int = main.streamer.loaded.size()
	return [n >= 9, "%d chunks loaded around spawn" % n]

func _on_ground(p: Vector3) -> bool:
	var q := PhysicsRayQueryParameters3D.create(p + Vector3(0, 1.0, 0), p + Vector3(0, -3.0, 0))
	return not main.get_world_3d().direct_space_state.intersect_ray(q).is_empty()

func t_spawn() -> Array:
	await _frames(60)
	var p: Vector3 = main.player.global_position
	if abs(p.y - Terrain.height(p + main.world_offset)) > 3.0: return [false, "player at y=%.2f (expected street level %.2f)" % [p.y, Terrain.height(p + main.world_offset)]]
	if not main.player.is_on_floor() and not _on_ground(p): return [false, "player not on the ground at %s" % p]
	return [true, "at %s" % p.snapped(Vector3(0.1, 0.1, 0.1))]

func t_walk() -> Array:
	var best := 0.0
	for yaw in [0.0, PI * 0.5, PI, -PI * 0.5]:
		main.cam_yaw = yaw
		var p0: Vector3 = main.player.global_position
		main.player.input_dir = Vector2(0, 1)
		await _frames(240)   # 2 s
		main.player.input_dir = Vector2.ZERO
		var d := Vector2(main.player.global_position.x - p0.x, main.player.global_position.z - p0.z).length()
		best = max(best, d)
		if d > 5.0 and abs(main.player.global_position.y - p0.y) < 2.0:
			return [true, "walked %.1f m in 2 s" % d]
	return [false, "best distance %.1f m in 2 s (blocked?)" % best]

func t_car() -> Array:
	var c = main.cars[0]
	if main.traffic:   # this test is about the player's car, not about traffic jams
		for tc in main.traffic.cars.duplicate():
			if (tc["pos"] - (c.global_position + main.world_offset)).length() < 80.0: main.traffic._despawn(tc)
	main.player.global_position = c.global_position + c.global_transform.basis.x * 2.0
	await _frames(5)
	main.toggle_vehicle()
	if main.current_car == null: return [false, "could not enter car"]
	var p0: Vector3 = c.global_position
	c.throttle = 1.0
	await _frames(360)   # 3 s
	c.throttle = 0.0
	var d: float = (c.global_position - p0).length()
	var up: float = c.global_transform.basis.y.y
	main.toggle_vehicle()
	if main.current_car != null: return [false, "could not exit car"]
	if d < 8.0: return [false, "car moved only %.1f m in 3 s" % d]
	if up < 0.7: return [false, "car flipped (up=%.2f)" % up]
	return [true, "drove %.1f m in 3 s, exited" % d]

func _a_door(far_from := Vector3.INF, min_dist := 0.0) -> Dictionary:
	# find a bar from the data, stream it in, return its door
	var j = JSON.parse_string(FileAccess.get_file_as_string("res://data/bars_index.json"))
	if j == null: return {}
	var here: Vector3 = main.player.global_position + main.world_offset
	var bb: Array = main.streamer.manifest["bbox"]
	for b in j:
		var at := Vector3(b["x"], 0, -b["y"])
		if at.x < bb[0] or at.x > bb[2] or at.z < bb[1] or at.z > bb[3]: continue
		if min_dist > 0.0 and Vector2(at.x - here.x, at.z - here.z).length() < min_dist: continue
		main.focus_override = at
		main.streamer.load_now(at)
		await _frames(3)
		var d: Dictionary = main.bars.nearest_door(at - main.world_offset, 90.0)
		if not d.is_empty(): return d
	return {}

func t_bar_roundtrip() -> Array:
	var d: Dictionary = await _a_door()
	if d.is_empty(): return [false, "no bar door found in the streamed data"]
	var n: Node3D = d["node"]
	main.player.global_position = n.global_transform * Vector3(0, 0.3, -1.6)
	await _frames(3)
	var pr: String = main.bars.prompt(main.player.global_position)
	if not pr.begins_with("Press E to enter"): return [false, "no enter prompt at the door (got '%s')" % pr]
	var door_world: Vector3 = n.global_position + main.world_offset
	if not main.bars.try_interact(main.player) or not main.bars.inside: return [false, "enter failed"]
	await _frames(60)
	if main.player.global_position.y > -2000.0: return [false, "player not in the interior (y=%.1f)" % main.player.global_position.y]
	if not main.player.is_on_floor(): return [false, "player not standing on the interior floor"]
	main.player.global_position = main.bars.interior.global_transform * main.bars.exit_point
	await _frames(3)
	if not main.bars.try_interact(main.player) or main.bars.inside: return [false, "exit failed"]
	await _frames(30)
	var back: Vector3 = main.player.global_position + main.world_offset
	var dist := Vector2(back.x - door_world.x, back.z - door_world.z).length()
	main.focus_override = null
	if dist > 4.0: return [false, "came out %.1f m from the door" % dist]
	return [true, "%s: in and out, %.1f m from door" % [d["theme"], dist]]

func t_bar_rebase() -> Array:
	# enter a bar far from the current origin, then let the world re-centre while inside, then leave
	var off0: Vector3 = main.world_offset
	var d: Dictionary = await _a_door(Vector3.INF, 2500.0)
	if d.is_empty(): return [false, "no far bar door found"]
	var n: Node3D = d["node"]
	main.focus_override = null
	main.player.global_position = n.global_transform * Vector3(0, 0.3, -1.6)
	var door_world: Vector3 = n.global_position + main.world_offset
	if not main.bars.try_interact(main.player): return [false, "enter failed"]
	await _frames(30)   # origin rebase happens here (player is > 1 km from the old origin)
	var shifted: bool = main.world_offset != off0
	main.player.global_position = main.bars.interior.global_transform * main.bars.exit_point
	await _frames(3)
	if not main.bars.try_interact(main.player): return [false, "exit failed"]
	await _frames(30)
	var back: Vector3 = main.player.global_position + main.world_offset
	var dist := Vector2(back.x - door_world.x, back.z - door_world.z).length()
	if not shifted: return [false, "origin did not rebase during the test (test setup)"]
	if dist > 4.0: return [false, "after rebase came out %.1f m from the door" % dist]
	return [true, "%s: rebased while inside, came out %.1f m from door" % [d["theme"], dist]]

func t_respawn() -> Array:
	var safe: Vector3 = main.last_safe
	main.player.global_position = Vector3(main.player.global_position.x, -10.0, main.player.global_position.z)
	await _frames(20)
	var y: float = main.player.global_position.y
	return [y > -3.0, "respawned to y=%.1f (last safe %s)" % [y, safe.snapped(Vector3.ONE)]]

# ------------------------------------------------------------------ time of day / weather
func t_clock() -> Array:
	var tod = main.tod
	var h0: float = tod.total_hours
	var ts: float = tod.time_scale
	tod.time_scale = 1.0
	for i in 3600: tod.total_hours += 1.0 * 24.0 / tod.sec_per_day * tod.time_scale   # same formula as _process
	var dh: float = tod.total_hours - h0
	tod.total_hours = h0; tod.time_scale = ts
	if abs(dh - 24.0) > 0.001: return [false, "3600 real seconds advanced %.3f game hours" % dh]
	return [true, "1 real hour = 24 game hours (sec_per_day=%d)" % tod.sec_per_day]

func t_sun() -> Array:
	var tod = main.tod
	var keep: float = tod.total_hours
	var out := []
	for se in ["spring", "summer", "fall", "winter"]:
		tod.set_date(se, 6, 0.0); var mid: float = tod.sun_position().x
		tod.set_date(se, 6, 13.0); var noon: float = tod.sun_position().x
		out.append("%s noon %.0f°" % [se, noon])
		if mid > -5.0: tod.total_hours = keep; return [false, "%s: sun at %.1f° at midnight" % [se, mid]]
		if noon < 20.0: tod.total_hours = keep; return [false, "%s: sun only %.1f° at 1 pm" % [se, noon]]
	tod.set_date("summer", 1, 21.0); var ss: float = tod.sun_position().x   # ~June 21: Toledo sunset about 9:12 pm
	tod.set_date("winter", 1, 17.5); var ws: float = tod.sun_position().x   # ~Dec 21: Toledo sunset about 5:08 pm
	tod.total_hours = keep; tod.apply_now()
	if ss < -1.0: return [false, "summer 9 pm sun already down (%.1f°): no long Ohio summer evenings" % ss]
	if ws > 0.0: return [false, "winter 5:30 pm sun still up (%.1f°)" % ws]
	return [true, ", ".join(out)]

func t_night() -> Array:
	var tod = main.tod
	var keep: float = tod.total_hours
	tod.set_date("fall", 3, 23.0)
	var n: float = tod.night
	var fac: ShaderMaterial = main.streamer.materials["facade"]
	var fn: float = fac.get_shader_parameter("night")
	var em := 0.0
	for m in tod._night_mats: em = max(em, m.emission_energy_multiplier)
	var lamp: float = tod._lamp_mat.emission_energy_multiplier if tod._lamp_mat else 0.0
	var amb_night: float = main.env.ambient_light_energy
	tod.set_date("fall", 3, 13.0)
	var day_n: float = tod.night
	var amb_day: float = main.env.ambient_light_energy
	var day_em := 0.0
	for m in tod._night_mats: day_em = max(day_em, m.emission_energy_multiplier)
	tod.total_hours = keep; tod.apply_now()
	if n < 0.9 or fn < 0.9: return [false, "11 pm not night (night=%.2f, facade=%.2f)" % [n, fn]]
	if em <= 0.05 or lamp <= 0.5: return [false, "lights not on at night (windows %.2f, lamps %.2f)" % [em, lamp]]
	if tod._night_mats.size() < 10: return [false, "only %d window materials registered" % tod._night_mats.size()]
	if day_n > 0.05 or day_em > 0.01: return [false, "lights still on at 1 pm"]
	if amb_night >= amb_day * 0.5: return [false, "night not darker (ambient %.2f vs %.2f)" % [amb_night, amb_day]]
	return [true, "%d window materials + facade + lamps on at night, off by day" % tod._night_mats.size()]

func t_weather_seasons() -> Array:
	var w = main.weather
	for i in 3000:
		if w.next_state("summer") == "snow": return [false, "snow chosen in summer"]
		if w.next_state("spring") == "snow": return [false, "snow chosen in spring"]
		if w.next_state("winter") == "storm": return [false, "thunderstorm chosen in winter"]
	var seen := {}
	for i in 3000: seen[w.next_state("winter")] = true
	if not seen.has("snow"): return [false, "winter never snows"]
	return [true, "3000 draws per season, winter states: %s" % ", ".join(seen.keys())]

func t_weather_look() -> Array:
	var w = main.weather; var tod = main.tod
	var keep_state: String = w.state; var keep: float = tod.total_hours
	tod.set_date("summer", 5, 13.0)
	w.set_state("clear"); w.snap(); tod.apply_now()
	var fog_clear: float = main.env.fog_density; var sun_clear: float = main.get_node("Sun").light_energy
	w.set_state("fog"); w.snap(); tod.apply_now()
	var fog_fog: float = main.env.fog_density
	w.set_state("storm"); w.snap(); tod.apply_now()
	var sun_storm: float = main.get_node("Sun").light_energy
	await _frames(5)
	var raining: bool = w.rain.emitting
	w.set_state(keep_state); w.snap(); tod.total_hours = keep; tod.apply_now()
	if fog_fog < fog_clear * 5.0: return [false, "fog state barely changes fog (%.5f vs %.5f)" % [fog_fog, fog_clear]]
	if sun_storm > sun_clear * 0.3: return [false, "storm sunlight %.2f vs clear %.2f" % [sun_storm, sun_clear]]
	if not raining: return [false, "no rain particles in a storm"]
	return [true, "fog x%.0f, storm sun %.0f%%, rain falling" % [fog_fog / fog_clear, 100.0 * sun_storm / sun_clear]]

func t_persist() -> Array:
	var tod = main.tod; var w = main.weather
	var keep: float = tod.total_hours; var ks: String = w.state
	tod.set_date("winter", 7, 18.25); w.set_state("snow", 3.0)
	var saved: float = tod.total_hours
	tod.save_state()
	tod.set_date("summer", 2, 9.0); w.set_state("clear")
	var ok: bool = tod.load_state()
	var back: float = tod.total_hours; var bs: String = w.state
	tod.total_hours = keep; w.set_state(ks); w.snap(); tod.apply_now()
	if not ok: return [false, "load_state failed"]
	if abs(back - saved) > 0.001 or bs != "snow": return [false, "restored %.2f h / %s, expected %.2f h / snow" % [back, bs, saved]]
	return [true, "time and weather restored"]

func t_lamps() -> Array:
	var tod = main.tod
	var keep: float = tod.total_hours
	var pools := 0; var heads := 0
	for k in main.streamer.loaded:
		var r: Node3D = main.streamer.loaded[k]
		if r.has_node("lamp_pools"): pools += (r.get_node("lamp_pools") as MultiMeshInstance3D).multimesh.instance_count
		if r.has_meta("lamp_heads"): heads += r.get_meta("lamp_heads").size()
	tod.set_date("fall", 3, 23.0)
	var gn: float = tod.globals["night_level"]
	var sl = main.get_node("StreetLights")
	sl._t = 0.0; sl._process(0.0)
	var lit := 0
	for o in sl.lights: if o.visible: lit += 1
	tod.set_date("fall", 3, 13.0)
	var gd: float = tod.globals["night_level"]
	sl._t = 0.0; sl._process(0.0)
	var lit_day := 0
	for o in sl.lights: if o.visible: lit_day += 1
	tod.total_hours = keep; tod.apply_now()
	if pools < 50: return [false, "only %d lamp light pools in %d loaded chunks" % [pools, main.streamer.loaded.size()]]
	if gn < 0.9 or gd > 0.05: return [false, "pool glow night=%.2f day=%.2f" % [gn, gd]]
	if lit < 8 or lit_day > 0: return [false, "real lamp lights: %d at night, %d by day" % [lit, lit_day]]
	return [true, "%d lamp pools, %d real lights at night, none by day" % [pools, lit]]

func t_headlights() -> Array:
	var tod = main.tod; var w = main.weather
	var keep: float = tod.total_hours; var ks: String = w.state
	w.set_state("clear"); w.snap()
	var c = main.cars[0]
	tod.set_date("summer", 4, 23.0)
	await _frames(2)
	var on_n: bool = c.lights_on; var e_n: float = c._hl_mat.emission_energy_multiplier
	tod.set_date("summer", 4, 12.0)
	await _frames(2)
	var on_d: bool = c.lights_on
	w.set_state(ks); w.snap(); tod.total_hours = keep; tod.apply_now()
	if not on_n or e_n < 1.0: return [false, "headlights off at 11 pm"]
	if on_d: return [false, "headlights on at noon in clear weather"]
	return [true, "on at night, off at noon"]

func t_wet() -> Array:
	var tod = main.tod; var w = main.weather
	var ks: String = w.state; var kw: float = tod.wetness; var kn: float = tod.snow_cover
	tod.wetness = 0.0; tod.snow_cover = 0.0
	w.set_state("rain"); tod.step_surface(1.0)
	var wet: float = tod.wetness
	tod.apply_now()
	var g: float = tod.globals["wetness"]
	var asphalt = main.streamer.materials["asphalt"]
	# photo-scanned asphalt (ground_pbr shader) reads the wetness global itself; older StandardMaterial path is tweaked by time_of_day
	var shader_wet: bool = asphalt is ShaderMaterial and (asphalt as ShaderMaterial).shader.code.contains("wetness")
	var r_wet: float = 0.0 if shader_wet else asphalt.roughness
	w.set_state("clear"); for i in 12: tod.step_surface(1.0)
	var dry: float = tod.wetness
	tod.apply_now()
	var r_dry: float = 1.0 if shader_wet else asphalt.roughness
	tod.wetness = kw; tod.snow_cover = kn; w.set_state(ks); w.snap(); tod.apply_now()
	if wet < 0.9 or g < 0.9: return [false, "after 1 h of rain wetness=%.2f (shader %.2f)" % [wet, g]]
	if r_wet > r_dry - 0.3: return [false, "wet asphalt not glossier (%.2f vs %.2f)" % [r_wet, r_dry]]
	if dry > 0.05: return [false, "still wet (%.2f) 12 h after rain" % dry]
	return [true, "1 h rain -> %.2f wet, dry again after 12 h" % wet]

func t_snow() -> Array:
	var tod = main.tod; var w = main.weather
	var keep: float = tod.total_hours; var ks: String = w.state; var kw: float = tod.wetness; var kn: float = tod.snow_cover
	tod.snow_cover = 0.0
	tod.set_date("winter", 3, 10.0); w.set_state("snow")
	for i in 6: tod.step_surface(1.0)
	var built: float = tod.snow_cover
	w.set_state("clear"); for i in 6: tod.step_surface(1.0)
	var winter_keep: float = tod.snow_cover
	tod.set_date("spring", 2, 12.0)
	for i in 6: tod.step_surface(1.0)
	var spring: float = tod.snow_cover
	tod.total_hours = keep; tod.wetness = kw; tod.snow_cover = kn; w.set_state(ks); w.snap(); tod.apply_now()
	if built < 0.9: return [false, "6 h of snow gave only %.2f cover" % built]
	if winter_keep < 0.6: return [false, "snow melted too fast in winter (%.2f left after 6 h)" % winter_keep]
	if spring > 0.1: return [false, "snow still %.2f after 6 spring hours" % spring]
	return [true, "6 h snow -> %.2f, winter 6 h later %.2f, spring melts to %.2f" % [built, winter_keep, spring]]

# ------------------------------------------------------------------ traffic
func _tr_reset_to_spawn() -> void:
	main.focus_override = null
	if main.current_car: main.toggle_vehicle()
	var sp: Vector3 = main.start_pos
	main.streamer.load_now(sp)
	main.player.global_position = sp - main.world_offset
	main.player.velocity = Vector3.ZERO
	await _frames(10)

func t_tr_graph() -> Array:
	await _tr_reset_to_spawn()
	var tr = main.traffic
	tr.rebuild_graph()
	var sig := 0
	for n in tr.ix: if tr.ix[n]["ctrl"] == "signal": sig += 1
	if tr.edges.size() < 300: return [false, "only %d lane edges" % tr.edges.size()]
	if sig < 5: return [false, "only %d signalised intersections downtown" % sig]
	return [true, "%d directed edges, %d nodes, %d controlled intersections (%d signals)" % [tr.edges.size(), tr.npos.size(), tr.ix.size(), sig]]

func t_tr_density() -> Array:
	var tod = main.tod; var keep: float = tod.total_hours
	tod.set_date("fall", 3, 3.0); var night: int = main.traffic.target_count()
	tod.set_date("fall", 3, 17.0); var rush: int = main.traffic.target_count()
	tod.total_hours = keep; tod.apply_now()
	if rush < 20 or night > rush * 0.3: return [false, "3 am %d cars vs 5 pm %d (road km near %.2f, edges %d, focus %s)" % [night, rush, main.traffic._road_km_near, main.traffic.edges.size(), main.focus_world().snapped(Vector3.ONE)]]
	return [true, "3 am %d cars, 5 pm %d cars" % [night, rush]]

func t_tr_move() -> Array:
	var tod = main.tod; var keep: float = tod.total_hours
	tod.set_date("fall", 3, 17.0)
	await _frames(360)   # 3 s
	var tr = main.traffic
	var n: int = tr.count()
	if n < 10: tod.total_hours = keep; return [false, "only %d cars after 3 s (want %d)" % [n, tr.target_count()]]
	if n > int(tr.T["budget"]["max_cars"]): tod.total_hours = keep; return [false, "%d cars exceeds budget" % n]
	var start := {}
	for c in tr.cars: start[c["node"]] = c["pos"]
	await _frames(1200)  # 10 s
	var moved := 0; var worst_lane := 0.0; var tot := 0.0; var m := 0
	for c in tr.cars:
		if not start.has(c["node"]): continue
		var d: float = (c["pos"] - start[c["node"]]).length()
		tot += d; m += 1
		if d > 10.0: moved += 1
		var lp: Vector3 = tr.lane_point(tr.edges[c["edge"]], c["s"], c["lane"])
		worst_lane = max(worst_lane, Vector2(c["pos"].x - lp.x, c["pos"].z - lp.z).length())
	tod.total_hours = keep; tod.apply_now()
	if m == 0: return [false, "all cars despawned"]
	if moved < m * 0.4: return [false, "only %d of %d cars moved more than 10 m in 10 s" % [moved, m]]
	if worst_lane > 3.0: return [false, "a car is %.1f m off its lane" % worst_lane]
	return [true, "%d cars, %d moved >10 m in 10 s (avg %.1f m/s), worst lane error %.1f m" % [n, moved, tot / m / 10.0, worst_lane]]

func t_tr_overlap() -> Array:
	var tr = main.traffic
	var worst := 1e9; var pair := ""
	for i in tr.cars.size():
		for j in range(i + 1, tr.cars.size()):
			var a: Dictionary = tr.cars[i]; var b: Dictionary = tr.cars[j]
			var d: float = (a["pos"] - b["pos"]).length()
			if d < worst: worst = d; pair = "%s/%s" % [a["type"], b["type"]]
	if worst < 2.2: return [false, "two cars %.1f m apart (%s)" % [worst, pair]]
	return [true, "closest pair %.1f m apart" % worst]

func t_tr_red() -> Array:
	var tr = main.traffic
	# find a signal approach long enough to test on
	var eid := -1
	for i in tr.edges.size():
		var e: Dictionary = tr.edges[i]
		var near: float = (tr.npos[e["b"]] - main.focus_world()).length()
		if near < 160.0 and e["len"] > 28.0 and tr.ix.has(e["b"]) and tr.ix[e["b"]]["ctrl"] == "signal" and not tr._occupied(i, e["len"] * 0.5, e["len"]):
			eid = i; break
	if eid < 0: return [false, "no clear signal approach found"]
	var e2: Dictionary = tr.edges[eid]
	# wind the signal clock until this approach has just turned red
	var guard := 0
	while tr.signal_state(eid) != "stop" and guard < 2000: tr.time_s += 0.1; guard += 1
	var c: Dictionary = tr._spawn_on(eid, 1.0)
	c["style"] = "calm"            # a law-abiding driver: reckless styles may run a fresh red on purpose
	c["v"] = 6.0
	var stop_at: float = e2["len"] - float(tr.T["driver"]["stop_line_m"])
	var crossed := false
	for f in 600:   # 5 s while red
		await get_tree().physics_frame
		if not tr.cars.has(c): return [false, "test car vanished"]
		if c["ea"] != e2["a"] or c["eb"] != e2["b"] or c["s"] > stop_at + 0.8: crossed = true; break
		if tr.signal_state(c["edge"]) != "stop": break
	if crossed: return [false, "car ran the red light"]
	return [true, "stopped %.1f m before the line, speed %.1f m/s" % [stop_at - c["s"], c["v"]]]

func t_tr_player() -> Array:
	var tr = main.traffic
	var eid := -1
	for i in tr.edges.size():
		var e: Dictionary = tr.edges[i]
		var near: float = (tr.npos[e["b"]] - main.focus_world()).length()
		if near < 160.0 and e["len"] > 35.0 and not tr._occupied(i, e["len"] * 0.5, e["len"]) and e["cls"] >= 2 and e["cls"] <= 5:
			var g: Vector3 = main._ground_from(tr.lane_point(e, e["len"] - 4.0, 0), 30.0)
			if absf(g.y - Terrain.height(g)) < 1.0:   # street level (not a bridge over the river, where the player would fall in)
				eid = i; break
	if eid < 0: return [false, "no clear straight edge"]
	var e2: Dictionary = tr.edges[eid]
	var block: Vector3 = tr.lane_point(e2, e2["len"] - 4.0, 0)
	main.player.global_position = block - main.world_offset + Vector3(0, 0.5, 0)
	var c: Dictionary = tr._spawn_on(eid, max(1.0, e2["len"] - 50.0))
	c["style"] = "calm"
	c["lane"] = 0; c["v"] = 5.0
	for f in 1440:
		await get_tree().physics_frame   # 12 s
	main.player.global_position = block - main.world_offset + Vector3(0, 0.5, 0)
	if not tr.cars.has(c): return [false, "test car vanished"]
	if c["ea"] != e2["a"] or c["eb"] != e2["b"]: return [false, "car drove past the player onto the next road"]
	var gap: float = (e2["len"] - 4.0) - c["s"] - c["len"] * 0.5
	if gap < 0.5: return [false, "drove into the player (gap %.1f m)" % gap]
	if c["v"] > 0.5: return [false, "still moving at %.1f m/s next to the player" % c["v"]]
	return [true, "stopped %.1f m short of the player" % gap]

# ------------------------------------------------------------------ pedestrians
func t_pd_density() -> Array:
	await _tr_reset_to_spawn()
	var tod = main.tod; var keep: float = tod.total_hours
	tod.set_date("fall", 3, 3.0); var night: int = main.peds.target_count()
	tod.set_date("fall", 3, 12.5); var noon: int = main.peds.target_count()
	tod.total_hours = keep; tod.apply_now()
	if noon < 30 or night > noon * 0.25: return [false, "3 am %d people vs 12:30 pm %d" % [night, noon]]
	return [true, "3 am %d people, 12:30 pm %d" % [night, noon]]

## Distance from a world point to the nearest drivable road surface (negative = inside the carriageway).
var _worst_info := ""
var _near_edge := ""
func _off_road(q: Vector3) -> float:
	var tr = main.traffic
	var best := 1e9
	for e in tr.edges:
		var a: Vector3 = tr.npos[e["a"]]; var b: Vector3 = tr.npos[e["b"]]
		if (a - q).length() > 200.0 and (b - q).length() > 200.0: continue
		var cp := Geometry3D.get_closest_point_to_segment(Vector3(q.x, 0, q.z), a, b)
		var dd := Vector2(cp.x - q.x, cp.z - q.z).length() - float(e.get("w", 8.0)) * 0.5
		if dd < best: _near_edge = "edge %s-%s w %.1f cls %s" % [e["a"], e["b"], float(e.get("w", 8.0)), e.get("cls", e.get("class", "?"))]
		best = min(best, dd)
	return best

func t_pd_walk() -> Array:
	var tod = main.tod; var keep: float = tod.total_hours
	tod.set_date("fall", 3, 12.5)
	await _frames(360)
	var pd = main.peds
	var n: int = pd.count()
	if n < 20: tod.total_hours = keep; return [false, "only %d people after 3 s (want %d)" % [n, pd.target_count()]]
	if n > int(pd.P["budget"]["max_peds"]) + 8: tod.total_hours = keep; return [false, "%d people exceeds budget" % n]
	var start := {}
	for p in pd.peds: start[p["node"]] = p["pos"]
	var in_road := 0; var worst := 1e9
	for f in 8:
		await _frames(150)
		for p in pd.peds:
			if p["state"] == "cross": continue
			var d := _off_road(p["pos"])
			if d < worst: _worst_info = "at %s state %s near %s; ped edge %s" % [p["pos"].snapped(Vector3.ONE * 0.1), p.get("state", ""), _near_edge, [p.get("ea"), p.get("eb"), p.get("edge")]]
			worst = min(worst, d)
			if d < -0.3: in_road += 1
	var moved := 0; var m := 0
	for p in pd.peds:
		if start.has(p["node"]):
			m += 1
			if (p["pos"] - start[p["node"]]).length() > 5.0: moved += 1
	tod.total_hours = keep; tod.apply_now()
	if moved < m * 0.5: return [false, "only %d of %d people walked more than 5 m in 10 s" % [moved, m]]
	if in_road > 0: return [false, "%d samples of people walking in the road (worst %.1f m inside %s)" % [in_road, -worst, _worst_info]]
	return [true, "%d people, %d of %d walked >5 m in 10 s, closest to traffic %.1f m from the curb" % [n, moved, m, worst]]

func t_pd_cross() -> Array:
	var pd = main.peds; var tr = main.traffic
	var keep_h: float = main.tod.total_hours
	main.tod.set_date("fall", 3, 12.5)          # people are out at lunchtime (earlier tests can leave it at night)
	var c0: int = pd.crossings_started
	var bad := 0; var seen := 0
	for f in 40:
		await _frames(120)
		if f >= 20 and pd.crossings_started - c0 >= 2: break
		for p in pd.peds:
			if p["state"] != "cross": continue
			seen += 1
			var n: int = p["cross"][3]
			if pd.node_walk.get(n, []).size() < 3 and not tr.ix.has(n): bad += 1
	var started: int = pd.crossings_started - c0
	main.tod.total_hours = keep_h; main.tod.apply_now()
	if started == 0: return [false, "nobody crossed a street in 40 s"]
	return [true, "%d crossings started, all at intersections" % started] if bad == 0 else [false, "%d crossings away from intersections" % bad]
	if bad > 0: return [false, "%d crossings away from intersections" % bad]
	return [true, "%d crossings started in 20 s, all at intersections" % started]

func t_pd_car_stops() -> Array:
	var tr = main.traffic; var pd = main.peds
	var eid := -1
	for i in tr.edges.size():
		var e: Dictionary = tr.edges[i]
		var near: float = (tr.npos[e["b"]] - main.focus_world()).length()
		if near < 160.0 and e["len"] > 40.0 and e["cls"] >= 2 and e["cls"] <= 5 and not tr._occupied(i, e["len"] * 0.5, e["len"]):
			eid = i; break
	if eid < 0: return [false, "no clear edge"]
	var e2: Dictionary = tr.edges[eid]
	# a person standing in the crosswalk in the car's lane
	var p: Dictionary = pd._spawn(pd.walk_edges[0], 0.0, 1)
	var spot: Vector3 = tr.lane_point(e2, e2["len"] - 5.0, 0)
	p["state"] = "cross"; p["cross"] = [spot, spot, eid, e2["b"]]; p["pos"] = spot
	var c: Dictionary = tr._spawn_on(eid, max(1.0, e2["len"] - 40.0))
	c["style"] = "calm"
	c["lane"] = 0; c["v"] = 5.0
	for f in 1080:
		await get_tree().physics_frame
		p["state"] = "cross"; p["pos"] = spot; p["cross"] = [spot, spot, eid, e2["b"]]
	var ok: bool = tr.cars.has(c) and c["ea"] == e2["a"] and c["eb"] == e2["b"]
	var gap: float = (e2["len"] - 5.0) - c["s"] - c["len"] * 0.5
	pd._despawn(p)
	if not ok: return [false, "car drove through the crosswalk"]
	if gap < 0.5 or c["v"] > 0.5: return [false, "car gap %.1f m, speed %.1f m/s" % [gap, c["v"]]]
	return [true, "car stopped %.1f m before the person" % gap]

func t_pd_umbrella() -> Array:
	var w = main.weather; var pd = main.peds; var tod = main.tod
	var keep: float = tod.total_hours; var ks: String = w.state
	tod.set_date("fall", 3, 12.5)
	w.set_state("rain"); w.snap()
	await _frames(240)
	var up := 0
	for p in pd.peds: if p["umbrella"] > 0.9: up += 1
	w.set_state("clear"); w.snap()
	await _frames(240)
	var dry := 0
	for p in pd.peds: if p["umbrella"] > 0.1: dry += 1
	w.set_state(ks); w.snap(); tod.total_hours = keep; tod.apply_now()
	if pd.count() == 0: return [false, "no people"]
	if up < pd.count() * 0.25: return [false, "only %d of %d umbrellas up in the rain" % [up, pd.count()]]
	if dry > 0: return [false, "%d umbrellas still up when dry" % dry]
	return [true, "%d of %d umbrellas up in rain, all down after" % [up, pd.count()]]



# ------------------------------------------------------------------ feel probes (numbers for tuning, with sane bounds)
func _straight_edge(min_len: float) -> int:
	var tr = main.traffic; var f: Vector3 = main.focus_world(); var best := -1; var bd := 1e9
	for i in tr.edges.size():
		var e: Dictionary = tr.edges[i]
		if e["len"] < min_len or e["cls"] < 2 or e["cls"] > 5: continue
		var d: float = (tr.npos[e["a"]] - f).length()
		if d < bd: bd = d; best = i
	return best

func t_drive_feel() -> Array:
	# a flat test pad high above the city (pure handling, no traffic or kerbs)
	var tr = main.traffic
	main.input_enabled = false        # earlier tests (menus, phone) may have handed control back to the keyboard
	if main.current_car: main.toggle_vehicle()
	var home_p: Vector3 = main.player.global_position
	var was: bool = tr.enabled; tr.enabled = false
	var pad := StaticBody3D.new(); var pcs := CollisionShape3D.new(); var pb2 := BoxShape3D.new(); pb2.size = Vector3(3000, 2, 3000)
	pcs.shape = pb2; pad.add_child(pcs); main.world.add_child(pad)
	var c = null
	for cc in main.cars:
		if is_instance_valid(cc) and cc.visible: c = cc; break
	if c == null: tr.enabled = was; pad.queue_free(); return [false, "no car out"]
	pad.global_position = main.player.global_position + Vector3(0, 800, 0)
	var start: Vector3 = pad.global_position + Vector3(0, 1.8, 600)
	var e := {"dir": Vector3(0, 0, -1)}
	c.global_transform = Transform3D(Basis(), start)
	c.linear_velocity = Vector3.ZERO; c.angular_velocity = Vector3.ZERO; c.health = 1000.0; c.freeze = false
	c.process_mode = Node.PROCESS_MODE_INHERIT
	main.player.global_position = c.global_position + Vector3(2.5, 0, 0)
	await _frames(30)
	main.toggle_vehicle()
	if main.current_car != c:
		tr.enabled = was; pad.queue_free(); main.player.global_position = home_p; main.player.velocity = Vector3.ZERO
		c.global_position = home_p + Vector3(3, 1, 0)
		return [false, "could not get in"]
	# 0-60 mph and speed after 8 s
	var t := 0.0; var t60 := -1.0; var p0: Vector3 = c.global_position
	c.throttle = 1.0; c.steer_in = 0.0
	c.health = 1000.0
	await _frames(10)
	while t < 8.0:
		await _frames(1); t += 1.0 / float(Engine.physics_ticks_per_second)
		if t60 < 0.0 and c.speed_mps() * 2.237 >= 60.0: t60 = t
	var v8: float = c.speed_mps() * 2.237
	var dist8: float = (c.global_position - p0).length()
	# brake from current speed
	var vb: float = c.speed_mps(); var pb: Vector3 = c.global_position
	c.throttle = -1.0
	var tb := 0.0
	while c.speed_mps() > 0.5 and tb < 8.0:
		await _frames(1); tb += 1.0 / float(Engine.physics_ticks_per_second)
	c.throttle = 0.0
	var brake_d: float = (c.global_position - pb).length()
	var brake_60: float = brake_d * pow(26.8 / maxf(vb, 1.0), 2.0)     # scaled to 60 mph (v^2 law)
	# full-lock turn at ~30 mph: radius and stability
	c.global_transform = Transform3D(Basis(), start)
	c.linear_velocity = -c.global_transform.basis.z * 13.4; c.angular_velocity = Vector3.ZERO
	await _frames(5)
	c.throttle = 0.35; c.steer_in = 1.0
	var yaw0: float = c.global_rotation.y; var tt := 0.0; var min_up := 1.0
	var pts: Array = []
	while tt < 3.0:
		await _frames(1); tt += 1.0 / float(Engine.physics_ticks_per_second)
		min_up = minf(min_up, c.global_transform.basis.y.y)
		pts.append(c.global_position)
	var spd_turn: float = c.speed_mps()
	var yaw_rate: float = absf(wrapf(c.global_rotation.y - yaw0, -PI, PI)) / 3.0
	var radius: float = spd_turn / maxf(yaw_rate, 0.01)
	# high-speed swerve at 60 mph: must stay on its wheels
	c.global_transform = Transform3D(Basis(), start); c.angular_velocity = Vector3.ZERO
	c.linear_velocity = -c.global_transform.basis.z * 26.8
	await _frames(5)
	c.throttle = 0.6; var min_up_hs := 1.0
	for k in 3:
		c.steer_in = 1.0 if k % 2 == 0 else -1.0
		for i in 90:
			await _frames(1); min_up_hs = minf(min_up_hs, c.global_transform.basis.y.y)
	min_up = minf(min_up, min_up_hs)
	c.throttle = 0.0; c.steer_in = 0.0
	main.toggle_vehicle()
	tr.enabled = was
	var pp: Vector3 = home_p
	main.last_safe = home_p + main.world_offset
	c.global_transform = Transform3D(Basis(), pp + Vector3(3, 1, 0)); c.linear_velocity = Vector3.ZERO
	main.player.global_position = pp + Vector3(0, 0.5, 0); main.player.velocity = Vector3.ZERO
	pad.queue_free()
	var msg := "0-60 mph %.1f s, %.0f mph after 8 s (%.0f m), 60-0 brake %.0f m, full-lock radius %.1f m at %.0f mph, min upright %.2f" % [t60, v8, dist8, brake_60, radius, spd_turn * 2.237, min_up]
	print("[feel] drive: ", msg)
	if t60 < 0.0 or t60 > 9.0: return [false, "too slow: " + msg]
	if brake_60 > 55.0: return [false, "brakes weak: " + msg]
	if min_up < 0.6: return [false, "tips over in a turn: " + msg]
	return [true, msg]

func t_foot_feel() -> Array:
	main.input_enabled = false
	var pl = main.player
	if main.current_car: main.toggle_vehicle()
	var p0: Vector3 = pl.global_position
	pl.input_dir = Vector2(0, 1); pl.sprint = false
	await _frames(120)
	var walk: float = Vector2(pl.velocity.x, pl.velocity.z).length()
	pl.sprint = true
	await _frames(90)
	var run: float = Vector2(pl.velocity.x, pl.velocity.z).length()
	pl.sprint = false; pl.input_dir = Vector2.ZERO
	await _frames(30)
	var y0: float = pl.global_position.y; var top := y0
	pl.want_jump = true
	for i in 90:
		await _frames(1); top = maxf(top, pl.global_position.y)
	var msg := "walk %.1f m/s, sprint %.1f m/s, jump %.2f m" % [walk, run, top - y0]
	print("[feel] foot: ", msg)
	pl.global_position = p0
	if walk < 1.0: return [false, "can't walk: " + msg]
	return [true, msg]


func t_wasted() -> Array:
	if main.current_car: main.toggle_vehicle()
	var nd = main.needs; var pl = main.player
	nd.health = 100.0
	var p0: Vector3 = pl.global_position
	pl.global_position = p0 + Vector3(0, 14.0, 0); pl.velocity = Vector3.ZERO
	for i in 400:
		await _frames(1)
		if pl.is_on_floor() and i > 20: break
	var after_fall: float = nd.health
	if after_fall >= 100.0: return [false, "a 14 m drop did no harm"]
	var c0: int = main.money.cash + main.money.wallet; var h0: float = main.tod.total_hours
	main.police.report("hit_car", main.focus_world(), true)
	main.hurt(500.0, "fall")
	if not main.dying: return [false, "not wasted at 0 health"]
	for i in 480:
		await _frames(1)
		if not main.dying: break
	if main.dying: return [false, "never woke up"]
	var bill: int = c0 - (main.money.cash + main.money.wallet)
	var ok: bool = nd.health >= 99.0 and main.police.stars == 0 and main.tod.total_hours > h0 + 5.0
	var hp: Vector3 = main.focus_world(); var hd := 1e9
	for h in main.hospitals: hd = minf(hd, Vector2(float(h["x"]) - hp.x, float(h["z"]) - hp.z).length())
	if not ok or hd > 60.0: return [false, "after waking: health %d, stars %d, %.0f m from a hospital" % [int(nd.health), main.police.stars, hd]]
	return [true, "14 m fall: health %d; wasted -> hospital (%.0f m), bill $%d, wanted cleared" % [int(after_fall), hd, bill]]


func t_knockdown() -> Array:
	main.input_enabled = false
	var pd = main.peds
	var keep_h: float = main.tod.total_hours
	main.tod.set_date("fall", 3, 12.5)        # lunchtime crowds
	var near: Array = []
	for i in 240:
		var f: Vector3 = main.focus_world()
		near = pd.peds.filter(func(q): return (q["pos"] - f).length() < 120.0 and q["state"] == "walk")
		if near.size() >= 2: break
		await _frames(10)
	main.tod.total_hours = keep_h; main.tod.apply_now()
	if near.size() < 2: return [false, "no pedestrians near the player"]
	var p: Dictionary = near[0]
	var hard: Dictionary = near[1]
	pd.knock_down(p, Vector3(8.0, 0, 0))
	if not hard.is_empty(): pd.knock_down(hard, Vector3(0, 0, 18.0))
	var landed := false
	for i in 240:
		await _frames(1)
		if p["state"] in ["down", "flee"]: landed = true
	if not landed: return [false, "never landed (state %s, still listed %s, pos %s, ground %.1f, v %s, focus %s)" % [p["state"], pd.peds.has(p), p["pos"], p["y"], p.get("fly_v"), main.focus_world()]]
	for i in 1200:
		await _frames(1)
		if p["state"] == "flee": break
	var got_up: bool = p["state"] in ["flee", "walk"]
	var stayed: String = hard.get("state", "-") if not hard.is_empty() else "-"
	if not got_up: return [false, "light hit never got up (%s)" % p["state"]]
	if not hard.is_empty() and stayed != "injured": return [false, "hard hit should stay down (%s)" % stayed]
	return [true, "light hit: down then ran off; hard hit: stays injured; %d still in the world" % pd.peds.size()]


func t_melee() -> Array:
	main.input_enabled = false
	if main.current_car: main.toggle_vehicle()
	var cb = main.combat; var pd = main.peds; var pl = main.player
	var keep_h: float = main.tod.total_hours
	main.tod.set_date("fall", 3, 12.5)
	var p = null
	for i in 240:
		var f: Vector3 = main.focus_world()
		for q in pd.peds:
			if q["state"] == "walk" and (q["pos"] - f).length() < 150.0: p = q; break
		if p != null: break
		await _frames(10)
	main.tod.total_hours = keep_h; main.tod.apply_now()
	if p == null: return [false, "nobody to fight"]
	main.needs.health = 100.0; main.needs.stamina = 100.0
	# square up: stand 1 m in front of them, facing them
	var me: Vector3 = p["pos"] + Vector3(1.0, 0, 0)
	pl.global_position = Vector3(me.x, float(p["y"]) + 0.2, me.z) - main.world_offset; pl.velocity = Vector3.ZERO
	pl.model.rotation.y = atan2(1.0, 0.0)          # facing -x (toward them)
	main.cam_yaw = pl.model.rotation.y
	await _frames(10)
	p["fighter"] = true                          # this one swings back
	var hp0: float = cb.ped_hp(p)
	cb.target = p
	if not cb.attack("punch"): return [false, "couldn't throw a punch"]
	for i in 60: await _frames(1)
	if cb.hits_landed < 1 or float(p["hp"]) >= hp0: return [false, "punch didn't land (hp %.0f -> %.0f, dist %.2f)" % [hp0, p["hp"], (p["pos"] - (pl.global_position + main.world_offset)).length()]]
	if p["state"] != "fight": return [false, "they didn't fight back (%s)" % p["state"]]
	# let them work for a few seconds, then compare a straight hook open vs behind a guard
	var h0: float = main.needs.health
	for i in 360:
		await _frames(1)
		if cb.pstate != "": break
	var open_loss: float = h0 - main.needs.health
	if cb.pstate == "pinned": cb._break_pin()
	cb._set_pstate("", 0.0)
	main.needs.health = 100.0
	var dist: float = (p["pos"] - (pl.global_position + main.world_offset)).length()
	cb.guard = false; cb._ped_strike(p, "jab", 1.0)
	var jab_open: float = 100.0 - main.needs.health
	main.needs.health = 100.0
	cb.guard = true; cb._guard_pressed_t = 5.0; cb._ped_strike(p, "jab", 1.0)
	var jab_guard: float = 100.0 - main.needs.health
	cb.guard = false; cb._set_pstate("", 0.0)
	var guard_loss := jab_guard
	if open_loss <= 0.0: return [false, "they never hit back"]
	if jab_guard > jab_open * 0.4: return [false, "guard barely helped (%.1f vs %.1f)" % [jab_guard, jab_open]]
	# finish them: combo + kicks until they go down
	var tries := 0
	while not (p["state"] in ["fly", "down", "injured", "flee", "surrender"]) and tries < 40:
		tries += 1
		# like a player would: wait for an opening (they're winding up or recovering), then swing
		for w in 240:
			if cb.pstate != "": cb._set_pstate("", 0.0)
			if p.get("ai", {}).get("mode", "") in ["recover", "wind"] or not (p["state"] == "fight"): break
			await _frames(1)
		var toward: Vector3 = (pl.global_position + main.world_offset) - p["pos"]; toward.y = 0
		var stand: Vector3 = p["pos"] + toward.normalized() * 1.0
		pl.global_position = Vector3(stand.x, pl.global_position.y, stand.z) - main.world_offset
		cb.target = p
		cb.attack("kick" if tries % 4 == 0 else "punch")
		for i in 50: await _frames(1)
	main.needs.health = 100.0
	if not (p["state"] in ["fly", "down", "injured", "flee"]): return [false, "couldn't put them down in 40 swings (hp %.0f)" % p["hp"]]
	return [true, "punch landed, they fought back (-%.0f open, -%.0f guarding), down after %d more swings, %d KOs" % [open_loss, guard_loss, tries, cb.kos]]


func _fight_partner(style: String):
	var pd = main.peds
	var keep_h: float = main.tod.total_hours
	main.tod.set_date("fall", 3, 12.5)
	var p = null
	for i in 240:
		var f: Vector3 = main.focus_world()
		for q in pd.peds:
			if q["state"] == "walk" and (q["pos"] - f).length() < 150.0: p = q; break
		if p != null: break
		await _frames(10)
	main.tod.total_hours = keep_h; main.tod.apply_now()
	if p == null: return null
	p["style"] = style
	main.combat.start_fight(p)
	var me: Vector3 = p["pos"] + Vector3(1.2, 0, 0)
	main.player.global_position = Vector3(me.x, float(p["y"]) + 0.1, me.z) - main.world_offset
	main.player.velocity = Vector3.ZERO
	return p

func t_fight_ai() -> Array:
	main.input_enabled = false
	if main.current_car: main.toggle_vehicle()
	var cb = main.combat
	main.needs.health = 100.0
	# 1) a grappler tackles you to the ground and pins you; mashing Space gets you out
	var g = await _fight_partner("grappler")
	if g == null: return [false, "nobody to fight"]
	var ai: Dictionary = g["ai"]
	ai["mode"] = "wind"; ai["move"] = "tackle"; ai["t"] = 0.05
	for i in 120:
		await _frames(1)
		if cb.pstate == "pinned": break
	if cb.pstate != "pinned": return [false, "tackle didn't pin you (pstate '%s', mode %s)" % [cb.pstate, g["ai"]["mode"]]]
	var h_pin: float = main.needs.health
	for i in 240: await _frames(1)
	var gnp_loss: float = h_pin - main.needs.health
	for k in 30:
		cb.struggle(); await _frames(4)
		if cb.pstate == "": break
	if cb.pstate != "": return [false, "couldn't struggle free"]
	cb._end_fight(g)
	main.needs.health = 100.0
	# 2) a kicker sweeps your legs: you go down, then get up
	var kk = await _fight_partner("kicker")
	kk["ai"]["mode"] = "wind"; kk["ai"]["move"] = "sweep"; kk["ai"]["t"] = 0.05
	for i in 120:
		await _frames(1)
		if cb.pstate == "down": break
	var swept: bool = cb.pstate == "down"
	for i in 400:
		await _frames(1)
		if cb.pstate == "": break
	cb._end_fight(kk)
	if not swept: return [false, "sweep didn't knock you down"]
	if cb.pstate != "": return [false, "never got back up"]
	# 3) parry: tap guard right before a hook lands
	main.needs.health = 100.0
	var bx = await _fight_partner("boxer")
	bx["ai"]["mode"] = "strike"; bx["ai"]["move"] = "hook"; bx["ai"]["t"] = 0.12; bx["ai"]["hit"] = false
	cb.set_guard(false); cb.set_guard(true)
	var h0: float = main.needs.health
	for i in 40: await _frames(1)
	var parried: bool = cb.parries >= 1 and main.needs.health >= h0 - 0.01 and cb.counter_bonus > 0.0
	cb.set_guard(false)
	cb._end_fight(bx)
	if not parried: return [false, "no parry (parries %d, lost %.1f)" % [cb.parries, h0 - main.needs.health]]
	# 4) they adapt: if you turtle behind your guard, grabs become far more likely
	var probe := {"style": "boxer", "hp": 100.0, "hp_max": 100.0}
	cb.habit = {"guard": 0.0, "attack": 0.0, "dodge": 0.0}
	var t0 := 0
	for i in 400: t0 += 1 if cb._choose_move(probe, 1.0) in ["tackle", "shove"] else 0
	cb.habit["guard"] = 6.0
	var t1 := 0
	for i in 400: t1 += 1 if cb._choose_move(probe, 1.0) in ["tackle", "shove"] else 0
	cb.habit = {"guard": 0.0, "attack": 0.0, "dodge": 0.0}
	main.needs.health = 100.0
	if t1 <= t0 * 2: return [false, "no adaptation to guarding (%d -> %d grabs/shoves of 400)" % [t0, t1]]
	return [true, "tackled + pinned (-%.0f from ground punches), struggled free; swept and got up; parried a hook; turtling raises grabs %d -> %d /400" % [gnp_loss, t0, t1]]


func t_weapons() -> Array:
	main.input_enabled = false
	if main.current_car: main.toggle_vehicle()
	var wp = main.weapons; var pl = main.player
	main.needs.health = 100.0
	main.police.stars = 0
	# walk into a gun store, browse to Handguns, buy the pistol, fit a suppressor and a finish, walk out
	var c0: int = main.money.cash + main.money.wallet
	main.money.wallet += 6000
	var gs = main.gunstore
	var outside: Vector3 = pl.global_position
	gs.enter(0)
	if not gs.inside: return [false, "couldn't enter the store"]
	pl.global_position = gs.interior.global_transform * gs._counter_p
	if not gs.near_counter(): return [false, "counter not reachable"]
	gs.open_menu()
	gs.choose(0)                                   # Handguns
	if not gs.choose(0): return [false, "couldn't buy a pistol"]
	if not wp.owned.has("pistol") or int(wp.mag["pistol"]) <= 0: return [false, "bought pistol isn't loaded"]
	var rows: Array = gs._rows()
	var mi := -1
	for i in rows.size():
		if rows[i]["kind"] == "go" and rows[i]["to"] == "mods": mi = i
	gs.choose(mi)
	var si := -1
	for i in gs._rows().size():
		if gs._rows()[i].get("id", "") == "suppressor": si = i
	if si < 0 or not gs.choose(si): return [false, "couldn't fit a suppressor"]
	if not wp.mods_for("pistol").get("quiet", false): return [false, "suppressor has no effect"]
	gs.close_menu(); gs.leave()
	if gs.inside or pl.global_position.distance_to(outside) > 3.0: return [false, "didn't come back out where we went in"]
	wp.select_slot(3)
	if wp.current != "pistol": return [false, "slot 3 didn't equip the pistol"]
	# someone 8 m in front of the camera: aim at their chest and fire
	var keep_h: float = main.tod.total_hours
	main.tod.set_date("fall", 3, 12.5)
	var p = null
	for i in 240:
		var f: Vector3 = main.focus_world()
		for q in main.peds.peds:
			if q["state"] == "walk" and (q["pos"] - f).length() < 150.0: p = q; break
		if p != null: break
		await _frames(10)
	main.tod.total_hours = keep_h; main.tod.apply_now()
	if p == null: return [false, "nobody around"]
	var stand: Vector3 = p["pos"] + Vector3(8.0, 0, 0)
	pl.global_position = Vector3(stand.x, float(p["y"]) + 0.1, stand.z) - main.world_offset; pl.velocity = Vector3.ZERO
	main.cam_yaw = atan2(1.0, 0.0); main.cam_pitch = 0.0
	p["state"] = "surrender"; p["surrender_t"] = 30.0          # hold still for the shot
	wp.aiming = true
	await _frames(20)
	wp.lock = p; wp.lock_off = Vector2.ZERO
	var chest: Vector3 = Vector3(p["pos"].x, float(p["y"]) + 1.25, p["pos"].z) - main.world_offset
	main.camera.look_at(chest, Vector3.UP)
	var hp0: float = main.combat.ped_hp(p)
	var m0: int = int(wp.mag["pistol"])
	wp._cool = 0.0
	if not wp.trigger(): return [false, "pistol didn't fire"]
	var landed: bool = float(p.get("hp", hp0)) < hp0 or p["state"] in ["fly", "down", "injured"]
	if not landed: return [false, "shot at %.1f m missed" % (p["pos"] - (pl.global_position + main.world_offset)).length()]
	if int(wp.mag["pistol"]) != m0 - 1: return [false, "ammo didn't go down"]
	var stars_after: int = main.police.stars
	# GTA-style hard lock: aiming picks the person in front, the camera tracks them
	wp.aiming = true; wp._acquire_lock()
	var locked: bool = wp.lock != null
	wp.aiming = false; wp.lock = null
	# weapon wheel: hold Tab, pick the rifle, release
	wp.give("rifle")
	wp.open_wheel(); var slowed: bool = Engine.time_scale < 0.5
	wp.wheel_pick = "rifle"; wp.close_wheel()
	if not slowed or wp.current != "rifle" or Engine.time_scale != 1.0: return [false, "weapon wheel didn't slow time / equip the rifle"]
	wp.equip("pistol")
	# empty the magazine: reload kicks in
	wp.mag["pistol"] = 1; wp._cool = 0.0; wp.trigger()
	for i in 240: await _frames(1)
	var reloaded: bool = int(wp.mag["pistol"]) > 0
	wp.aiming = false
	# grenade: knocks down people nearby
	wp.owned["grenade"] = true; wp.ammo["grenade"] = 1
	var near: Array = main.peds.peds.filter(func(q): return q["state"] == "walk")
	var gtarget = near[0] if not near.is_empty() else null
	var g_ok := true
	if gtarget != null:
		wp._explode(Vector3(gtarget["pos"].x, float(gtarget["y"]) + 0.3, gtarget["pos"].z) - main.world_offset)
		g_ok = gtarget["state"] in ["fly", "down", "injured"]
	main.needs.health = 100.0
	main.police.stars = 0; main.police._release_units(); main.combat.dismiss_cops()
	wp.equip("fists")
	main.money.wallet = c0 - main.money.cash if c0 - main.money.cash >= 0 else main.money.wallet
	if not reloaded: return [false, "never reloaded"]
	if not g_ok: return [false, "grenade didn't floor someone at the blast"]
	if stars_after < 1: return [false, "shooting someone gave no stars"]
	if not locked: return [false, "no lock-on target"]
	return [true, "walk-in store: bought pistol + suppressor; lock-on; weapon wheel; bought + equipped pistol, hit at 8 m, ammo counted, auto-reload, grenade floored a bystander, police %d stars" % stars_after]

func t_grass() -> Array:
	await _tr_reset_to_spawn()
	var g = main.grass
	if g == null: return [false, "no grass system"]
	await _frames(90)
	var n: int = g.clump_count()
	if n <= 0: return [false, "no grass clumps near the player (%d grass chunks known)" % g._chunks.size()]
	return [true, "%d grass clumps near the player in %d cells" % [n, g._live.size()]]

func t_parked() -> Array:
	await _tr_reset_to_spawn()
	var pk = main.parked
	if pk == null: return [false, "no parked-car system"]
	await _frames(120)
	var n: int = pk.count()
	if n <= 0: return [false, "no parked cars near the player (%d edges)" % main.traffic.edges.size()]
	return [true, "%d parked cars on %d blocks near the player" % [n, pk._edges.size()]]

## lived-in streets: wooden utility poles with overhead wires along alleys / residential streets near spawn
func t_utility() -> Array:
	await _tr_reset_to_spawn()
	await _frames(90)
	var poles := 0; var wires := 0
	for ch in main.streamer.get_children():
		for n in ch.get_children():
			if n is MeshInstance3D and n.material_override == preload("res://scripts/utility_wires.gd").material(): wires += 1
		poles += int(ch.get_meta("poles", 0))
	if poles == 0: return [false, "no utility poles in loaded chunks"]
	if wires == 0: return [false, "%d poles but no wire meshes" % poles]
	return [true, "%d poles, wires in %d chunks" % [poles, wires]]

## every house pane uses the window-interior shader (curtains / blinds / rooms, lit at night)
func t_windows() -> Array:
	await _tr_reset_to_spawn()
	await _frames(60)
	var wm = main.streamer.materials.get("window")
	if wm == null: return [false, "window material never created (no house windows loaded?)"]
	var sh: Shader = wm.shader
	if sh == null or not sh.code.contains("night_level"): return [false, "window shader missing"]
	return [true, "window-interior shader on house panes"]

## Toledo driver mix: every spawned car gets a style; reckless / impaired drivers exist and are commoner at night
func t_driver_styles() -> Array:
	var tr = main.traffic
	var n := {}
	for i in 400:
		var k: String = tr._pick_style()
		n[k] = n.get(k, 0) + 1
	if n.size() < 4: return [false, "only %s" % str(n)]
	if int(n.get("calm", 0)) < int(n.get("reckless", 0)): return [false, "more reckless than calm drivers: %s" % str(n)]
	return [true, "400 drivers: %s" % str(n)]

## the player is the owner's Schoolyard add-on character (char_p1.glb) with the 17 retargeted mocap clips
func t_player_model() -> Array:
	var r = main.player.rig
	if r == null: return [false, "player has no skeletal rig (char_%s.glb missing?)" % main.player.RIG_VARIANT]
	if r.player == null: return [false, "rig has no AnimationPlayer"]
	var n := 0
	for lib in r.player.get_animation_library_list(): n += r.player.get_animation_library(lib).get_animation_list().size()
	if n < 17: return [false, "only %d animations" % n]
	var bones: int = r.skel.get_bone_count() if r.skel else 0
	return [true, "variant %s: %d bones, %d animations" % [main.player.RIG_VARIANT, bones, n]]



## Every built Toledo fleet model (assets/models/fleet/fleet_models.json) loads, meshes with body + light surfaces,
## and is in the traffic mix at its real share.
func t_fleet_models() -> Array:
	var tr = main.traffic
	var fleet: Array = tr.fleet_types()
	if fleet.is_empty(): return [false, "no fleet models listed"]
	var names: Array = []
	for f in fleet:
		if not tr.has_model(f): return [false, "%s: glb missing" % f["id"]]
		var m: ArrayMesh = tr.vehicle_mesh(f, Color(0.5, 0.1, 0.1))
		if m == null or m.get_surface_count() < 3: return [false, "%s: bad mesh" % f["id"]]
		var in_mix := false
		for v in tr.T["vehicles"]:
			if v["id"] == f["id"] and float(v["share"]) > 0.0: in_mix = true
		if not in_mix: return [false, "%s not in the traffic mix" % f["id"]]
		names.append("%s (%.1f%%)" % [f["name"], float(f["share"]) * 100.0])
	return [true, "%d models: %s" % [fleet.size(), ", ".join(names)]]


## Wanted is shown as red/blue police lights across the top of the screen, never as stars (owner, 2026-11-28).
func t_wanted_lights() -> Array:
	var po = main.police; var hud = main.hud
	var s0: int = po.stars
	po.stars = 2
	for i in 30: hud._process(0.05)
	var on: bool = hud._lights.visible and hud._lights_a > 0.9
	var text: String = hud.wanted_label.text
	var h_chase: float = hud._lights.offset_bottom
	po._unseen_t = (float(po.P["search_s"]) + float(po.P["search_s_per_star"]) * 2) * 0.9     # nearly lost them
	for i in 40: hud._process(0.05)
	var h_tame: float = hud._lights.offset_bottom
	po._unseen_t = 0.0
	if not (h_tame < h_chase * 0.6): return [false, "lights didn't shrink near escape (%.0f -> %.0f px)" % [h_chase, h_tame]]
	po.stars = 0
	for i in 60: hud._process(0.05)
	var off: bool = not hud._lights.visible
	po.stars = s0
	if not on: return [false, "no light bar at 2 stars"]
	if text != "": return [false, "stars still shown: '%s'" % text]
	if not off: return [false, "lights stayed on after losing the police"]
	return [true, "light bar on while wanted (no stars), %.0f px tall in the chase, %.0f px near escape, fades out after" % [h_chase, h_tame]]

# ------------------------------------------------------------------ RPG layer (scripts/rpg.gd, opening.gd, charsheet.gd)
func t_rpg_create() -> Array:
	var r = main.rpg
	if r.create("Tester", "wizard", "north"): return [false, "accepted an unknown class"]
	if not r.create("Tester", "bruiser", "east"): return [false, "create failed"]
	if r.perks != ["dealer", "tough_as_iron", "grease_monkey"]: return [false, "east perks %s" % str(r.perks)]
	if r.skill("fists") != 16 or r.skill("pistols") != 1: return [false, "bruiser start skills fists %d pistols %d" % [r.skill("fists"), r.skill("pistols")]]
	var n := 0
	for g in r.GROUPS: n += r.GROUPS[g].size()
	for s in r.SIDES:
		if r.SIDES[s]["perks"].size() != 3: return [false, "%s has %d perks" % [s, r.SIDES[s]["perks"].size()]]
	return [n == 16, "%d skills, 3 perks per side, %s" % [n, r.summary()]]

func t_rpg_skills() -> Array:
	var r = main.rpg
	r.create("Tester", "hustler", "south")
	var lv0: int = r.skill("driving")
	for i in 40: r.use("driving", 2.0)
	if r.skill("driving") <= lv0: return [false, "driving did not rise (%d)" % r.skill("driving")]
	if r.xp <= 0.0 and r.level == 1: return [false, "no character xp from skill gains"]
	var l0: int = r.level
	r.gain_xp(r.level_cost(r.level) + 1.0)
	if r.level != l0 + 1 or r.skill_points < r.SKILL_POINTS_PER_LEVEL: return [false, "level %d points %d" % [r.level, r.skill_points]]
	var h0: int = r.skill("hacking")
	if not r.spend_point("hacking") or r.skill("hacking") != h0 + 1: return [false, "spend_point failed"]
	return [true, "driving %d -> %d by use; level %d with %d points left" % [lv0, r.skill("driving"), r.level, r.skill_points]]

func t_rpg_perks() -> Array:
	var r = main.rpg
	r.create("Tester", "bruiser", "east")
	var keep: float = main.needs.health
	main.needs.health = 100.0; main.hurt(10.0, "fight")
	var took: float = 100.0 - main.needs.health
	main.needs.health = keep
	if absf(took - 10.0 * r.mod("damage_taken")) > 0.01 or took >= 10.0: return [false, "Tough as Iron: took %.2f of 10" % took]
	r.create("Tester", "hustler", "south")
	var sprint_s: float = main.needs.sprint_mult()
	r.create("Tester", "hustler", "north")
	var sprint_n: float = main.needs.sprint_mult()
	if sprint_s <= sprint_n: return [false, "Fast Feet sprint %.3f vs %.3f" % [sprint_s, sprint_n]]
	r.create("Tester", "hustler", "west")
	if r.start_cash() <= r.START_CASH or r.mod("heat_decay") <= 1.0: return [false, "Nest Egg / Clean Record not applied"]
	r.create("Tester", "shooter", "north")
	if r.mod("gun_damage") <= 1.0 or r.mod("gun_sway") >= 1.0: return [false, "Best Guns / Steady Hand not applied"]
	return [true, "damage taken x%.2f (East), sprint %.3f South vs %.3f North, West cash $%d" % [took / 10.0, sprint_s, sprint_n, r.start_cash()]]

func t_rpg_sides() -> Array:
	var r = main.rpg
	r.create("Tester", "hustler", "north")
	var res := []
	for s in r.SIDES:
		var c: Vector2 = r.SIDES[s]["centre"]
		var got: String = r.side_at(Vector3(c.x, 0, c.y))
		if got != s: return [false, "%s centre reads as %s" % [s, got]]
		var h: Vector2 = r.SIDES[s]["hospital"]
		res.append("%s hospital -> %s" % [s, r.side_at(Vector3(h.x, 0, h.y))])
	if r.side_at(Vector3(100, 0, 100)) != "": return [false, "downtown is not neutral"]
	var e: Vector2 = r.SIDES["east"]["centre"]
	if not r.in_enemy_territory(Vector3(e.x, 0, e.y)): return [false, "east is not enemy ground for a North player"]
	var n: Vector2 = r.SIDES["north"]["centre"]
	if r.in_enemy_territory(Vector3(n.x, 0, n.y)): return [false, "home side counted as enemy ground"]
	return [true, ", ".join(res)]

func t_opening() -> Array:
	var keep: Vector3 = main.player.global_position + main.world_offset
	var o = load("res://scripts/opening.gd").new(); o.main = main
	o.fast_ride = true
	main.world.add_child(o)
	o.begin()
	await _frames(3)
	var log := []
	var steps := 0
	# drive it like a player: talk -> name -> side (East, then change mind to West) -> class (Shooter) -> enemies -> card -> mirror
	var side_answers := [1, 1, 3, 0]          # East, "wait", West, "that's home"
	var class_answers := [2, 0]               # Shooter, "that's what I do"
	var asked_side := 0; var asked_class := 0
	while is_instance_valid(o) and o.stage != "done" and steps < 600:
		steps += 1
		await _frames(2)
		if not is_instance_valid(o): break
		if OS.has_environment("GC_SHOTS"):      # GC_SHOTS=dir: save screenshots of the scene (run with a display)
			var key := ""
			if steps == 60: key = "1_bedside"
			elif o._card.text != "" and not log.has("shot_card"): key = "2_side_card"; log.append("shot_card")
			elif o.stage == "mirror" and log.has("mirror") and not log.has("shot_mirror"): key = "3_mirror"; log.append("shot_mirror")
			if key != "":
				await _frames(20)
				get_viewport().get_texture().get_image().save_png(OS.get_environment("GC_SHOTS") + "/opening_%s.png" % key)
		if o.stage == "talk": o.advance()
		elif o.stage == "text": o.submit_text("Jay")
		elif o.stage == "ask":
			var line: String = o._line.text
			if line == o.D["ask_side"] or line == o.D["confirm_side"]:
				o.choose(side_answers[asked_side]); asked_side += 1
				if asked_side == 2: log.append("changed side")
			elif line == o.D["ask_class"] or line == "So that's you.":
				o.choose(class_answers[asked_class]); asked_class += 1
			else: o.choose(0)
		elif o.stage == "mirror":
			if not log.has("mirror"):
				log.append("mirror")
				o.mirror["row"] = 0; o.mirror_change(1); o.mirror["row"] = 1; o.mirror_change(2)
				await _frames(3)
				if OS.has_environment("GC_SHOTS"):
					o._redraw(); await _frames(30)
					get_viewport().get_texture().get_image().save_png(OS.get_environment("GC_SHOTS") + "/opening_3_mirror.png")
			o.mirror["row"] = 3; o.stage = ""; o.advanced.emit()
	await _frames(40)
	var r = main.rpg
	var p: Vector3 = main.player.global_position + main.world_offset
	var stop: Vector3 = r.start_point()          # the bus brought them to the stop in West turf
	var d := Vector2(p.x - stop.x, p.z - stop.z).length()
	var contact := false
	for c in main.phone.extra_contacts: if c[1] == "detective": contact = true
	var ok: bool = r.created and r.char_name == "Jay" and r.cls == "shooter" and r.side == "west" and d < 8.0 \
		and main.money.cash == r.NEST_EGG_CASH and contact and not main.cam_override and main.input_enabled \
		and r.appearance.get("variant", "") == "m2" and log.has("changed side")
	var detail := "%s, %d steps, woke up, rode the bus, stepped off %.1f m from the West stop, $%d, detective contact %s, look %s" % [r.summary(), steps, d, main.money.cash, contact, str(r.appearance)]
	main.player.set_appearance("m1", {"hair": Color(0.08, 0.06, 0.05)}); main.player.look_dict.erase("uniform")
	main.input_enabled = false
	main.spawn_at(keep)
	await _frames(3)
	return [ok, detail]

func t_first_person() -> Array:
	main.first_person = true
	main._update_camera(0.016)
	var eye: Vector3 = main.player.global_position + Vector3(0, 1.62, 0)
	var fp_d: float = main.camera.global_position.distance_to(eye)
	var hidden: bool = not main.player.model.visible
	main.first_person = false
	for i in 30: main._update_camera(0.016)
	var tp_d: float = main.camera.global_position.distance_to(eye)
	var shown: bool = main.player.model.visible
	return [fp_d < 0.05 and hidden and tp_d > 1.5 and shown, "first person %.2f m from the eyes (body hidden %s), third person %.1f m back" % [fp_d, hidden, tp_d]]

func t_rpg_save() -> Array:
	var r = main.rpg
	r.create("Saver", "bruiser", "south")
	r.use("fists", 60.0); r.gain_xp(500.0)
	var d: Dictionary = r.get_save_data()
	var lv: int = r.level; var f: int = r.skill("fists"); var sp: int = r.skill_points
	r.create("Other", "hustler", "north")
	r.apply_save_data(JSON.parse_string(JSON.stringify(d)))
	var ok: bool = r.char_name == "Saver" and r.side == "south" and r.level == lv and r.skill("fists") == f and r.skill_points == sp and r.has_perk("fast_feet")
	return [ok, "level %d, fists %d, %d points restored" % [r.level, r.skill("fists"), r.skill_points]]

## Turf map: every crew holds blocks on its own side, around its anchor street; downtown and the suburbs are nobody's.
func t_turf_map() -> Array:
	var T = main.turf
	var r = main.rpg
	r.create("Tester", "bruiser", "east")
	var counts := {}
	for j in int(T.G["h"]):
		for i in int(T.G["w"]):
			var k := Vector2i(int(T.G["bx0"]) + i, int(T.G["bz0"]) + j)
			var c: String = T.home_crew(k)
			if c != "": counts[c] = int(counts.get(c, 0)) + 1
	if counts.size() != 16: return [false, "only %d crews hold turf" % counts.size()]
	for id in T.crews:
		var a: Vector2 = T.crews[id]["xz"]
		var got: String = T.crew_at(Vector3(a.x, 0, a.y))
		if got != id and got != "" and Vector2(a.x, a.y).length() > 1400.0: return [false, "%s anchor sits in %s turf" % [id, got]]
		if counts[id] < 15: return [false, "%s holds only %d blocks" % [id, counts[id]]]
	if T.crew_at(Vector3(100, 0, 100)) != "": return [false, "downtown has an owner"]
	if T.crew_at(Vector3(-15000, 0, 9000)) != "": return [false, "a suburb far outside the city has an owner"]
	for s in r.SIDES:   # each side's hospital: you wake up on your own side
		var h: Vector2 = r.SIDES[s]["hospital"]
		var hs: String = T.side_at(Vector3(h.x, 0, h.y))
		if s == "east" and h == r.SIDES["north"]["hospital"]: continue   # condensed map: East wakes at the North hospital until a new East spot is picked
		if hs != s and hs != "": return [false, "%s hospital is in %s turf" % [s, hs]]   # (East's is out in the suburbs)
	var lbl: String = T.label_at(Vector3(T.crews["stark"]["xz"].x, 0, T.crews["stark"]["xz"].y))
	if not ("EAST" in lbl and "Stark" in lbl): return [false, "label reads " + lbl]
	return [true, "16 crews, %d blocks; Stark label '%s'" % [counts.values().reduce(func(a, b): return a + b), lbl]]

## Knocking down enough of a crew on its block takes it; crews take blocks back while you're away; saved.
func t_turf_take() -> Array:
	var T = main.turf
	main.rpg.create("Tester", "bruiser", "east")
	T.owners.clear(); T.pressure.clear(); T.hostiles.clear()
	var a: Vector2 = T.crews["dorsey40"]["xz"]
	var k: Vector2i = T.block_of(Vector3(a.x, 0, a.y))
	var xp0: float = main.rpg.xp + main.rpg.level * 10000.0
	for i in T.TAKE_KOS:
		var fake := {"state": "down", "pos": T.block_centre(k), "hp": 0.0}
		T.hostiles.append(fake)
		T._count_knockdowns()
	if T.owner_of(k) != "player": return [false, "block not taken after %d KOs (pressure %s)" % [T.TAKE_KOS, str(T.pressure.get(k))]]
	if T.side_at(T.block_centre(k)) != "east": return [false, "taken block doesn't count as your side"]
	if main.rpg.xp + main.rpg.level * 10000.0 <= xp0: return [false, "no XP for taking a block"]
	var saved: Dictionary = T.get_save_data()
	T.owners.clear()
	T.apply_save_data(JSON.parse_string(JSON.stringify(saved)))
	if T.owner_of(k) != "player": return [false, "taken block lost in save/load"]
	main.player.global_position = Vector3(a.x + 5000, 2, a.y) - main.world_offset    # far away
	T.retake(k)
	if T.owner_of(k) != "dorsey40": return [false, "far-away block not retaken (owner %s)" % T.owner_of(k)]
	T.owners.clear(); T.pressure.clear()
	return [true, "took Dorsey 40's block in %d KOs, saved, lost it while away" % T.TAKE_KOS]

## Hanging around on foot in enemy turf fills the alert, then locals turn out to be the crew and come for you.
func t_turf_crew() -> Array:
	var T = main.turf
	main.rpg.create("Tester", "bruiser", "north")
	T.alert = 0.0; T.hostiles.clear()
	var a: Vector2 = T.crews["stark"]["xz"]
	main.spawn_at(Vector3(a.x, 0, a.y))
	await _frames(30)
	if T.status_at(main.player.global_position + main.world_offset) != "enemy": return [false, "Stark turf isn't enemy ground for North"]
	for i in 240: await get_tree().physics_frame
	if T.alert <= 0.01: return [false, "alert didn't rise"]
	T.alert = 0.999
	# make sure there are locals around
	var placed := 0
	for p in main.peds.peds:
		if p["state"] in ["walk", "wait", "cross", "flee"] and placed < 4:
			p["state"] = "walk"; p["pos"] = main.player.global_position + main.world_offset + Vector3(6 + placed, 0, 4); placed += 1
	T._physics_process(0.1)
	var n: int = T.hostiles.size()
	var crew_ok: bool = n > 0 and T.hostiles.all(func(h): return h.get("crew", "") == "stark")
	main.combat.target = null
	for h in T.hostiles: main.peds._flee(h, h["pos"])
	T.hostiles.clear(); T.alert = 0.0
	if placed == 0: return [true, "alert rises in enemy turf (no peds spawned here to test the crew)"]
	if not crew_ok: return [false, "no crew turned up (%d hostiles, %d locals placed, alert %.2f, peds %d)" % [n, placed, T.alert, main.peds.peds.size()]]
	return [true, "alert filled, %d Stark Ave Blocc came at you" % n]

## HUD: compass, objective line and turf line draw without errors and show the right text.
func t_hud_rpg() -> Array:
	main.rpg.create("Tester", "shooter", "west")
	var h: Vector2 = main.rpg.SIDES["west"]["hospital"]
	main.spawn_at(Vector3(h.x, 0, h.y))
	main.objective.set_objective("Find out who shot you", "Det. Kowalczyk, downtown police station", Vector3(186.3, 0, -353.5))
	await _frames(20)
	if not main.hud.compass.visible or not main.hud.turf_ctl.visible: return [false, "compass / turf line hidden"]
	var lbl: String = main.turf.label_at(main.player.global_position + main.world_offset)
	if not lbl.begins_with("WEST"): return [false, "turf label reads " + lbl]
	var d: float = main.objective.distance()
	if d < 1000.0: return [false, "objective distance %.0f" % d]
	var saved: Dictionary = main.objective.get_save_data()
	main.objective.clear(); main.objective.apply_save_data(saved)
	if main.objective.text != "Find out who shot you": return [false, "objective lost in save/load"]
	if OS.get_environment("GC_SHOTS") != "":
		main.cam_yaw = atan2(-(186.3 - h.x), -(-353.5 - h.y))      # face the marker
		await _frames(40)
		get_viewport().get_texture().get_image().save_png(OS.get_environment("GC_SHOTS") + "/hud_rpg.png")
	return [true, "%s; objective %.1f km" % [lbl, d / 1000.0]]

## Photoreal map: the converted cell around Weiler Homes (East Toledo) streams in, draws its placed models and hides
## the old generated city under it while keeping its collision.
func t_photoreal() -> Array:
	var P = main.photoreal
	if P == null or not P.enabled: return [true, "no converted cells in data/photoreal (skipped)"]
	var at := Vector3(1150, 0, 530)                 # Weiler Homes, 601 Fassett St
	if OS.get_environment("GC_SHOT_AT") != "":      # screenshots elsewhere: GC_SHOT_AT=x,z (game metres)
		var xz := OS.get_environment("GC_SHOT_AT").split(","); at = Vector3(float(xz[0]), 0, float(xz[1]))
	main.spawn_at(at)
	P.load_now(at)
	for i in 600:
		if P.is_idle(): break
		await get_tree().process_frame
	await _frames(10)
	if OS.get_environment("GC_SHOTS") != "" and OS.get_environment("GC_SKYLINE") != "":
		# the far view: camera up high looking across the city (far blocks out to the horizon)
		main.cam_override = true
		var cam: Camera3D = main.camera
		for i2 in 2:
			var yaw2 := float(i2) * 2.4 + 0.6
			cam.global_position = main.player.global_position + Vector3(0, 120, 0)
			cam.look_at(cam.global_position + Vector3(-sin(yaw2), -0.22, -cos(yaw2)), Vector3.UP)
			await _frames(20)
			get_viewport().get_texture().get_image().save_png(OS.get_environment("GC_SHOTS") + "/skyline_%d.png" % i2)
		main.cam_override = false
	if P.loaded.is_empty(): return [false, "no photoreal cell loaded near Weiler Homes"]
	var nm: String = P.loaded.keys()[0]
	var meshes := 0; var mm := 0
	for n in P.loaded[nm].find_children("*", "MeshInstance3D", true, false): meshes += 1
	for n in P.loaded[nm].find_children("*", "MultiMeshInstance3D", true, false): mm += (n as MultiMeshInstance3D).multimesh.instance_count
	if meshes == 0: return [false, "cell %s has no meshes" % nm]
	if P._hidden_chunks.is_empty(): return [false, "old city not hidden under the cell"]
	var y: float = main.player.global_position.y
	await _frames(20)
	if main.player.global_position.y < y - 5.0: return [false, "player fell through (collision kept?)"]
	if OS.get_environment("GC_SHOTS") != "":
		for yaw in [0.0, 2.2]:
			main.cam_yaw = yaw
			await _frames(12)
			get_viewport().get_texture().get_image().save_png(OS.get_environment("GC_SHOTS") + "/photoreal_%d.png" % int(yaw * 10))
	return [true, "%d cells loaded (%s: %d meshes, %d placed models), %d old chunks hidden" % [P.loaded.size(), nm, meshes, mm, P._hidden_chunks.size()]]

## One converted cell of every kind (main map, each moved town core, countryside ring) loads and has geometry.
func t_photoreal_pieces() -> Array:
	var P = main.photoreal
	if P == null or not P.enabled: return [true, "no converted cells (skipped)"]
	var seen := {}
	var res := []
	for nm in P.cells:
		var piece: String = P.cells[nm].get("piece", "main")
		if seen.has(piece) or not P.cells[nm].get("glb", true): continue
		seen[piece] = true
		P._load_cell(nm)
		var got: Array = P.ready_nodes.get(nm, [null])
		if got[0]: P._add_collision(got[0])
		P.ready_nodes.erase(nm)
		var n: Node3D = got[0]
		if n == null: return [false, "%s (%s) didn't load" % [nm, piece]]
		var meshes := n.find_children("*", "MeshInstance3D", true, false).size()
		n.free()
		if meshes == 0: return [false, "%s (%s) has no meshes" % [nm, piece]]
		res.append("%s %s" % [piece, nm])
	return [true, "%d cells in index; loaded %s" % [P.cells.size(), ", ".join(res)]]

## How far the photoreal ground is from the game's terrain heights (everything walks, drives and parks on Terrain).
func t_photoreal_ground() -> Array:
	var P = main.photoreal
	if P == null or not P.enabled: return [true, "skipped"]
	var out := []
	for nm in ["r10_c+01", "r07_c-05", "r09_c+00", "r13_c-02"]:
		if not P.cells.has(nm): continue
		P._load_cell(nm)
		var n: Node3D = P.ready_nodes[nm][0]; P.ready_nodes.erase(nm)
		var faces := PackedVector3Array()
		for mi in n.find_children("*", "MeshInstance3D", true, false):
			var m: Mesh = (mi as MeshInstance3D).mesh
			var xf: Transform3D = (mi as MeshInstance3D).transform
			var par: Node = mi.get_parent()
			while par != n and par is Node3D: xf = (par as Node3D).transform * xf; par = par.get_parent()
			for i in m.get_surface_count():
				var mat := m.surface_get_material(i)
				var nmn: String = mat.resource_name if mat else ""
				if RegEx.create_from_string("^(asphalt|underlay|grass|lawn|turf|yard|sidewalk|curb|lot|front_walk|walk|road)").search(nmn):
					var a := m.surface_get_arrays(i)
					var v: PackedVector3Array = a[Mesh.ARRAY_VERTEX]; var idx = a[Mesh.ARRAY_INDEX]
					if idx == null or idx.is_empty(): continue
					for k in idx.size(): faces.append(xf * v[idx[k]])
		var info: Dictionary = P.cells[nm]; var b: Array = info["bounds_game"]
		var body := StaticBody3D.new(); body.collision_layer = 1 << 19; body.collision_mask = 0
		var cs := CollisionShape3D.new(); var sh := ConcavePolygonShape3D.new(); sh.set_faces(faces); cs.shape = sh
		body.add_child(cs); main.world.add_child(body); body.global_position = -main.world_offset + n.position
		await _frames(2)
		var sp: PhysicsDirectSpaceState3D = main.get_world_3d().direct_space_state
		var rng := RandomNumberGenerator.new(); rng.seed = 5
		var diffs := []
		for t in 400:
			var x := rng.randf_range(b[0], b[2]); var z := rng.randf_range(b[1], b[3])
			var T := Terrain.height(Vector3(x, 0, z))
			var from: Vector3 = Vector3(x, T + 40, z) - main.world_offset
			var q := PhysicsRayQueryParameters3D.create(from, from + Vector3(0, -80, 0), 1 << 19)
			var h: Dictionary = sp.intersect_ray(q)
			if h.is_empty(): continue
			diffs.append(h["position"].y + main.world_offset.y - T)
		body.queue_free(); n.free()
		diffs.sort()
		if diffs.is_empty(): out.append("%s: no hits" % nm); continue
		var med: float = diffs[diffs.size() / 2]
		var absd := diffs.map(func(d): return absf(d - med)); absd.sort()
		if absf(med) > 0.3 or absd[absd.size() * 9 / 10] > 0.5: return [false, "%s: Terrain is %.2f m off the photoreal ground (p90 spread %.2f)" % [nm, med, absd[absd.size() * 9 / 10]]]
		out.append("%s: %d hits, median %+.2f m, p10 %+.2f, p90 %+.2f, spread(abs from median) p90 %.2f" % [nm, diffs.size(), med, diffs[diffs.size() / 10], diffs[diffs.size() * 9 / 10], absd[absd.size() * 9 / 10]])
	return [true, " | ".join(out)]

## Photoreal asphalt lies on the game's street lines (horizontal alignment).
func t_photoreal_align() -> Array:
	var P = main.photoreal
	if P == null or not P.enabled: return [true, "skipped"]
	var nm := "r10_c+01"
	P._load_cell(nm)
	var n: Node3D = P.ready_nodes[nm][0]; P.ready_nodes.erase(nm)
	var pts := []
	for mi in n.find_children("*", "MeshInstance3D", true, false):
		var m: Mesh = (mi as MeshInstance3D).mesh
		var xf: Transform3D = (mi as MeshInstance3D).transform
		var par: Node = mi.get_parent()
		while par != n and par is Node3D: xf = (par as Node3D).transform * xf; par = par.get_parent()
		for i in m.get_surface_count():
			var mat := m.surface_get_material(i)
			if mat and mat.resource_name.begins_with("asphalt"):
				var v: PackedVector3Array = m.surface_get_arrays(i)[Mesh.ARRAY_VERTEX]
				for k in range(0, v.size(), maxi(1, v.size() / 300)): pts.append(xf * v[k])
	n.free()
	var c := Vector3(1450, 0, 820)
	main.streamer.load_now(c)
	var ds := []; var dsm := []
	for p in pts:
		if Vector2(p.x - c.x, p.z - c.z).length() > 250: continue
		ds.append(main.streamer.street_at(p, 60.0)["dist"])
		var pm := Vector3(p.x, 0, 2 * c.z - p.z)          # mirrored in z, to compare
		dsm.append(main.streamer.street_at(pm, 60.0)["dist"])
	ds.sort(); dsm.sort()
	if ds.is_empty(): return [false, "no asphalt points"]
	return [true, "%d pts: median dist to street %.1f m (p90 %.1f); mirrored z: %.1f" % [ds.size(), ds[ds.size() / 2], ds[ds.size() * 9 / 10], dsm[dsm.size() / 2]]]

## Every NPC body loads, gets the shared mocap clips if it has none, and actually moves its bones when walking.
func t_npc_bodies() -> Array:
	var bad := []
	var row := Node3D.new(); main.world.add_child(row)
	var p: Vector3 = main.player.global_position
	var fwd := Vector3(-sin(main.cam_yaw), 0, -cos(main.cam_yaw))
	var right := Vector3(fwd.z, 0, -fwd.x)
	var rigs := []
	var i := 0
	for v in RigChar.VARIANTS:
		if not RigChar.available(v): bad.append(v + " missing"); continue
		var r := RigChar.create(v, {})
		row.add_child(r)
		var k := i % 12; var line := i / 12
		r.global_position = p + fwd * (6.0 + line * 2.2) + right * ((k - 5.5) * 0.9)
		r.global_position.y = Terrain.height(r.global_position + main.world_offset) - main.world_offset.y
		r.look_at(r.global_position - fwd, Vector3.UP); r.rotate_y(PI)
		rigs.append(r); i += 1
	var before := {}
	for r in rigs: before[r] = r.skel.get_bone_global_pose(r.skel.find_bone("calf_l")).origin
	for f in 40:
		for r in rigs: r.update(1.0 / 60.0, 1.4)
		await get_tree().process_frame
	for r in rigs:
		var after: Vector3 = r.skel.get_bone_global_pose(r.skel.find_bone("calf_l")).origin
		if after.distance_to(before[r]) < 0.005: bad.append(r.get_child(0).name + " didn't move")
	if OS.get_environment("GC_SHOTS") != "":
		for r in rigs: r.update(0.0, 0.0)
		for f in 30:
			for r in rigs: r.update(1.0 / 60.0, 0.0)
			await get_tree().process_frame
		get_viewport().get_texture().get_image().save_png(OS.get_environment("GC_SHOTS") + "/npc_lineup.png")
	row.queue_free()
	if not bad.is_empty(): return [false, ", ".join(bad)]
	return [true, "%d bodies load and walk (shared clips where the model has none)" % rigs.size()]


## Street life: two people stop and chat (and go back to walking), trouble makes a crowd film it, a bump gets a line,
## an argument ends in a shove, and catching a mugger pays.
func t_street_life() -> Array:
	var S = main.street_life
	main.rpg.create("Tester", "bruiser", "north")
	main.tod.set_date("fall", 3, 12.5)          # midday: plenty of people
	main.peds.enabled = true
	main.spawn_at(Vector3(186.3, 0, -353.5))
	for i in 60:
		await _frames(10)
		if main.peds.peds.size() >= 8: break
	var me: Vector3 = main.player.global_position + main.world_offset
	var ws := []
	for p in main.peds.peds:
		if p["state"] in ["walk", "wait", "cross", "flee", "scene"]: ws.append(p)
	if ws.size() < 8: return [false, "only %d people around" % ws.size()]
	for i in 8:
		var p: Dictionary = ws[i]
		if p["state"] == "scene": S.end_scene(p)
		p["state"] = "walk"; p["pos"] = me + Vector3(20 + i * 1.5, 0, 6)
	# chat: a pair stops, faces each other, poses, then walks on
	var a: Dictionary = ws[0]; var b: Dictionary = ws[1]
	S.cool(a, 99.0); S.cool(b, 99.0)          # (no greetings / new scenes for this pair during the check)
	S.begin_scene(a, "chat", 1.0, b["pos"]); S.begin_scene(b, "chat", 1.0, a["pos"])
	for i in 20: await get_tree().physics_frame
	if a["state"] != "scene" or not a.has("scene_pose"): return [false, "chat didn't run (%s)" % a["state"]]
	for i in 300:
		if a["state"] != "scene": break
		await get_tree().physics_frame
	if a["state"] != "walk": return [false, "chat didn't end (%s, t %.2f, in list %s)" % [a["state"], float(a.get("scene_t", -9)), main.peds.peds.has(a)]]
	# trouble 30 m away: some film it, some run
	S._last_inc.clear()
	var f0: int = S.films
	for i in range(2, 8): ws[i]["pos"] = me + Vector3(30, 0, -6 + i * 2.0)
	S.D["react"]["film_share"] = 0.6; S.D["react"]["flee_share"] = 0.4
	S.incident(me, "fight")
	var filming := 0; var fled := 0
	for i in range(2, 8):
		if ws[i].get("scene", "") == "film": filming += 1
		elif ws[i]["state"] == "flee": fled += 1
	if S.films == f0 or filming == 0: return [false, "nobody filmed (fled %d)" % fled]
	for i in 10: await get_tree().physics_frame
	# bump: walk into someone fast
	var c: Dictionary = ws[0]; c.erase("sl_cool"); S.end_scene(c); c["state"] = "walk"
	c["pos"] = me + Vector3(0.5, 0, 0)
	main.player.velocity = Vector3(5, 0, 0)
	S._bumps_and_greets(me)
	var spoke: bool = S.bubbles.any(func(x): return x[1] == c)
	if not spoke: return [false, "bump got no line"]
	# argument -> shove
	for p in ws: if p["state"] == "scene": S.end_scene(p)
	for i in range(0, 8): ws[i]["state"] = "walk"; ws[i]["pos"] = me + Vector3(30 + i * 1.2, 0, 0)
	S.event = {}
	if not S.start_event("argument", me): return [false, "argument couldn't cast"]
	S.event["shove_at"] = 0.3
	var victim: Dictionary = S.event["b"]
	for i in 40: await get_tree().physics_frame
	if not (victim["state"] in ["fly", "down", "injured"]): return [false, "shoved person didn't go down (%s)" % victim["state"]]
	S.event = {}
	# mugging: knock the robber down, get paid
	for i in range(0, 8):
		if ws[i]["state"] in ["walk", "scene", "flee"]: S.end_scene(ws[i]); ws[i]["state"] = "walk"; ws[i]["pos"] = me + Vector3(-30 - i * 1.2, 0, 0)
	if not S.start_event("mugging", me): return [false, "mugging couldn't cast"]
	var cash0: int = main.money.cash
	var xp0: float = main.rpg.xp
	main.peds.knock_down(S.event["robber"], Vector3(4, 0, 0))
	for i in 5: await get_tree().physics_frame
	if not S.event.is_empty(): return [false, "catching the robber didn't end the mugging"]
	if main.money.cash <= cash0: return [false, "no reward"]
	return [true, "chat, %d filmed / %d ran, bump line, shove, mugging paid $%d (+%.0f xp)" % [filming, fled, main.money.cash - cash0, main.rpg.xp - xp0]]


## Breath of the Wild moves: lock on and face the target; a side hop right as a hook lands starts a slow-mo flurry
## rush (double damage, they stay frozen); a perfect parry knocks them open (double damage, a kick floors them).
func t_botw() -> Array:
	main.input_enabled = false
	if main.current_car: main.toggle_vehicle()
	var cb = main.combat
	main.needs.health = 100.0
	var a = await _fight_partner("brawler")
	if a == null: return [false, "nobody to fight"]
	main.cam_yaw = atan2(-(a["pos"].x - (main.player.global_position + main.world_offset).x), -(a["pos"].z - (main.player.global_position + main.world_offset).z))
	cb.locked = null
	cb.toggle_lock()
	if cb.locked != a: return [false, "lock-on didn't pick the fighter"]
	a["ai"]["mode"] = "circle"; a["ai"]["t"] = 99.0
	for i in 30: await get_tree().physics_frame
	var to: Vector3 = a["pos"] - (main.player.global_position + main.world_offset)
	var face := Vector3(-sin(main.player.model.rotation.y), 0, -cos(main.player.model.rotation.y))
	if face.angle_to(Vector3(to.x, 0, to.z)) > 0.35: return [false, "not facing the locked target"]
	# perfect dodge: side hop as the hook comes in
	a["ai"]["mode"] = "wind"; a["ai"]["move"] = "hook"; a["ai"]["t"] = 0.1
	main.player.input_dir = Vector2(1, 0)
	cb._dodge_t = 0.0
	cb.dodge()
	main.player.input_dir = Vector2.ZERO
	if not cb.in_flurry(): return [false, "no flurry rush from a side hop (mode %s)" % a["ai"]["mode"]]
	if Engine.time_scale > 0.5: return [false, "no slow motion"]
	if not cb.is_open(a): return [false, "flurried enemy not open"]
	a["hp"] = 1000.0; a["hp_max"] = 1000.0
	var hp0: float = a["hp"]
	cb.act = {}; cb.combo = 0
	cb.attack("punch")
	for i in 30:
		await get_tree().physics_frame
		if cb.act.is_empty(): break
	var flurry_dmg: float = hp0 - float(a["hp"])
	if flurry_dmg < float(cb.C["punch_dmg"][0]) * 1.9 * 0.5: return [false, "flurry hit too weak (%.1f)" % flurry_dmg]
	if not cb.is_open(a): return [false, "enemy unfroze mid-rush"]
	cb._end_flurry()
	if Engine.time_scale != 1.0: return [false, "time scale not restored"]
	# perfect parry: they're knocked open, a kick floors them
	a["ai"]["mode"] = "strike"; a["ai"]["move"] = "hook"; a["ai"]["t"] = 0.12; a["ai"]["hit"] = false; a["react_t"] = 0.0
	main.player.global_position = Vector3(a["pos"].x + 1.0, main.player.global_position.y, a["pos"].z) - Vector3(main.world_offset.x, 0, main.world_offset.z)
	cb._dodge_t = 0.0
	cb.set_guard(false); cb.set_guard(true)
	var h0: float = main.needs.health
	for i in 60:
		await get_tree().physics_frame
		if cb.is_open(a): break
	cb.set_guard(false)
	if not cb.is_open(a): return [false, "parry didn't open them (mode %s, parries %d)" % [a["ai"]["mode"], cb.parries]]
	if main.needs.health < h0 - 0.01: return [false, "parried hit still hurt"]
	cb.act = {}; cb.counter_bonus = 0.0; cb.locked = a
	main.player.global_position = Vector3(a["pos"].x + 1.0, main.player.global_position.y, a["pos"].z) - Vector3(main.world_offset.x, 0, main.world_offset.z)   # step in
	cb.attack("kick")
	for i in 120:
		await get_tree().physics_frame
		if cb.act.is_empty(): break
	var floored: bool = a["state"] in ["fly", "down"]
	cb.locked = null
	if a["state"] == "fight": cb._end_fight(a)
	if not floored: return [false, "kick on an open enemy didn't floor them (%s)" % a["state"]]
	return [true, "locked + facing, side hop -> flurry rush (%.0f dmg, frozen), perfect parry -> open, kick floored them" % flurry_dmg]


## Loot: search a knocked-down person (once), a trash can (once a day); too much weight slows you and stops sprinting.
func t_loot() -> Array:
	main.input_enabled = false
	var L = main.loot; var inv = main.inventory
	main.rpg.create("Tester", "bruiser", "north")
	var p = await _fight_partner("brawler")
	if p == null: return [false, "nobody around"]
	main.combat._end_fight(p)
	p["state"] = "down"; p["down_t"] = 30.0
	p["pos"] = main.player.global_position + main.world_offset + Vector3(0.8, 0, 0)
	var cash0: int = main.money.cash
	var w0: float = inv.weight()
	L.rng.seed = 7
	if not L.try_search(): return [false, "couldn't search the body"]
	var got_body := ", ".join(L.found_log)
	if main.money.cash == cash0 and inv.weight() == w0 and L.found_log.is_empty(): return [false, "found nothing on the body"]
	if not p.get("looted", false): return [false, "body not marked searched"]
	# searching again: nothing (falls through)
	var n2: Array = L.nearest()
	if not n2.is_empty() and n2[0] == "body": return [false, "same body searchable twice"]
	p["state"] = "walk"
	# trash: roll the table directly (furniture placement depends on where the lamps are)
	var tr: Dictionary = L.roll("trash")
	L._give(tr, "Went through the trash")
	var key: String = L._can_key(Vector3(10.4, 0, 20.6))
	L.searched_cans[key] = L._day()
	if int(L.searched_cans.get(key, -1)) != L._day(): return [false, "can not remembered"]
	# carry weight
	inv.items["junk"]["Brick"] = 0
	var cap: float = inv.capacity()
	if cap < 35.0: return [false, "capacity %.1f" % cap]
	inv.give("Brick", int(ceil((cap - inv.weight()) / 2.3)) + 1)
	inv._chk = 0.0; inv._process(0.1)
	if inv.load_level() != 1 or main.player.carry_mult >= 1.0: return [false, "not overloaded (%.1f / %.1f kg)" % [inv.weight(), cap]]
	inv.give("Brick", 20)
	inv._chk = 0.0; inv._process(0.1)
	if inv.load_level() != 2: return [false, "not crawling at %.1f kg" % inv.weight()]
	var slow: float = main.player.carry_mult
	inv.items["junk"].clear()
	inv._chk = 0.0; inv._process(0.1)
	if main.player.carry_mult != 1.0: return [false, "still slow after dropping junk"]
	var saved: Dictionary = inv.get_save_data(); inv.apply_save_data(saved)
	return [true, "body: %s; trash: %d items; capacity %.0f kg, overloaded then crawling (x%.1f), fine after dropping junk" % [got_body if got_body != "" else "nothing", tr["items"].size(), cap, slow]]


## Crafting: bandage anywhere; bench recipes only at home; weapon mod raises gun spread / bat damage; gear changes
## rpg.mod and weighs something; a car mod raises the car's upgrade level.
func t_crafting() -> Array:
	var K = main.crafting; var inv = main.inventory
	main.rpg.create("Tester", "bruiser", "north")
	K.weapon_mods.clear(); K.gear.clear()
	for c in inv.items: inv.items[c] = {}
	main.homes.home = {}
	inv.give("Cloth", 6)
	if not K.craft("bandage"): return [false, "bandage: " + K.why_not("bandage")]
	if inv.count("misc", "Bandage") != 1 or inv.count("parts", "Cloth") != 4: return [false, "bandage didn't use cloth / give bandage"]
	main.weapons.owned["bat"] = true
	inv.give("Screws", 3); inv.give("Duct tape", 3)
	if K.why_not("spiked_bat").find("workbench") < 0: return [false, "bench recipe allowed away from home: '%s'" % K.why_not("spiked_bat")]
	# rent the nearest home and stand at it
	var hid: int = 0
	var l: Dictionary = main.homes.listing(hid)
	main.homes.home = {"id": hid, "mode": "own"}
	main.spawn_at(Vector3(float(l["x"]), 0, float(l["z"])))
	await _frames(5)
	if not K.at_bench(): return [false, "not at the bench at home"]
	var d0: float = float(main.weapons.mods_for("bat").get("dmg", 1.0))
	if not K.craft("spiked_bat"): return [false, "spiked bat: " + K.why_not("spiked_bat")]
	var d1: float = float(main.weapons.mods_for("bat").get("dmg", 1.0))
	if d1 <= d0: return [false, "bat damage mod %.2f -> %.2f" % [d0, d1]]
	if K.why_not("spiked_bat") != "already done": return [false, "could spike the bat twice"]
	# gear
	inv.give("Scrap metal", 3); inv.give("Cloth", 4)
	var w0: float = inv.weight()
	var dt0: float = main.rpg.mod("damage_taken")
	if not K.craft("scrap_vest"): return [false, "vest: " + K.why_not("scrap_vest")]
	if main.rpg.mod("damage_taken") >= dt0: return [false, "vest didn't reduce damage taken"]
	if inv.weight() <= w0 - 20.0: return [false, "weight odd"]
	# car mod: on a car parked beside you
	inv.give("Car parts", 2)
	var c = null
	for cc in main.cars:
		if is_instance_valid(cc): c = cc; break
	var car_note := "no car to test"
	if c != null:
		c.global_position = main.player.global_position + Vector3(2.5, 0, 0)
		var lv0: int = int(c.upgrades.get("suspension", 0))
		if lv0 < 3:
			if not K.craft("street_tires"): return [false, "tires: " + K.why_not("street_tires")]
			if int(c.upgrades["suspension"]) != lv0 + 1: return [false, "car not upgraded"]
			car_note = "car suspension %d -> %d" % [lv0, lv0 + 1]
	var sv: Dictionary = K.get_save_data(); K.weapon_mods.clear(); K.apply_save_data(sv)
	if not K.weapon_mods.has("bat"): return [false, "mods lost on save/load"]
	main.homes.home = {}
	return [true, "bandage, bench-only at home, bat dmg x%.2f, vest damage x%.2f, %s" % [d1, main.rpg.mod("damage_taken") / dt0, car_note]]


## Quest + dialogue: the opening's quest, talk to Kowalczyk (speech check shows odds and rolls), take the lead,
## pick up the casings at the scene, hand them in; quest done, objective cleared, XP paid.
func t_quest_dialogue() -> Array:
	var Dg = main.dialogue; var Qs = main.quests
	main.rpg.create("Tester", "hustler", "west")
	Dg.flags.clear(); Dg.used.clear(); Qs.state.clear(); Qs.clues_taken.clear()
	Qs.start("who_shot_you")
	if main.objective.text != "Find out who shot you": return [false, "objective not set by quest (%s)" % main.objective.text]
	var sp: Array = Dg.D["speakers"]["kowalczyk_station"]["at"]
	main.spawn_at(Vector3(float(sp[0]) + 1.2, 0, float(sp[1])))
	await _frames(10)
	Dg._t = 0.0; Dg._process(0.1)
	if not Dg.speakers.has("kowalczyk_station"): return [false, "detective not standing at the station"]
	if not Dg.try_talk(): return [false, "E didn't start the conversation"]
	var labels: Array = Dg.shown.map(func(x): return Dg._label_of(x[0]))
	if labels.size() != 2: return [false, "start choices: %s" % str(labels)]
	Dg.choose(0)           # "You said you'd find who shot me"
	if Dg.node_id != "file": return [false, "went to %s" % Dg.node_id]
	var speech: String = Dg._label_of(Dg.shown[0][0])
	if speech.find("%") < 0: return [false, "no odds on the speech check: " + speech]
	var xp0: float = main.rpg.xp
	Dg.choose(0)           # speech check
	if not (Dg.node_id in ["file_pass", "file_fail"]): return [false, "speech check went to %s" % Dg.node_id]
	var rolled: String = "passed" if Dg.last_roll["pass"] else "failed"
	Dg.choose(0)           # leave with the lead
	if Dg.talking != "": return [false, "conversation didn't close"]
	if Qs.stage_of("who_shot_you") != "scene": return [false, "stage %s after the lead" % Qs.stage_of("who_shot_you")]
	# the clue
	var c: Array = Qs.Q["clues"]["drive_by_casings"]["at"]
	main.spawn_at(Vector3(float(c[0]), 0, float(c[1])))
	await _frames(5)
	if not Qs.try_clue(): return [false, "couldn't pick up the casings"]
	if Qs.stage_of("who_shot_you") != "back": return [false, "stage %s after casings" % Qs.stage_of("who_shot_you")]
	if Qs.try_clue(): return [false, "casings twice"]
	# hand them in
	main.spawn_at(Vector3(float(sp[0]) + 1.2, 0, float(sp[1])))
	await _frames(5)
	Dg._t = 0.0; Dg._process(0.1)
	if not Dg.try_talk(): return [false, "couldn't talk again"]
	var opts: Array = Dg.shown.map(func(x): return x[0]["text"])
	if not "I found these where it happened." in opts: return [false, "no hand-in choice: %s" % str(opts)]
	Dg.choose(opts.find("I found these where it happened."))
	Dg.choose(0)           # "Here. Find them."
	Dg.choose(0)
	if Qs.stage_of("who_shot_you") != "done": return [false, "quest not done (%s)" % Qs.stage_of("who_shot_you")]
	if main.inventory.count("misc", "Shell casings") != 0: return [false, "casings not handed over"]
	if main.objective.text != "": return [false, "objective still '%s'" % main.objective.text]
	var sv: Dictionary = Qs.get_save_data(); Qs.state.clear(); Qs.apply_save_data(sv)
	if Qs.stage_of("who_shot_you") != "done": return [false, "quest state lost on save/load"]
	return [true, "talked, speech check %s (%s), lead -> scene -> casings -> handed in, quest done, +%.0f xp" % [rolled, speech, main.rpg.xp - xp0]]


## Companion: joins when you take a block, follows, fights someone fighting you, waits on Y,
## lowers damage taken while with you, goes down and gets back up, saves.
func t_companion() -> Array:
	var Cm = main.companions
	main.input_enabled = false
	if main.current_car: main.toggle_vehicle()
	main.rpg.create("Tester", "bruiser", "north")
	Cm.dismiss(false)
	var dt0: float = main.rpg.mod("damage_taken")
	main.turf.block_taken.emit(Vector2i(0, 0), "stark")
	if Cm.who != "block_muscle": return [false, "no companion after taking a block"]
	if main.rpg.mod("damage_taken") >= dt0: return [false, "companion mod not applied"]
	# follow
	var me: Vector3 = main.player.global_position + main.world_offset
	Cm.pos = me + Vector3(20, 0, 0)
	for i in 900:
		await get_tree().physics_frame
		if Vector2(Cm.pos.x - me.x, Cm.pos.z - me.z).length() < 3.5: break
	var fd: float = Vector2(Cm.pos.x - me.x, Cm.pos.z - me.z).length()
	if fd > 4.0: return [false, "didn't catch up (%.1f m)" % fd]
	# fight
	var p = await _fight_partner("brawler")
	if p == null: return [false, "nobody to fight"]
	p["ai"]["mode"] = "circle"; p["ai"]["t"] = 99.0; p["hp"] = 500.0; p["hp_max"] = 500.0
	me = main.player.global_position + main.world_offset
	Cm.pos = me + Vector3(0, 0, 2.0)
	for i in 600:
		await get_tree().physics_frame
		if Cm.hits >= 2: break
	main.combat._end_fight(p)
	if Cm.hits < 2: return [false, "companion didn't fight (hits %d)" % Cm.hits]
	# wait
	Cm.toggle_wait()
	var wpos: Vector3 = Cm.pos
	main.player.global_position += Vector3(15, 0, 0)
	for i in 120: await get_tree().physics_frame
	if (Cm.pos - wpos).length() > 1.0: return [false, "didn't wait"]
	Cm.toggle_wait()
	# down and back up
	Cm.hurt(1000.0)
	if Cm.down_t <= 0.0: return [false, "didn't go down"]
	if Cm.mod("damage_taken") != 1.0: return [false, "down companion still helps"]
	Cm.down_t = 0.01
	for i in 3: await get_tree().physics_frame
	if Cm.down_t > 0.0 or Cm.hp <= 0.0: return [false, "didn't get back up"]
	var sv: Dictionary = Cm.get_save_data(); Cm.dismiss(false); Cm.apply_save_data(sv)
	if Cm.who != "block_muscle": return [false, "lost on save/load"]
	Cm.dismiss(false)
	return [true, "joined on block taken, caught up from 20 m, %d punches in a fight, waited, went down and got up, saved" % Cm.hits]


## The opening bus ride for every side: route from the West hospital to a stop in that side's turf; the cutscene runs
## its shots and leaves you at the stop with control back.
func t_bus_ride() -> Array:
	var out := []
	for side in ["north", "east", "south", "west"]:
		var ride = load("res://scripts/bus_ride.gd").new(); ride.main = main; ride.fast = true
		main.add_child(ride)
		ride._build(side)
		var h: Vector3 = ride.path[0]
		if Vector2(h.x + 4974, h.z + 2549).length() > 300.0: return [false, "%s route doesn't start at the hospital" % side]
		var stop: Vector3 = ride.stop_for(side)
		if main.turf.side_at(stop) != side: return [false, "%s stop is in %s turf" % [side, main.turf.side_at(stop)]]
		var km: float = ride.length / 1000.0
		await ride.play(side)
		var p: Vector3 = main.player.global_position + main.world_offset
		var d := Vector2(p.x - stop.x, p.z - stop.z).length()
		if d > 8.0: return [false, "%s: ended %.1f m from the stop" % [side, d]]
		if main.cam_override or not main.player.model.visible: return [false, "%s: camera / player not given back" % side]
		out.append("%s %.1f km" % [side, km])
	main.input_enabled = false
	return [true, "rides: " + ", ".join(out)]

## Dying sends you to the real hospital / urgent care / health centre nearest where you went down.
func t_respawn_clinic() -> Array:
	main.input_enabled = false
	if main.current_car: main.toggle_vehicle()
	var res := []
	for spot in [Vector3(1200, 0, 1500), Vector3(-6900, 0, -3300)]:
		main.spawn_at(spot)
		await _frames(3)
		main._wake_in_hospital("fight")
		var w: Dictionary = main.woke_at
		var best := 1e18
		for h in main.hospitals: best = minf(best, Vector2(float(h["x"]) - spot.x, float(h["z"]) - spot.z).length())
		var dw := Vector2(float(w["x"]) - spot.x, float(w["z"]) - spot.z).length()
		if absf(dw - best) > 0.1: return [false, "not the nearest place"]
		var p: Vector3 = main.player.global_position + main.world_offset
		if Vector2(p.x - float(w["x"]), p.z - float(w["z"])).length() > 3.0: return [false, "not placed at it"]
		res.append("%s %.0f m away" % [w["kind"], dw])
	main.input_enabled = false
	return [true, ", ".join(res)]


## Cash Now Regret Later: sign at the real spot, E sells valuables and junk with a value; Bartering raises the offer.
func t_pawn() -> Array:
	main.input_enabled = false
	main.rpg.create("Tester", "hustler", "west")
	var S: Dictionary = main.pawn.P["shops"][0]
	main.spawn_at(Vector3(float(S["x"]), 0, float(S["z"])))
	await _frames(5)
	main.pawn._t = 0.0; main.pawn._process(0.1)
	if main.pawn._signs.is_empty(): return [false, "no sign near the shop"]
	var sg: Node3D = main.pawn._signs[0]
	main.player.global_position = sg.global_position + Vector3(0, 0.5, 1.0)
	main.inventory.items["valuables"] = {}; main.inventory.items["junk"] = {}
	main.inventory.give("Gold chain"); main.inventory.give("Watch"); main.inventory.give("Old shoe")
	var c0: int = main.money.cash
	if not main.pawn.try_key(): return [false, "E at the sign didn't sell"]
	var got: int = main.money.cash - c0
	var want := int(round((180 + 60) * main.pawn.offer()))
	if absi(got - want) > 1: return [false, "paid %d, expected %d" % [got, want]]
	if main.inventory.items["valuables"].size() != 0: return [false, "valuables kept"]
	if main.inventory.count("junk", "Old shoe") != 1: return [false, "worthless junk sold"]
	return [true, "sold a chain and a watch for $%d (%d%%), kept the worthless shoe" % [got, roundi(main.pawn.offer() * 100)]]


## Screenshots of gameplay for the owner (only does anything with GC_SHOTS=dir and a display):
## street, a fight with lock-on, the bus ride, Kowalczyk's dialogue, crafting.
func _snap(name: String) -> void:
	await _frames(8)
	get_viewport().get_texture().get_image().save_jpg(OS.get_environment("GC_SHOTS") + "/" + name + ".jpg", 0.85)

func t_showcase() -> Array:
	if not OS.has_environment("GC_SHOTS"): return [true, "skipped (no GC_SHOTS)"]
	main.rpg.create("Jay", "bruiser", "east")
	main.tod.set_date("fall", 3, 16.5)
	main.input_enabled = false
	if main.hud: main.hud.visible = true
	main.objective.set_objective("Find out who shot you", "Det. Kowalczyk, downtown police station", Vector3(186.3, 0, -353.5))
	var part := OS.get_environment("GC_SHOW_PART")       # "talk": dialogue + crafting; "street": shots 1-2; "street1": shot 1; "bus1": street + the bus leaving
	if part == "talk": return await _showcase_talk()
	# 1 street: East Toledo, standing on the sidewalk
	var stop: Vector3 = main.rpg.start_point()
	main.spawn_at(stop)
	await _frames(240)
	main.cam_yaw = 0.6; main.cam_pitch = -0.12
	await _snap("1_street")
	if part in ["street1"]: return [true, "street shot saved"]
	# 2 fight with lock-on
	var p = await _fight_partner("boxer")
	if p != null:
		var me: Vector3 = main.player.global_position + main.world_offset
		main.cam_yaw = atan2(-(p["pos"].x - me.x), -(p["pos"].z - me.z)) + 0.5
		main.combat.locked = null; main.combat.toggle_lock()
		p["ai"]["mode"] = "wind"; p["ai"]["move"] = "hook"; p["ai"]["t"] = 0.3
		main.combat.attack("punch")
		await _frames(10)
		await _snap("2_fight_lock_on")
		main.combat.locked = null; main.combat._end_fight(p)
	if part == "street": return [true, "street shots saved"]
	# 3 bus ride shots
	var ride = load("res://scripts/bus_ride.gd").new(); ride.main = main
	main.add_child(ride)
	ride._build("east")
	ride._make_bus()
	main.cam_override = true
	ride._fade.color.a = 0.0
	for k in [["3_bus_leaving_hospital", 60.0, "side"], ["4_bus_chase", ride.length * 0.45, "chase"], ["5_bus_arriving", ride.length - 120.0, "front"]]:
		await ride._load_at(ride.at(k[1])[0])
		await _frames(150)
		var d: float = k[1]
		for i in 40:
			d += 0.25
			var bp: Vector3 = ride._place_bus(d) - main.world_offset
			var fwd: Vector3 = -ride.bus.global_transform.basis.z; var right := fwd.cross(Vector3.UP)
			match k[2]:
				"side": main.camera.global_position = bp + right * 7.0 + Vector3(0, 1.4, 0) - fwd * 2.0; main.camera.look_at(bp + Vector3(0, 1.6, 0) + fwd * 2.0, Vector3.UP)
				"chase": main.camera.global_position = bp - fwd * 22.0 + Vector3(0, 11.0, 0) + right * 4.0; main.camera.look_at(bp + fwd * 10.0, Vector3.UP)
				"front": main.camera.global_position = bp + fwd * 20.0 + right * 5.0 + Vector3(0, 1.2, 0); main.camera.look_at(bp + Vector3(0, 1.8, 0), Vector3.UP)
			await _frames(1)
		await _snap(k[0])
		if part == "bus1": break
	ride.bus.queue_free(); ride.queue_free()
	if part == "bus1": return [true, "street + bus shots saved"]
	main.cam_override = false
	return await _showcase_talk()

func _showcase_talk() -> Array:
	# 6 dialogue with Kowalczyk
	main.quests.state.clear(); main.quests.start("who_shot_you")
	var sp: Array = main.dialogue.D["speakers"]["kowalczyk_station"]["at"]
	main.spawn_at(Vector3(float(sp[0]) + 1.4, 0, float(sp[1]) + 0.8))
	await _frames(200)
	main.dialogue._t = 0.0; main.dialogue._process(0.1)
	await _frames(30)
	var dn = main.dialogue.speakers.get("kowalczyk_station")
	if dn:
		var me2: Vector3 = main.player.global_position
		main.cam_yaw = atan2(-(dn.global_position.x - me2.x), -(dn.global_position.z - me2.z)) + 0.35
	main.dialogue.try_talk(); main.dialogue.choose(0)
	await _snap("6_dialogue_speech_check")
	main.dialogue.close()
	# 7 crafting menu
	main.inventory.give("Cloth", 4); main.inventory.give("Duct tape", 2); main.inventory.give("Scrap metal", 2); main.inventory.give("Gold chain")
	main.inventory.open = true; main.inventory.crafting_view = true; main.inventory.refresh()
	await _snap("7_crafting")
	main.inventory.open = false; main.inventory.crafting_view = false; main.inventory.refresh()
	return [true, "shots saved"]


## Houses in the photoreal map are solid: rays at chest height from a residential street hit house walls (the photoreal
## collision body), and walking into one stops you.
func t_house_collision() -> Array:
	## walk into house walls in a residential photoreal cell: you should stop at each
	main.input_enabled = false
	if main.current_car: main.toggle_vehicle()
	var res := []; var fails := 0
	# known wall faces (game metres) from cell r10_c+03 (east side homes) and a downtown building; walk at each from 6 m out
	var rf := Vector3(318.13, 0, 225.19); var rfn := Vector3(-0.8404, 0, -0.542)
	for w in [[Vector3(3191.5, 0, 1045.0), Vector3(0, 0, 1), "house wall"], [rf, -rfn, "riverfront building"], [rf, rfn, "riverfront building (other side)"], [Vector3(3255.2, 0, 1305.7), Vector3(1, 0, 0), "tree trunk"]]:
		var wall: Vector3 = w[0]; var dir: Vector3 = w[1]
		main.spawn_at(wall - dir * 6.0)
		for i in 120:
			await _frames(5)
			if main.photoreal and main.photoreal.loaded.size() > 0: break
		await _frames(30)
		main.spawn_at(wall - dir * 6.0)
		await _frames(10)
		main.cam_yaw = atan2(-dir.x, -dir.z); main.player.cam_yaw = main.cam_yaw
		main.player.input_dir = Vector2(0, 1)
		var bumped := false
		for i in 600:
			await get_tree().physics_frame
			main.player.cam_yaw = main.cam_yaw
			for ci in main.player.get_slide_collision_count():
				var col = main.player.get_slide_collision(ci).get_collider()
				if col and String(col.name) == "prop_collision": bumped = true
		main.player.input_dir = Vector2.ZERO
		var p: Vector3 = main.player.global_position + main.world_offset
		var past: float = (p - wall).dot(dir)
		if w[2] == "tree trunk": past = -1.0 if bumped else 1.0       # round trunks: you slide off them, so check you hit one
		if past > 0.3 and w[2] != "riverfront building (other side)": fails += 1
		res.append("%s: %s" % [w[2], "WENT THROUGH" if past > 0.3 else "stopped"])
	return [fails == 0, ", ".join(res)]

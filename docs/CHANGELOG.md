# Changelog

## 2026-12-13 — Bus: real windows, interior, steel wheels
- Owner: "why does that bus look like shit?" It was flat boxes with solid black glass. city_bus.py now cuts real window, windshield and door openings through the shell and builds the cabin behind them: low floor, ceiling with light strips, wall panels, forward-facing seat pairs and side-facing front seats, a rear bench, yellow grab poles and overhead rails, the driver's seat, dash, wheel and farebox; door frames are open rubber surrounds with kick panels; bevelled edges are smooth-shaded.
- traffic.gd: vehicles with "see_through" (the bus) keep their glass as its own transit-tint surface so the cabin shows faintly; interior materials (seat, floor, pole, cabin) mapped. wheel_mesh.gd make_steel(): heavy-vehicle steel disc wheels with ten hand holes, raised hub and lug nuts (buses).

## 2026-12-13 — The city bus, modelled on TARTA's Gillig Low Floor
- tools/blender/city_bus.py rewritten from the real fleet (owner: "study actual TARTA bus model"): TARTA runs Gillig Low Floor buses (newest are 29- and 35-foot; all carry bike racks), brand colours navy #1D396A on white. Now a 35-foot (10.67 m x 2.59 m) Gillig-style bus: front door ahead of the front axle, rear door ahead of the rear axle, no windows over the rear engine bay, louvred engine door and radiator, AC pod and engine hump on the roof, destination sign band, corner headlight clusters, mirrors on arms, bike rack; parody livery (white, navy skirt band sweeping up at the rear, navy window surround; no real logos).
- traffic.gd `axle_z()`: vehicles can give real, uneven axle positions ("axles": [front m, rear m]); the bus uses the Gillig's 2.3 m front overhang and 5.82 m wheelbase. traffic.json bus_paint2 = TARTA-like navy.

## 2026-12-13 — Look: lawns, ground variation, leaves, flat roofs, bus arches
- photoreal_map.gd: lawns lose the lime tint (grass tint 0.68/0.78/0.54); ground sets (asphalt, concrete, grass, sand) get a world-space "macro" layer every ~45 m (worn / damp / dry patches) so wide lawns and roads don't repeat one tile; leaf cards get coverage-preserving mipmaps (they thinned out and sparkled in the distance) and alpha-to-coverage edges; flat commercial roofs (roof_gravel / roof_membrane) get a concrete set instead of flat colour.
- city_bus.py: real wheel arches cut into the body (boolean) with a dark wheel house behind, instead of painted black shapes.

## 2026-12-12 — Look: city bus, darker streets, lifelike player body, compressed textures
- tools/blender/city_bus.py -> assets/models/bus_city.glb: a 40-foot low-floor Glass City Transit bus (white with a blue band, window band with pillars, doors, windshield and destination sign, wheel arches, bike rack); traffic.json bus uses it (glb, axle 0.27, wheels 0.5 m); traffic.gd colours the "stripe" material from bus_paint2; the opening bus ride adds its wheels.
- photoreal_map.gd: streets use the darker asphalt_02 scan (asphalt_04, which read nearly white, stays for parking lots).
- The player's default body is a lifelike MPFB body (m1) instead of the Schoolyard "p1"; the mirror offers all 24 lifelike bodies; old saves with p1 get m1.
- 318 character / car textures switched to VRAM compression (they loaded uncompressed: ~70 MB per character body in memory).

## 2026-12-12 — Building and prop collision
- photoreal_map.gd: the walk-through material filter matched any name containing "river" / "lake" / "led" / "sign" / "glass" / "lamp", so the downtown riverfront buildings ("cp_*_riverfront_*"), glass fronts, sign cases and lamp poles had no collision. Water now only counts when the material is NAMED as water (start of the name); glass, signs and lamp poles are solid.
- Placed models get collision: tree trunks (cylinders), poles, bins, porch posts and piers, doors, rail cars (boxes from the model's bounds), one StaticBody3D per cell with a shape owner per instance; transforms kept from load time (MultiMesh readback goes through the renderer). Leaves, shrubs, windows, steps and grates stay walk-through.
- tools/photoreal_lod.gd: the same water fix, so riverfront buildings show in the far view (LOD rebuilt).
- Test photoreal_houses_block_you: walking into a house wall, both sides of a riverfront building and a tree trunk stops you.

## 2026-12-12 — First look at gameplay screenshots, fixes
- Skill checks were too harsh for skills you haven't trained (5% at the start): now 50% + 1.2% per point over / under the dc, 10-95%.
- Control hint said "Tab for your phone" (Tab is the weapon wheel): now "Up arrow"; hidden while talking.
- tests: showcase_shots saves gameplay screenshots (GC_SHOTS, GC_SHOW_PART=talk); RigChar.street_variants() + GC_VARIANTS limit street bodies for small machines.
- Seen in the shots, still to fix: the bus is a plain yellow box with wheels poking through (needs a real city bus model); the player body's default clothes texture smears; NPC and building textures load uncompressed (a software renderer needs ~6 GB, so screenshots here must limit full-detail cells).

## 2026-12-12 — Opening bus ride, real-clinic respawn, pawn shop, gun stores
- Everyone wakes at the West hospital; scripts/bus_ride.gd films the bus home (4 shots) on routes from tools/make_bus_ride.gd (source_data/bus_ride.json); rpg.start_point() = the side's stop.
- Respawn at the nearest real hospital / urgent care / health centre (tools/pipeline/make_respawn_points.py -> stations.json "respawn"); East side hospital = Woodville Road Health Center.
- scripts/pawn.gd + pawn_shops.json: Cash Now Regret Later sells valuables and junk. weapons.json: Spires Armory and the ValuMart gun counter.
- Tests bus_ride_every_side, respawn_nearest_real_clinic, pawn_shop_buys_valuables; opening test follows the ride.

## 2026-12-12 — Companions
- scripts/companions.gd + companions.json: one companion (generic roles), follows, rides along, fights your attackers, goes down and recovers, Y wait / follow, mods into rpg.mod; joins when you take a block; dialogue effect `companion`.
- Test companion_follows_fights_waits.
- Tests brought up to date with the photoreal / condensed map: far_city_hlod passes when the photoreal far blocks replace the old HLOD; turf_map allows East waking at the North hospital; street_life waits for people to spawn. Full suite: 85 of 88 passed before these three fixes; the three pass now.

## 2026-12-12 — Dialogue with skill checks, quests
- scripts/dialogue.gd + dialogues.json: speakers in the world, conversation panel, choices with flags / cash / quest conditions, Speech / Intimidation / Bartering checks with shown odds, effects.
- scripts/quests.gd + quests.json: staged quests driving the objective, clue spots, rewards. "Who Shot You" (Kowalczyk at the station -> casings -> hand in) starts from the opening.
- items.json: Shell casings. Test quest_dialogue_speech_checks.

## 2026-12-12 — Crafting and upgrades
- scripts/crafting.gd + source_data/crafting.json: 10 recipes (items, a weapon, weapon mods, worn gear, car upgrade levels); bench recipes at home; skill requirements. Hooks: weapons.mods_for, combat melee damage, rpg.mod, inventory weight; M key.
- Committed the new NPC bodies' textures and .import files that the lifelike NPC commit had missed (fresh clones lacked them). Git auto-gc turned off in this checkout (it filled the disk packing city-data).
- Test crafting_items_weapons_gear_cars.

## 2026-12-12 — Loot and carry weight
- scripts/loot.gd + source_data/items.json: E searches knocked-down people (body / crew / cop tables, theft if seen) and trash cans (once a day each); cash, ammo and items.
- inventory.gd: item weights, capacity from Strength, overloaded / crawling speed (player.gd `carry_mult`, no sprint), new categories, Shift+D drops junk. police.json: crime "theft".
- Test loot_bodies_trash_carry_weight.

## 2026-12-12 — Breath of the Wild combat moves
- combat.gd: X lock-on (marker, camera follow, facing and strafing; player.gd `lock_face`); locked dodges are a side hop or a backflip; perfect dodge starts a flurry rush (slow motion, frozen enemy, double damage, dash in); perfect parry knocks the enemy open (double damage, heavy hits floor them) and works on tackles too. Dodges no longer slide on after landing.
- Test botw_lock_on_dodge_flurry_parry_open; street_life test sets midday.

## 2026-12-12 — Street life
- scripts/street_life.gd + source_data/street_life.json: people stop to chat, phone and smoke; bump into them and they react; greetings on your turf and glares in enemy turf; crowds film fights, knockdowns and gunfire or run; street events (argument and shove, mugging with a reward for catching the robber, street preacher, night dice game); speech lines over heads.
- pedestrians.gd: state "scene"; knockdowns report to street life. weapons.gd / combat.gd: gunfire and fights report too, and gunfire also scatters people standing in scenes.
- rig_char.gd: act codes 16 (phone up), 17 (talking hands), 18 (crouch).
- Test street_life_scenes_reactions_events.

## 2026-12-12 — Environment: far view, street furniture
- tools/photoreal_lod.gd: a far block model for every photoreal cell (12.5 m grid of roof / ground / tree heights and colours); photoreal_map.gd shows them out to 6 km, so the city reaches the horizon instead of ending at 900 m. Old HLOD off with the photoreal map.
- Hydrants, benches, bins, news boxes, mailboxes, night light pools and lamp lights from the old chunks stay under photoreal cells, set down on the photoreal ground.
- The Maumee and other rivers (material names like `maumee`) count as water: no collision on the river surface, far view leaves them open; lake plane at -1.62 (between the river surface -1.6 and the riverbed -1.655).
- Owner: no own player character.

## 2026-12-12 — Lifelike NPC bodies
- 24 realistic people (was 12 caricatures): m1-m12, f1-f12 with older people, heavier / thinner / muscular builds, more hair, separate tops and bottoms, real iris colours, MakeHuman logos painted out. rigged_people.py: BULLY=0, MPFB2 macro targets for age, garment lists, works without the mocap files.
- Shared mocap clips: assets/models/anim_people.res (tools/extract_anims.gd); RigChar uses it for models without clips. RigChar.VARIANTS lists all 24, so the streets pick from them.
- Test npc_bodies_animate.

## 2026-12-12 — Player likeness, MPFB2 version
- tools/blender/player_mpfb.py: the player built in MPFB2 (CC0 MakeHuman assets) from the owner's reference photo (photo not stored): body/face sliders, warm light-brown skin, beard painted into the skin texture, chin-length curls, black headband fitted to the head, grey top with the hood down, grey sweats, chain. Renders front / 3/4 / side / full. Version A of the "couple of programs" comparison; the Schoolyard generator is out (owner: "looked horrible"). Version B (`-- OUT b`, owner: "whatever you could do on your own"): same face with hand-built coils (3,200 helix strands from the scalp, swept off the face), a zip line and drawstrings on the hoodie, lighter skin.

## 2026-12-12 — The game runs on the condensed photoreal map
- tools/condense_chunks.gd: game chunks rebuilt for the condensed layout (main kept, moved town cores moved with dx/dy/dz, ring roads added and linked, dropped land removed): 52,734 -> 6,362 chunks. Old 1:1 chunks kept in WORK/chunks_real.
- tools/pipeline/condense_positions.py: workplaces, homes, ATMs, activities, dealers, stations, gun stores moved into the moved towns or removed where the land is gone. Hospitals: the three side hospitals; East's (Oregon) is off the map, so East wakes at the North one for now.
- Phone map redrawn from the condensed map (tools/dump_roads.gd, tools/pipeline/make_phone_map_condensed.py).
- Photoreal: moved towns get their height step (dz); ground.bin rebuilt; Lake Glassmere water plane round the island.
- Full suite: 77 + the 3 that failed in the full run pass alone; peds_spawn_and_walk_on_sidewalks now fails (one person 0.6 m into the road at a corner near the spawn).

## 2026-12-11 — Photoreal ground and collision
- tools/photoreal_ground.gd builds data/photoreal/ground.bin (8 m) from the converted cells' ground; Terrain.height() uses it first, so people, cars and spawns sit on the photoreal ground (was up to ~6 m off).
- photoreal_map.gd: every loaded cell has its own collision (not water, leaves, paint, glass, signs, wires); the old city's collision underneath is switched off while the cell is loaded. Collision faces come from the glTF importer meshes on the worker; bodies are made on the main thread (two startup deadlocks fixed).
- Tests photoreal_ground_matches_terrain and photoreal_roads_line_up. Cells load on a dedicated thread; caches keyed by ids so unloaded cells free their memory (a full test run had run out of memory). Full suite: 81 of 81 pass. Test runner: --only=a|b.

## 2026-12-11 — Whole photoreal map converted for the game
- All 503 built cells converted (main map, Sylvania, Maumee/Perrysburg, Clay High, Perrysburg High, countryside ring): 3.1 GB in data/photoreal, pushed to city-data. cells_to_godot.py: --budget and --min-free-gb.
- photoreal_map.gd: material fix-up moved to the main thread (fixed a startup deadlock); tests load only cells within 250 m. New test photoreal_every_kind_of_cell_loads.

## 2026-12-11 — Photoreal map in the game (first import)
- tools/photoreal/cell_to_godot.py converts a built Blender cell for the game: cell geometry merged into 250 m tiles (lawn blades off, riprap / big props reduced, box UVs, unused UV maps dropped, per-face house colours as vertex colours, procedural colours baked to cached 512 px tiles), placed models (trees, poles, bins, shrubs, house parts, rail cars) as instance lists + one light game model each in data/photoreal/lib (trees keep 16% of their leaf cards, enlarged; bark cut to ~1.2k triangles). Parked photoreal cars are left out (the game parks its own).
- tools/photoreal/cells_to_godot.py runs it over many cells (resumable, East Side first), packs each cell to .glbz with Godot's zstd (tools/pack_glbz.gd: 47 MB -> 16 MB) and writes data/photoreal/index.json.
- scripts/photoreal_map.gd streams the cells around the player (runtime glTF on a worker thread, 900 m in / 1300 m out), draws placed models as MultiMeshes (trees to 380 m, props to 260 m), swaps the build's materials for the game's own Poly Haven sets in world space (asphalt, concrete, grass, brick, siding, roofs; tinted by house colour), gives other textures mipmaps, and hides the old generated city's meshes under loaded cells (its collision, streets and data stay). GC_PHOTOREAL_R / GC_PHOTOREAL_ONLY / --no-photoreal for small machines.
- First converted: the East Side pilot (rows 9-11, columns 0-3: downtown's east bank, East Toledo, Weiler Homes). Test photoreal_map_cells_stream.

## 2026-12-11 — Turf and crews, RPG HUD
- scripts/turf.gd: the city is cut into 200 m blocks held by the 16 crews (source_data/crews.json). Starting map source_data/turf_blocks.json (tools/pipeline/make_turf.py): inside the Toledo city limits each block goes to the nearest crew anchor, snapped onto the real street the crew is named for (tools/crew_street_points.gd scans the map chunks, tools/pipeline/crew_anchors.py snaps); downtown and the suburbs are nobody's turf. rpg.side_at() now reads the turf map.
- Enemy turf: on foot the local crew's alert fills in about 30 s, then 2-3 locals turn out to be that crew and come for you (some armed). Knock down 4 of them on their block and it flips to you (+XP); every 3-7 game hours a crew hits one of your blocks: it falls back if you're far away (phone text), or they come at you if you're there. Saved as "turf".
- scripts/objective.gd: the current objective line + marker (stand-in for quests, same API later); after the hospital: "Find out who shot you", marker at the downtown police station.
- HUD ("Mix", owner's pick): Fallout-style compass bar top-centre (N/E/S/W ticks, gold objective diamond with distance, red pips for crew coming at you), objective text under it, "NEW OBJECTIVE" and "<CREW> TURF" banners; above the minimap whose turf you're on (side · crew, crew colour, red in enemy turf), the alert meter and block-taking progress, and the level badge with XP bar. Health/stamina rings unchanged.
- 4 new tests: turf map, taking/losing blocks with save/load, enemy crew coming, HUD/objective.

## 2026-12-11 — Photoreal hospital room
- tools/photoreal/hospital_room.py (Blender) + hospital_textures.py build a real-proportioned patient room at MediPro Glass City Hospital: vinyl floor, acoustic tile ceiling with LED panels, window with blinds over a photo view, electric bed with rails, headwall with O2, monitor, IV pole and pump, privacy curtain, over-bed table, recliner, TV, whiteboard with the hospital name, clock, sink and mirror. Exported to assets/models/hospital_room.glb and used by the opening scene (markers for cameras, detective, lamps); indoor lighting mode while you're in it.

## 2026-12-11 — Hospital opening scene
- New Game now starts in the hospital (scripts/opening.gd, lines in source_data/opening.json): Det. Ray Kowalczyk's questions set your name, side and class with perk/skill cards, he leaves his card (phone contact), you pick your look at the bathroom mirror, then walk out on your side. Replaces the menu-style creator (creator.gd removed).
- player.set_appearance(); phone.add_contact(); appearance saved with the character.
- Test opening_scene_builds_character plays the whole scene (passes); GC_SHOTS env saves screenshots.

## 2026-12-11 — RPG layer, phase 2 starts
- scripts/rpg.gd: name, class, side, 16 skills that rise by use, character XP and levels with skill points, three perks per side, side_at() / enemy territory; saved as "rpg".
- scripts/creator.gd: New Game opens the character creator (name, class, side with perk text); you wake up in your side's hospital.
- scripts/charsheet.gd: character sheet on L; spend level-up points.
- Perks and skills wired into damage taken, punches, guns (damage, spread, reload), sprint and stamina, police witnesses and escape; skill XP from punches, gun hits, driving and sprinting.
- V toggles first person on foot (cars keep V for camera views); help text updated.
- 7 new headless tests (all pass).

## 2026-12-11 — RPG: turf, money, death, housing
- Territory flips block by block; money from legit jobs, crime, businesses and looting; death sends you to the hospital minus some cash and items; housing has a starting home, renting, and buying/upgrading.
- Police: wanted stars plus a lasting bounty; all vehicle kinds (cars, bikes, boats, buses, trains); dungeons in factories, sewers, gang and cult hideouts; mature rating.
- The cult is a bunch of homeless crackheads, its weirdness left unclear; several crews per side (names still to pick).
- Cult is comedy, enemies and a leader's plan; 4+ crews per side; you can join your side's crew, any crew, or start your own.
- Everyday life: radio uses the player's Spotify / Apple Music; basketball, racing, gambling, fishing, hunting; friends, dating, marriage, family; full phone.
- Weapons: guns, melee, throwables; deep character creator; full seasons; clothes with stats and crew colours.
- Skills in four groups; single-player first, then co-op and shared online; PC, PlayStation, Xbox, Switch; mod support.
- Quests: log, optional markers, phone jobs; several ways through most missions; difficulty levels; enemies scale above an area floor.
- Toledo flavour: ballgames, famous food spots, the zoo, Jeep-plant jobs, local legends, glass history; Michigan left out.
- Open-ended story: the Yelly main story is dropped; some of its missions become side missions; the city and names stay the same. Ballclub and food spots use the owner's existing names (Swamp Rats, Half and Half Field, Tommy Paprika's, Silver Screen Casino).
- Old story cast dropped (all new people); old chapters can become side missions later; Albanian crew dropped.
- Loose main thread with an ending, play continues after; whole map can be taken; five perks per side.
- Perks evened to three per side (East Dealer, Tough as Iron, Grease Monkey; North Best Guns, Old Neighbourhood, Steady Hand; South Street Network, Block Loyalty, Fast Feet; West Nest Egg, Clean Record, More Athletic).
- Crew names, 16 (four per side), modelled on how real Toledo sets name themselves, using the game's parody streets.
- Cult leader: a street preacher taking the city from underneath, based in the sewers under downtown, with camps on every side.
- The cult is a mini side story, not major and not tied to the main thread.
- Main thread: your own rise, opening in the hospital after a drive-by, several endings; detective at your bedside, shooter unknown, antagonist per side, rise climbs territory, crew rank and money tiers.
- Each side has its own main storyline: East drug empire and projects war; North holding the old block; South cartel connection; West fall from comfort.
- Side enemies: East rival projects leader + narcotics cop; North a rival North crew; South the cartel's man; West your own family member.
- Ashton 1200 turns on the North; drive-by orderer changes per playthrough; endings King of the city, Peace, Locked up, Dead (accepting defeat on the final mission ends the character).
- Names: Det. Ray Kowalczyk, Brother Ezekiel, Esteban "El Contador" Ruiz; the West fall is your older brother's doing.
- Names: Darnell "Big D" Wiggins, Sgt. Frank Dolan, Jerome "Twelve" Banks, Grant.

## 2026-12-10 — Character builder: new head from real measurements
- Owner: the first builder "looks like shit". Researched MetaHuman / GTA V / Sims workflows and facial anthropometry. New head2.py (landmark-fitted head, male + female sets, sliders as landmark moves), bake.py (high-res detail + pores baked to a normal map), ears.py, softer short hair edges, working long hair, female face differences.

## 2026-12-10 — Genre: open-world action RPG
- Owner: Zelda / EarthBound / GTA open-world RPG. Real-time action combat, levels/XP/stats, NPC side quests, gear and inventory, dungeons, gritty-with-weird-humour tone, third-person camera (brief section 1).
- Refined the same night: "like a Skyrim/fallout mixed with GTA in Toledo with accurate Toledo stuff": Bethesda-style skills and perks, dialogue choices, factions, looting, lockpicking, crafting, quests at real Toledo places; GTA driving, police and crime.
- Camera: third-person by default with a first-person toggle (owner said yes).
- RPG design answers: present-day; own character with Hustler/Bruiser/Shooter classes; grounded with strange edges; class + use-based skills + level points; four faction kinds; three companion kinds; optional survival mode. Main story open.
- Hometowns: four sides to pick from at character creation (North, East, South, West Toledo); each sets start and home, faction standing, starting perks, and story/dialogue.
- Hometown perks set: East (drug deals, drug resistance, tough, car skills, escapes), North (best guns, neighbourhood help), South (street network, block loyalty), West (more money, clean record).
- Rivalries: all four sides are enemies; every other side is enemy territory.
- Big-building hand-match: all 877 in-map big buildings now have hand notes from aerial, LiDAR and county photos (wall colour/material, windows, roofs, demolished ones removed, newer-than-LiDAR ones filled); tiles rebuild as their notes finish. bigspec: prefixed base colours resolve like walls; dropped trees no longer block the rest-fill.

## 2026-12-10 — GC Character Builder (from scratch)
- tools/blender/gcchar/: our own character builder (no add-ons): SDF head (~55 sliders) and body (~25), shared template mesh, landmark + skeletal warp, projection, painted skin, own Unreal-named rig with bone-heat weights, glb export. First test man renders.
- hair.py (painted scalp + hair mesh: crop, fade, afro, cornrows, waves, buzz), npc.py random townspeople, symmetric template, face landmark warp, rig fallback weights.
- clothes.py (garments cut from the body's own skin: tees, long sleeves, hoodies, tanks, jackets, jeans, pants, shorts, sneakers, boots; weights by vertex index); long hair style; npc.py dresses people.

## 2026-12-10 — Handoff tools
- tools/photoreal/drive_video.py: street-view clip of full photoreal cars driving a built cell's street (wheels turn, bodies follow the ground).
- tools/blender/game_cars.py: photoreal fleet -> game traffic GLBs + fleet_models.json (run on the machine with the built cars).

## 2026-12-10 — Business signs on buildings
- add_signs.py: signs into already-built cells in place (no rebuild).
- bizsigns.py: wall signs and road pylons with the owner's sign names; dealers, brand words and hotels use names he already gave.

## 2026-12-10 — Every business has a sign name
- Remaining chains picked in batches (mostly November names); local-shop rule for one-offs; business_signs.json lists all 869 real -> sign names.

## 2026-12-09 — Business signs keep the November names
- Owner: "Keep all the names for the signs". sign_pool.json (chain map + category pools of his 239 November names) and sign_name.py; business_survey.json (869 named businesses in the condensed map): 767 signed, ~100 one-offs left to pick. New picks: Hunting Town Bank (Huntington) plus the November names for Speedway, Sunoco, Kroger, Lock-It-Up, Marco's, Dollar General.

## 2026-12-09 — University of Glass City photo-match
- UT main campus photo-matched to the aerial and LiDAR (utcore, utr08, utr09 campus specs; arena, library, union, 30+ halls traced level by level). Parks Tower given 2.9 m floors, narrow windows and brown brick to remove the striped look; cells r08_c-07 and r09_c-07 rebuilt. Parks Tower, Law Center and Health Education Center moved into the r09 spec (they sat past the tile edge).

## 2026-12-08 — Ohio is Glassilion; sign-name picks
- Owner: every in-game "Ohio" is now **Glassilion**. Applied to the picks (Ohio CAT → Glassilion DOG, Tugboat Ohio → Tugboat Glassilion); no visible Ohio text exists in the game yet.
- Owner follow-up: names that had "Ohio" before a pick changed them also go Glassilion: The Glassilion Theatre (was The Buckeye), Northwest Glassilion Psychiatric Hospital, Glassilion Skate, Glassilion State Highway Patrol, Deductible Mutual of Glassilion, Golden Touch Auto of Glassilion, Glassilion BMV, The Glassilion Building, Glassilion Bell Building; landmark game names updated (Ohio Theatre, Glassilion Turnpike Stone Ridge River Bridge).
- New `source_data/name_picks.json`: group rules (churches same faith new name, parks new names, public buildings swap in town names) and ~50 landmark and business picks (MediPro Health, Mercer Health, The Sweetheart, Glass County Courthouse, Wonder Works, Pinkwool, GCRC, Planet Fatness…). About 140 one-off businesses still to pick.

## Photoreal Blender map pilot (2026-11-28)
* Fleet #6-#20 in photocar.py: off-roader Overmark Trailhand (five-slot grille, round lamps, black flares, steel bumpers, tube steps, hinges, hood latches, black hardtop, spare on the tailgate, flat windscreen), minivan Swerve Grand Convoy (three side windows with two pillars, lift gate, sliding-door track), Bulward Haul 1500 2009-18 (hood above dropped fenders, split chrome grille, no crosshair) and 2002-08, Overmark Freedom, Grand Ridgeback 2011-21 and 2005-10 (six-slot grilles), and via `scaled()` (a proven body resized, with every outline of the face scaled) the Corvane Drifter, Halcyon, Sandbar and Garnet, Halden Wayfarer, Takumi Corsa and Kreisler 400. Faces can have vertical slot grilles (`slots`), hatches and slider tracks.
* Fleet in photocar.py (owner, 2026-12-07: go through the cars in order without asking): #2 Corvane Dutchess (2006-13 full-size sedan: split grille with a body bar and an original shield badge, wide tail lamps with round elements, seven-spoke wheels), #3 Halden Workhorse 150 (2009-14 pickup: three thick chrome bars, stepped tall lamps), #4 Workhorse 2004-08 and #5 Stockman 1999-2006 as generation variants (`variant()`), and an off-roader builder for #6 (`jeep_details`). Truck faces are per-model too (`PICKUP_FACE_DEFAULT` + spec `face`). The cowl strip is now a projected patch (it showed gaps on some hoods).
* Cars to look real (owner, 2026-12-07: "keep improving the pickup", "fix the sedan, I want these to look like real cars"): window belt trim (chrome on sedans, black on trucks), clear tinted glass with sharp reflections instead of flat black, a full underbody on every car (frame rails or floor pan, axles and differential, driveshaft, leaf springs, exhaust with muffler, fuel tank, subframes and arms; spare tyre, tow hooks and hitch on trucks), crisper shoulder line, truck wheels with 6 lugs and chrome six-spoke faces, tread blocks on all tyres (chunkier on trucks). Sedan faces are per-model settings now (`FACE_DEFAULT` + spec `face`). Cars are saved as .blend with packed plates (glTF cannot carry the layered paint). New `tools/blender/carscene.py` parks a car on a real street of a built cell and renders it at eye level, which is how cars are judged from now on.
* photocar.py builds pickups (`type="pickup"`): cab and bed as separate lofts with a gap, the bed hollowed by a boolean with a bed-liner inside. First pickup: Corvane Stockman 1500 (2007-13 crew-cab style, fleet rank 1): chrome-framed grille with honeycomb, a full-width bar and an original shield badge (no real maker's emblem), stacked square lamps with an amber outer signal, chrome bumpers with a step pad, running boards, tailgate seam and handle, vertical tail lamps, roof brake light. Detail patches now ignore rays that slip past an edge onto the far side, and closed outlines are drawn as lines rather than filled.
* Cars unpaused (owner, 2026-12-06: "Let's do the cars now"): new photoreal car builder `tools/blender/photocar.py`, first model the Halden Fairway sedan. A smooth body lofted through ~230 cross-sections from side / plan / section profiles, mirrored, wheel arches cut with black liners; glass cut out of the body (side windows split by a gloss-black B-pillar, windscreen, rear screen) with rubber seals; details as outlines projected onto the surface (grille with chrome bars, swept headlamps with chrome bowls and projectors, fogs, wraparound tail lamps over reflectors, bumper seams, hood / trunk / door shut lines, handles, rocker trim, cowl and wipers); five-spoke alloys, tyres with grooves, brake discs; mirrors, generic GLASS CITY plates, seats / dash / wheel inside; clear-coat metallic paint with flake and road grime by model year. Sent to the owner for a look before the rest of the fleet. Second pass (owner: "Make better"): side character line and fender flares, 18-inch concave twin five-spoke alloys with a real-size brake disc and caliper, honeycomb grille with thin chrome bars, smoked headlamps with chrome reflector rings, glass projectors and a light strip, a clean curved windscreen edge with the cowl and wipers lying on the glass, rear diffuser, reflectors and exhaust tip.
* 3D lawns (owner, 2026-12-06: "Fix it"): `lawn3d.py` puts a Geometry Nodes modifier on every cell's lawn that grows clumps of curved grass blades (6-13 cm, colour per clump, darker at the roots) only within ~40 m of whatever camera renders, thinning from 15 m, measured where the cell sits on the assembled map (its offset is fed in). Nothing extra is stored, so cells stay small. New builds get it from build_downtown; `add_lawn3d.py` adds it to built cells in place. build_cells.py no longer counts a failed build as done because an older file exists.
* All 505 pieces rebuilt with the street-level fixes and re-assembled (2026-12-06, 36 tiles, 7.1 GB of cells). Saves no longer write .blend1 backups (overwriting every cell had left a second 7 GB copy). The street-level fixes need about 26 hours to roll out across the whole map on 2 cores.
* Street level, downtown and commercial streets: a lawn strip between the curb and a big building (footprint over 400 m2, within 5 m) is paved walk, and in the downtown core the walk runs from the curb all the way to the building face (lawns there looked suburban). All 300 city / town cells were rebuilt with the earlier street-level fixes on 2026-12-05/06; this one needs another pass.
* Street-level polish (owner, 2026-12-05): `streetcheck.py` renders eye-level views from the driving lane of a built cell. Fixes from the East Side: curbs get a 16 cm pale concrete top draped like the lawns (the face alone read as a black line) and lawns stop at it; lawns get big and small colour patches (`patchy()`) instead of one flat carpet; the underlay that shows through gaps is old asphalt within 8 m of a street (intersections, aprons) and gravel / dirt elsewhere, not a smooth grey slab; gutter puddles are lumpy clumps, not clean half-discs. Country roads in the ring: no curbs, no sidewalks and no street lights; a gravel shoulder instead, utility poles without lamps (`wood_pole_bare`).
* Whole condensed map built and assembled (2026-12-05): all 205 ring cells rebuilt on the seamless ground, assemble.py re-run: 36 tiles, 505 pieces (300 city / town + 205 ring), 7.2 GB of cells. Seam checked at Brick High too. map_progress.py draws ring cells in green and places towns by the current layout (offsets saved in cells_status.json can be stale; assembly uses the layout).
* Seam checks on the rebuilt ring (Pinewick west, Stonebridge west, the main map's north and west edges, Kingsferry High): no steps or cracks. Found and removed the leftover placeholder ring ground in surroundings.blend that showed through as brown blobs. assemble.py writes ring_ground.npz atomically.
* build_cells.py `--worker NAME`: a second builder can run beside the first (each keeps its own scratch file; give each a different `--only` list). Two builders halve the ring rebuild on 2 cores.
* Seamless edges (owner, 2026-12-05: "I want them seamless"): the ring ground now takes the exact ground height on each city / town edge (20 m grid, closest edge weighted much more), and every ring cell lays a grass skirt tucked under the city's edge so no crack shows where the two meet. The 205 ring cells are rebuilt on the new ground.
* golf.py: golf courses from the OSM golf tags (Detwiler built as plain lawn): striped fairways, greens with cup and flag, tee boxes with markers, sand bunkers, water hazards; no 3D grass on them. The 27 cells with golf courses are rebuilt.
* ring_plan.py: the empty ring as invented countryside (country roads, loop road, fields, woodlots, windbreaks, farmsteads, barns, ponds, a junkyard, a gravel pit, a power line), built as 205 ring cells 100 km east and slid back at assembly; the land slopes down to a beach at the shore.
* Moved towns sit a short stretch of countryside away (300-800 m) instead of touching the city; assemble.py joins their roads (curved, real widths, centre lines, kept on their own bank) and bends the Maumee across the gap. Pinewick placed so West Sylvania Avenue lines up exactly.
* assemble.py: the 300 cells put together into 23 linked 4 km tiles plus one surroundings file (lake, beach, empty ring); moved towns placed with their offsets and a height step so their ground meets the land they now touch.
* All 300 cell pieces of the condensed map built photoreal (6.0 GB of slim cells + 273 MB shared library). Next: assembly with town offsets, road joins to the moved towns, the countryside ring, Detwiler's golf course.
* map_progress.py draws the condensed map with built cells in blue. Moved towns use their game names: Pinewick (Sylvania), Brick High (Clay), Kingsferry High (Perrysburg). Area-by-area build under way (East Side first, about 3 minutes and 12-34 MB a cell).
* Slim cell files (slim.py, cell_out=): 222 MB -> 22 MB a cell by dropping the per-cell horizon surroundings and linking shared models from WORK/photoreal/lib. build_cells.py builds the condensed map area by area (East Side first) with a check picture per cell and cells_status.json.
* Condensed map (Jay, 2026-12-04): source_data/map_layout.json + tools/photoreal/layout.py. Main 1:1 map (Ottawa Hills to Oregon's town, Northwood to Point Place; the East Side fully accurate, Toledo Refining kept), moved town cores (Sylvania with Northview and Southview; Stonebridge and Kingsferry across the Maumee; Kingsferry High and Clay High campuses), a 1.5 km empty countryside ring, then Lake Erie. The builder clips each cell to the kept land (piece=), sea.py draws the new shore with a beach band. Row studies stopped at row 17 (rest is outside the map).
* Stopped by the owner: rows 1-11 studied, row 12 up to column +4. Resumed 2026-12-04: rows 12-16 studied. New tools/photoreal/row_map.py draws the row map (studied cells blue).
* Grain elevators (tall scalloped silo banks, e.g. on the East Toledo riverfront) are bare stained concrete with no windows. Rows 1-8 studied.
* Rows 1-7 studied (rows_status.json); row 8 on.
* Jay: "like gta, the water is infinite around the island" and "make barren land all around map": sea.py lays open Lake Erie out to 60 km round every cell build (outside the island coastline in island.json), carries the river and inland water out 35 km, and covers the rest of the island round the cell with barren land (dormant grass and bare soil). Camera far clip 80 km. DEM fix: cells with no ground returns at all (open lake) wrote 65535 (a 600 m wall); now the lake bed, and 237 bad tiles repaired.
* Residential sidewalks: an odd leaf or wrapper instead of a piece every half metre. A dark soil underlay under the ground layers hides hairline cracks that showed the sky (blue line along the walks).
* Residential gutters: mostly leaves, about one piece per 2 m (it read as a dotted line of cups); dense gutter trash stays downtown. Worn lawn patches are dark soil (the pale tan read as snow from the air). Landfills (Hoffman Road) get a rough olive meadow cap with raw-soil patches instead of mown lawn.
* Curbside parking on arterials only where buildings front the street (no cars along wooded stretches). lidar_hag.py re-fetches LiDAR tiles cut off mid-download. Rows 1-3 re-studied with the new water test; rows 4-30 under way.
* Non-house buildings in the row cells were blank grey boxes (row_cell's roof-only aerial look sent them down the county-photo wall path as flat paint): they now get brick / block walls with windows. Apartments, condos and offices outside the core with a pitched LiDAR roof get a shingled hip roof (60 in the Sylvania cell).
* Road patches, manholes and drains are laid on the road mesh (road_z ray cast) instead of the raw terrain: no more floating dark slabs. Riprap only on developed shores (houses or roads within ~60 m); wooded islands stay natural.
* Shores: limestone riprap revetments on Lake Erie and Maumee shores (shore.py); lake and river water turbid olive-brown with wind chop. New-machine setup notes (bpy 5.1).
* Water test tightened (level or at lake level); stale water polygons are now replaced per cell. Session handoff note in the brief.
* Row 2 studied. Lake Erie and ponds found from the hydro-flattened LiDAR and OSM coastlines (no more wall at the shore); roofs capped at 45 degrees; gutter grime only downtown.
* Suburban houses with no county record get post-war looks (stoops, porticos, shutters, brick ranches) outside the city limits.
* Real sidewalks: walks.py measures each street side in the aerial; streets with no walks get lawn to the curb.
* Ohio trees: procedural maples, oaks, elms / ashes, spruces and white pines replace the tropical-looking tree; species and crown shape picked per LiDAR crown. row_cell.py --render-only.
* Row-by-row photoreal pass: row_cell.py studies each 1 km cell (LiDAR terrain, measured buildings and roofs, aerial roof colours, tree crowns, water); row 1 done. Streets: crosswalks only at arterials, no centre line on residential streets, fewer parked cars and less litter in the suburbs.
* 3D crops near the cameras: corn (young or grown), soybeans, wheat, hay, weeds; bales only on hay / wheat ground.
* Countryside detail pass 3: ponds, landfills, gravel pits, wind turbines, hay bales.
* Countryside detail pass 2: car hulks, tractors, dump trucks, dozers, loaders, gas stations, stands, billboards, elevators, lattice towers.
* Countryside detail pass: farmhouses from the city house builder; detailed barns, sheds, silos, grain bins, ruined barns, trailers, shacks. Owner rule: every model photoreal.
* Countryside dressing outside the Toledo city limits: crop fields, farmsteads, ruined barns, trailers, junkyards, elevators, landfills, gravel pits, ponds, bales, tractors, billboards, stands, turbines, power lines, tree lines.
* Names from Jay: Tommy Paprika's (Packo's), Silver Screen Casino, Pinkwool HQ (Owens Corning), Museum of Fine Glass & Art, The Glass City Razor (the Blade), The Flight Deck (Savage Arena), The Big Idea Factory (Imagination Station), Glass City Public Library, Bark Inn (Park Inn), The Spark Plug Theater (Stranahan), Glass City Convention Center, the Castle (Pythian), The Glass City Club, Glassmaker Tower (Hylant).
* Casino, Stranahan, Yacht Club, Silica Springs library, UTMC, Lucas County Hospital, the transmission plant and the union hall by hand: every old replica now has a photoreal campus (Steam Plant kept).
* CVA, Ashland Ave Baptist, United Missionary Baptist, Collingwood Arts Center, UT Law Center, Savage Arena and the Ohio Theatre by hand; rose windows fixed to the campus floor level.
* Downtown by hand: Glass City Center, Park Inn, Imagination Station, Toledo Club, Jefferson Center, Hillcrest, Landers, Oliver House, Owens Corning HQ, St. Patrick, Neukom House.
* Downtown by hand: Pythian Castle, Burt's, Ontario Building, Broer-Freeman, Main Library, YMCA, Hylant, LaSalle, Blade, federal courthouse, Berdan, Standart Lofts, Overmyer.
* Secor, Riverview, Gendron and Wright houses by hand; hipgrid roofs drawn as clean planar facets.
* Fire Station 13, Packo's and the Front St row, Holy Rosary, Martin Luther Lutheran, New Life Tabernacle, the Sports Center and the Early Childhood Center by hand.
* Franklin, Navarre, Oakdale, Locke library, the Family Center and the Marina Lofts by hand; St. Stephen towers and domes fixed; EASTGATE front grey.
* Memorial UCC, the EASTGATE theater and St. Thomas Aquinas school by hand.
* St. Louis Catholic and Euclid UMC by hand.
* St. Mark's Lutheran and Salem UMC by hand; church spires as true pyramids.
* Hungarian Club and Birmingham Branch Library by hand.
* Birmingham (East Toledo) landmarks by hand: St. Stephen, Calvin UCC, Eagle Academy.
* The Glasshouse: thicker rims, hooks, braces, net cords and knots.
* The Glasshouse rims to NBA spec (breakaway housing, braces, hooks) and real corded NBA-pattern nets with knots.
* Trinity Episcopal Church and the Valentine Theatre built by hand.
* Great Lakes museum built by hand with the moored freighter Schoonmaker and the tug Ohio (`ships.py`).
* Lucas County Courthouse (dome, portico) and the Government Center built by hand; porticos take a texture and tint; lidar_hag keeps dense high-noise roof returns.
* One SeaGate (Fifth Third Center) built by hand from its published height (the LiDAR misses it).
* Riverfront and Summit St towers by hand: Riverfront Apartments, Edison Plaza, Summit Center, Four SeaGate, the hotel, the Junction building.
* Madison Avenue landmarks by hand: Nicholas, Spitzer, Huntington National Bank and Gardner buildings; tower specs kept in `landmarks/tower_specs/`.
* Downtown towers by hand (`tower_campus.py`, LiDAR setback tiers): Tower on the Maumee, PNC Bank Building, Ohio Building, Commodore Perry Hotel.
* The art museum (Toledo Museum of Art), Glass Pavilion and Center for the Visual Arts built by hand, first pass; campus porticos gained Ionic capitals, column radius and grand stairs.
* The Glasshouse finished for now: concourse stands and restrooms, suite interiors, team banners.
* The Glasshouse crowd: about 5,000 seated fans instanced from the twelve Schoolyard townspeople in their sit pose.
* The Glasshouse: NBA-size video board with top ring and underbelly screens, finished tunnel portals, centre logo facing the TV side.
* The Glasshouse model pass: detailed basket units (glass backboard, shot clock, rim, mesh net), scorer's table with monitors and LED face, sled-frame courtside chairs, coolers, ball racks.
* The Glasshouse textures: maple-strip game floor, grained plastic seats with curved raked backs, black standards, vinyl courtside chairs.
* The Glasshouse: folded seats, aisle handrails, padded courtside chairs, concrete treads.
* The Glasshouse realism pass: glossy UV-mapped maple court, video board and ribbon pictures, inner liner wall, black ceiling deck.
* The Glasshouse basketball set-up: hardwood court, Fishmen centre-court logo (`fishmen_logo.py`), baskets, scorer's table, courtside chairs, retractable rows; individual seats and an LED ribbon board in every arena.
* The Glasshouse inside: rink, seating bowl, suites, centre-hung video board, roof trusses and lights (`arena.py`); campus blocks gained `z0` and `open_holes`.
* The arena (Huntington Center) built by hand, exterior first pass (`landmarks/huntington_campus.json`).
* Freight-car graffiti: original procedural pieces, tags and throw-ups (`graffiti.py`) painted as decals on about half the parked freight cars.
* Weiler Homes (Eastport Homes) pilot: real row typology ported into the tile builder (`weiler.py`), buff brick, front walks, shrubs; park rebuilt from `landmarks/weiler_campus.json` with the new fields.py basketball court, playgrounds and game tables.
* Generic road bridges / overpasses (`overpasses.py`): slab, girders, barriers or parapet rails, paint, bents, abutments, 14 ft clearance lift; one-way decks sized by lanes; layer=-1 roads kept, tunnels skipped.
* Generic diesel locomotives at the end of some long cuts of parked cars.
* Rail yard details: parked freight cars where the LiDAR saw them (osm_area.py `cars`) plus stable cuts on empty yard tracks, six procedural car models (`trains.py`), switch stands, signal masts, yard light towers.
* CSX lower Maumee swing bridge and the Wheeling & Lake Erie swing bridge (built open, as in the aerial) built by hand; `build_rail_swing()` gained Pratt / Warren / camelback spans, open draws, single track, rust paint.
* NS Chicago Line Maumee swing bridge built by hand (`landmarks/nsb_bridge.json`, `build_rail_swing()`: Parker trusses, swing span with operator house, pivot drum, protection pier); rails.py lays open-deck track over hand-built rail bridges.
* Railways in the photoreal map: new `rails.py` (ballast, ties, rails, right of way, grade crossings with crossbucks / gates, rail bridges) and `tanks.py` (silos and storage tanks as round steel bins).
* Ohio Turnpike (I-80/90) Maumee bridge built by hand (`landmarks/turnpike_bridge.json`, viaduct, NBI figures + LiDAR profile).
* Bridge names from Jay: Craig = Crane Memorial Bridge, DiSalle = DeSoto Bridge, MLK = Glass City Memorial Bridge, Fort Meigs = Fort Kingsferry Bridge (street_names.json `_fixed`, bridge JSON `game_name`).
* I-475 twin bridges and the Fort Meigs Memorial (Conant St) bridge built by hand; `build_viaduct()` gained single decks, haunched girders and river `ruins` (the 1905 interurban piers).
* DiSalle (I-75) bridge built by hand: `landmarks/disalle_bridge.json` + generic `build_viaduct()` (twin decks on steel plate girders, hammerhead piers, barriers, poles, paint).
* Axton Wayne fixes from the ODOT inspection report: concrete median barrier, curb railings on the approaches, multi-girder units on steel bents where the Warren trusses were replaced.
* Craig Memorial bascule bridge built by hand: `landmarks/craig_bridge.json` + `build_girder_bascule()` (deck-girder approaches on wall piers and bents, trunnion piers with platforms and houses, open-grid leaves).
* Martin Luther King Jr. (Cherry St) Bridge built by hand: `landmarks/mlk_bridge.json` + `build_arch_bascule()` (elliptical concrete arches, bascule piers, rolling double-leaf bascule, balustrade and lanterns, octagonal control houses); bridge JSONs can list `replaces_buildings`.
* Axton Wayne (Anthony Wayne) suspension bridge built by hand: `landmarks/awb_bridge.json` + generic `build_suspension()` in bridges.py (LiDAR deck profile, tower positions and cable sag; sky-blue towers with arched lattice struts, paired suspenders, through plate girders, Warren deck trusses, girder approaches, anchorage houses); painted steel gets rust streaks.
* Heron Memorial Glass City Skyway built by hand: new `tools/photoreal/bridges.py` + `landmarks/skyway_bridge.json` (LiDAR deck profile, twin box girders, barriers and rails, light poles, octagonal piers, glass-striped pylon with pyramid top, 20 stays through pylon cradles, delta frames); bridge concrete gets the dirt pass.
* Cars #13 and #14 built: Bulward Haul 1500 (2002-08 style) and Corvane Drifter (2011-16 compact sedan style).
* Cars #11 and #12 built: Overmark Grand Ridgeback 2011-21 and 2005-10 styles (fleet_cars.py `overmark_ridgeback`, `overmark_ridgeback_05`).
* Car #10 built: Overmark Freedom (2002-12 compact SUV style), fleet_cars.py `overmark_freedom`.
* Car #9 built: Halden Fairway (2006-12 mid-size sedan style), fleet_cars.py `halden_fairway`.
* Car #8 built: Bulward Haul 1500 (2009-18 style), in traffic and parked at its real share (fleet_cars.py `bulward_haul`).
* Cornerstone Christian (Emmanuel Christian) built by hand; every high school is now hand-built.
* Glass City Early College (Driscoll Center) built by hand.
* Glass City School for the Arts (TSA) built by hand: the Willys-Overland finishing plant.
* Glass City Tech (DeVilbiss / TTA) built by hand: Colonial brick, portico (campus `porticos`), cupola.
* South Glass (Rogers) built by hand: 2007 spine-and-pods plan under pitched metal roofs, flat gym.
* Hold On High (Waite) built by hand: battlemented Collegiate Gothic H plan, raised centre block, Gothic entrance pavilion; campus block option `merlons`.
* Overmark Glass City Assembly (the Jeep plant): new `tools/photoreal/industrial_layers.py` (LiDAR height bands to roof-level blocks for huge industrial footprints) and `landmarks/jeep_campus.json`; campus builder gained `docks` (with trailers), `vehicle_lots` (overmark / fleet / trailer), `lot_lights`, panel `joints`, `outline`; build_downtown places lot cars and lot lights from the campus queue.
* Cathedral second pass: twin front towers, limestone portal frame with arched entry, rose window, Plateresque multicolour tile roofs, buttress pinnacles, arched stained-glass windows, tiled apse cone, forecourt. Campus builder: `roses`, roof `mottle`/`tile`, arcade `z`/`qs`, block `band_tint`; belt-course faces drawn one-sided (two-sided coplanar faces rendered black).
* Zoo final pass: glass conservatory and greenhouse roofs with white ribs (roof `glazed`, `ribs`); limestone belt courses on the WPA brick buildings (block `bands`); mock rockwork in the bear/Arctic yards beside Polar Chill; red tile coping and glass pyramid skylights on the building west of the Carnivore Cafe; smoother boulders.
* Zoo: path furniture (park lamps, benches, bins along the paved walks; campus `props`, placed by build_downtown after the street-furniture assets load); stone animals rebuilt from many parts (resting big cat, seated bear; generic forms); conservatory porch given a flat roof; aquarium turrets in brick.
* Zoo: boulders, stone animals and gate piers re-textured in weathered limestone; smoother carved animals.
* Zoo: entrance gateways at the OSM gates (stone piers, lintel, red tile caps, iron gates; campus `gateways`) with a GLASS CITY ZOO sign on the west gate.
* Zoo eighth pass: amphitheatre rebuilt as 46 bench rows in six blocks with aisle steps and a stone stage with Moorish arches; Kingdom of Apes (green standing-seam hall, brick pavilions with glass pyramid skylights, mesh-roofed ape yard with climbing timbers; campus `netyards`); aquarium sign moved clear of the wall with an entrance and canopy under it; arches on the aquarium's shorter wall runs; stucco re-textured with weathering.
* Zoo seventh pass: north side (Africa!) buildings in ochre stucco with red tile copings and stone bases, mock rock round the big north building, thatched village huts and a timber overlook, warmer stucco, solid-colour boulders.
* Zoo sixth pass (research from zoo, HMDB and WPA sources): Ziems Conservatory rebuilt as a white-framed curved glass house with the greenhouse range; WPA buildings (aquarium, museum, reptile house, aviary) in salvaged brick with limestone arches and medallions, the aviary's arches filled with glass block; Carnivora and other red-tile buildings in stucco; Pheasantry wire aviary; Africa! savanna dirt with boulders; exhibit pools, ponds, the reflecting pool; blue compass plaza; brick walks; generic stone animals (original forms). Campus builder: `grounds`, `rocks`, `pools`, `cages`, `statues`, coloured `paving`, arcade `fill`.
* Zoo: quatrefoil medallions above the arches (arcade `quatrefoil`), smoother hip roofs (`cell` 0.75), aquarium sign shifted 7 m along its face.
* Campus builder `arcade` (arched dark openings with pale trim along long walls); zoo's big stucco buildings use it.
* Zoo amphitheatre tiers now render blue (roof colour, no parapet).
* Zoo fifth pass: clerestories on the large red-roof buildings; irregular footprints use `hipgrid` roofs, fixing the oversized Carnivore Cafe roof. Rule: statues and art pieces are never copied (owner).
* Our Lady of the Glass City Cathedral (Rosary Cathedral) first pass (`rosary_campus.json`).
* Zoo fourth pass: roof-level blocks (`zoo_layers.py`), paving from the aerial. Campus builder: `paving`, `per_block_ground` and `fences`. Zoo third pass: fences, aquarium cupola and turrets, sign verified. Zoo second pass: all 30 buildings on the site, amphitheatre tiers in blue. First pass: main buildings, amphitheatre tiers and entrance sign (`zoo_campus.json`).
* Half and Half Field (Fifth Third Field) built by hand with the Ratville stage and lawn; new `ballpark.py` kit and `*_ballpark.json` landmarks.
* Baseball team renamed Glass City Swamp Rats (owner's pick); ballpark is Half and Half Field (Fifth Third Field), Hensville is Ratville.
* University Hall (University of Glass City) built by hand with its 206 ft bell tower; the game replica's misplaced tower fixed and the model rebuilt; campuses can replace an older replica.
* The Glass Bowl (University of Glass City) built: sunken bowl, press tower, east decks, end-zone stands. stadiums.py: end-zone stands (dir), field-level heights (z_ref), press-tower levels. New tools/photoreal/osm_area.py.
* Woodpecker (Woodward) track is red (owner).
* Stadium pass finished: light towers de-duplicated or measured (Southland, South Glass, Saint James, Brick, Hold On, Northpoint), stands fixed (Southland, South Glass home side west, Kickoff, Hold On no east stand, Holy Cross no west stand, Northpoint and Saint James rebuilt stands from the aerial).
* Stadium pass: Windmill frame fixed, grandstands swapped to their real sides, six light towers; Old Money Hills stands re-measured (no lights in reality).
* Stadium pass: Old West and Woodpecker re-measured (they really have no lights); Silica Springs grandstand with wings, press box, four light towers, east stand removed. stadiums.py: extra_stands.
* Kingsferry: the high-school field is a track and practice field (grass, one stand, no lights); new Steinecker Stadium in town as the Monarchs' real home (four light towers, two stands, two press boxes). stadiums.py: football / surface switches, optional visitor stands, visitor press box and scoreboard.
* Stadium accuracy pass started. Southpoint (Mel Nusbaum): home grandstand and press box on the real (east) side at measured size, visitor stand west, two 28 m light towers. Press boxes face the field from either side.
* Ottawa Hills (town) is now Old Money Hills, like its school (was Velvet Ridge): place names, bus route 8, phone map.
* Toledo Technology Academy is Glass City Tech (Gearheads).
* Rossford is now Silica Springs (town, was Furnace Hill) and Silica Springs High School (was Bridge City High): place and school names, bus route 6, phone map, campus sign, stadium end zone.
* Maumee High is Stonebridge High School (Rapids), replacing Fallen Timbers (a real place).
* Perrysburg High is Kingsferry High School (named after the town): school names, campus sign, stadium end zones.
* School teams: an off-brand mascot and new colours for every high school, none matching the real school; real mascot and colours listed beside each (`source_data/school_teams.json`). Stadium end zones, trim and borders in the team colours, with the team word in an end zone. Hold On is the Ironmen (maroon and grey) to match the story canon.
* Stadiums by hand: Saint James Prep, Southpoint, Hold On, South Glass, Perrysburg, Southland (Bowsher).
* Our Lady of the Lake (Notre Dame), Cardinal Stritch (closed) and Five County Career Center (Penta) by hand.
* Tornado Alley (Lake), Portage River (Genoa) and Old Money Hills (Ottawa Hills) by hand.
* Windmill High (Springfield) campus and stadium by hand.
* Brick High (Clay) campus and stadium by hand.
* Whitman Central (Whitmer) campus and stadium by hand; no general buildings on hand-built stadiums.
* Glass City Christian (Toledo Christian) and Holy Cross Knights (St. Francis de Sales) by hand.
* Northpoint (Northview) campus and stadium, Southpoint (Southview) campus by hand.
* Perrysburg High campus by hand (hipped metal-roof classroom cross).
* Fallen Timbers (Maumee) campus, fields and stadium by hand.
* Bridge City (Rossford) campus and stadium by hand; campus "site" clears demolished footprints.
* Saint Brigid (St. Ursula) and Saint James Prep (St. John's Jesuit) campuses by hand.
* Downtown Catholic (Central Catholic) campus and stadium by hand.
* Woodpecker (Woodward) campus and stadium by hand; dome roofs.
* Old West (Scott) campus and stadium by hand; stadiums without a track; no ground gap round hand-built schools.
* Southland (Bowsher) campus by hand; `auto_campus.py` + per-school style files.
* Start (Kickoff) stadium by hand; stadiums in a field-local frame (any orientation); `stadium_trace.py`; no LiDAR trees on hand-built stadiums.
* Kickoff High (Start) campus by hand from LiDAR + aerial; `campus_trace.py` (LiDAR block drafts), `hipgrid` roofs, campuses keep general buildings and trees out.
* High schools by hand: campus builder (`tools/photoreal/campus.py`), sports-field kit (`tools/photoreal/fields.py`), aerial and LiDAR research tools (`aerial_ref.py`, `lidar_hag.py`). First school: Gatesboro (Northwood) PreK-12 campus with both buildings, the ball diamonds and the stadium.
* Field house = restrooms + concession stand (`tools/photoreal/fieldhouse.py`, spec under "fieldhouse" in the stadium JSON): hollow walls with real doorways and serving windows, MEN / WOMEN restrooms with stalls, urinals, sinks and mirrors, a concession stand with counter, popcorn machine, fryer, fridge, menu board and awning, ceiling lights, drinking fountain, bins. Practice hurdles removed (owner).
* Stadium fine details (owner: "go over fine details of stadium"), all placed from the aerial: team-area lines, team benches, finish and 100 m start lines with lane numbers, practice hurdles, landing mats (south D rubber now starts 63 m from midfield), discus cage with see-through netting and shot-put circle with sector lines, shelter at the north end of the home stands and visitor booth moved to their photo positions, shed south of the visitor stands. Field paint layers now sit 1 cm apart (the navy/purple border flickered through the turf at eye level).
* Gatesboro Geminis logo (`assets/logos/gatesboro_geminis.png`, `tools/photoreal/make_team_logo.py`): purple shield, silver rim, Gemini twins glyph, two stars, GEMINIS banner. Painted at midfield, 12 m across, upright for the home stands.
* Ken James Field north end (owner): the track is shorter on the GATESBORO end (north curve 5.3 m closer to the field, measured on the aerial) and "the wall", a 1 m concrete wall, curves round it just outside the track with a gate gap; sidewalk beyond; no chain-link fence there.
* Ken James Field uses the in-game town name: end zones read GATESBORO / GEMINIS (the team is the Gatesboro Geminis in game) and the midfield shield has a G (Northwood is Gatesboro in the game). Team colours purple and silver (owner): dark-purple end zones and border, purple shield, silver soccer lines, goalposts and trim, purple stand facings, press-box trim and scoreboard.
* Ken James Field (Northwood's Ranger Stadium) researched and rebuilt from the aerial photo and LiDAR: navy end zones with white serif NORTHWOOD / RANGERS, navy field border, midfield shield logo, gold soccer lines, charcoal 8-lane track with the sprint straight extended north, concrete apron, rubber south D with landing pads, visitor-stand navy risers and booth, the U-shaped field house north of the track, corrected home-stand length, darker greyer turf. Stadium decals and flat surfaces are draped on a grid (they had sunk into the sloped turf, cutting off letters and lines).
* Northwood Stadium end zones: NORTHWOOD and RANGERS in royal blue with a gold outline, read from midfield (owner: "Northwood rangers only").
* Hand-measured stadiums (`tools/photoreal/stadiums.py`, one JSON per stadium in `tools/photoreal/landmarks/`). First: Northwood Stadium, measured off full-density LiDAR: home stands on the west (15 rows, 1.2 m to 5.8 m, 73 m long) with the press box on top (16 x 6 m, to 9.3 m), visitor stands on the east (9 rows, 47 m), four light towers (24-25 m), scoreboard at the south end (top 7.8 m), goal lines 110 m apart; turf field with high-school markings, hash marks and yard numbers, a 6-lane track, gooseneck goalposts, chain-link fence; school colours royal blue and gold. Turf graphics beyond standard markings are not known yet.
* Turf and track are matte (sun glare made them pastel), darker turf green.
* Asphalt patches clipped to the road and draped (no more raised slabs at the curb); no parked cars along arterials outside the core and shop strips.
* Tile runner covers the whole game map with TILES_ALL=1 (Toledo grid first, then outward; tiles with no game chunk skipped; rural tiles with roads but few buildings are built, not skipped).
* Dumpsters only behind non-house buildings (shops, apartments, industry), never beside houses.
* Shop fronts only where there are shops (county commercial land use, OSM shops / retail, the downtown core); apartments, public housing (Weiler Homes), schools, churches and industry get windows on the ground floor too. Trees keep clear of render cameras.
* Render memory: a dense tile had ~2,500 materials (one per house paint), which alone pushed Cycles past 6 GB. Houses now share one material per wall kind / trim / roof and carry their real colours as a per-face colour attribute ("fcol"); house parts take the trim colour from their instance (INSTANCER attribute); commercial photo colours are bucketed. Renders run in a fresh process after the save (`render_views.py`), so the build's Python data is gone.
* Non-house buildings take their wall from the county photo (brick, buff brick, light / grey precast, painted colour) and their height from the county storeys when LiDAR is inflated; all houses share one mesh per material and previews only place 3D house parts near the camera (render memory).
* Real houses: county footprints and assessor records, LiDAR wings, photo colours and labels drive every house (`tools/photoreal/houses.py`), dressed with the game's 3D house parts; the first grid pass was discarded and the grid restarted.
* Sports: artificial-turf / grass football fields with yard lines and hash marks, a running track and bleachers with a press box round stadium fields (Northwood Stadium), courts with lines; houses under tree canopy no longer become 3-storey blocks (classified by eave, roof top capped). Owner-requested views: 914 Freedom St, the FARTA hub, Northwood HS field.
* Tile runner: builds run with a high OOM score so an out-of-memory kill hits the build, not the runner; a last-resort pass builds and saves a very dense tile without a preview (`norender=1`).
* Shapely overlays retry snapped / made-valid when GEOS fails on messy OSM geometry (tile (3,-2) failed on a park polygon).
* No dumpsters along house driveways (only alleys, lot aisles and plain service roads).
* Commercial strips keep curb-to-wall sidewalks (no tree lawn where shops front the street); the tile runner retries a tile with lighter preview settings if the render runs out of memory. Tiles done: (-1,0) Warehouse District, (-1,-1), (1,0).
* Nonstop tile runner `tools/photoreal/run_tiles.py` with progress in `tools/photoreal/tiles_status.json`; buildings / landmarks assigned to one tile by centre.
* Photoreal map expands to East Toledo (tile ET1): house and garage typologies, tree lawns, wooden utility poles with wires, curbs on the road edge; the builder takes any tile.
* Downtown 3D grass: instanced blade tiles on lawns near the camera, edge tufts, worn patches; render memory fixes (1K texture cap, shared car meshes, build data freed); stable hashing so builds repeat exactly.
* Downtown trash and grit: litter, gutter debris and grime, dumpsters and bag piles, manholes, storm drains and puddles, asphalt patches, graffiti; facade relief (window reveals, base grime, belt courses, cornices). Clutter limited to the cameras' surroundings when rendering (`detail_r`).
* Downtown street details: acorn and cobra-head street lights, parking meters, litter bins, hydrants, signal cabinets, tree grates, two tree species, and the 88 real downtown bus stops from GTFS with FARTA signs, shelters and benches. Bus system named **FARTA** (owner).
* Downtown photoreal build (`tools/photoreal/build_downtown.py`): landmarks re-dressed in photo-scanned materials, every other building with shader windows and storefronts, terrain-draped streets with curbs, paint, crosswalks, lamps, parked cars, the river and bridges, dirt pass.
* Owner: build the map in Blender first, photo accurate and fully photoreal, convert later. Pilot: Weiler Homes (Eastport Homes).
* `tools/photoreal/`: area extractor, Poly Haven CC0 asset fetcher, Blender area builder with the `weiler_row` typology and Cycles renders.
* Bushes: each is ~2,600 real leaf cards (elliptical cut-out, colour variation, light through) baked onto a dark core; 3 templates instanced (owner: "fix the bushes").
* Owner: the photoreal, dirty look is the style for the whole game (README art direction, CLAUDE.md rule 8).
* Wanted level: stars removed; a red/blue police light bar flashes across the top of the screen while the cops are on you (test `wanted_shows_police_lights_not_stars`). The lights shrink and calm as you get closer to escaping (`police.escape_progress()`).
* HUD: owner picked option B (cinematic minimal); `scripts/hud.gd` restyled: small muted minimap, ring meters, quiet cash/clock that fade when idle, weapon bottom-right.
* HUD options canvas (8 directions over a Weiler render): https://claude.ai/artifact/3qtVuGybyEnZ3fDPHQPgmb
* Dirt pass (owner: "make it dirtier"): `dirt_mix()` blends Poly Haven dirt textures and tinted stains through world-space noise masks: bare and dry lawn patches, grimy stained sidewalks and curbs, oil stains and grit on asphalt, splashback grime, rain streaks, efflorescence and eave soot on brick, moss on roofs, mildew on siding, stained canopies, fascia, sills, AC units; ragged bushes with dead patches; boarded / sheet / foil windows; 6,600+ pieces of litter, gutter debris and leaves, trash cans and bags at the row ends. Blinds are now one shaded panel (the slat version ran out of memory).
* Detail pass: real recessed window/door openings with reveals, two-pane sliders, blinds/curtains and dim rooms behind clear glass, steel double doors with lites, house numbers, stone sills, AC units; brick grime and rain streaks; hair grass near the camera; 186 wooden utility poles with crossarms, insulators, sagging wires and cobra-head lights.

## Full city rebuild + fleet cars (2026-11-27)
* Whole city rebuilt with the lived-in pass; `tools/push_city_data.sh` pushes data/ to the `city-data` branch in batches.
* Fleet #6 Overmark Trailhand (off-roader), #7 Swerve Grand Convoy (minivan).
* Fixed the wavy pattern on sidewalks and walls: the Bully texture pass baked sine-wave "stains" that repeated every
  tile (`make_bully_textures.py`); removed and all 99 painted textures regenerated. Debug A/B switch `GC_FX=nossil,nossao,hardsun,bias`.
* Screenshots: street-level auto shots now put the camera on the real ground (it sat at y 0, under the terrain).
* `tools/blender/fleet_cars.py`: per-model vehicle builder. First model: Corvane Stockman 1500 crew cab (fleet rank 1),
  `assets/models/fleet/car_corvane_stockman.glb`. #2 Corvane Dutchess sedan. Lofted-body toolkit (`conform` patches,
  clean `glasshouse` glass). Fleet models spawn in traffic and parked cars at their real Toledo share (`fleet_models.json`,
  `traffic.gd fleet_types()`); test `toledo_fleet_models_load`. #3–#5 pickups on a shared `pickup()` builder.

## Owner's character add-on (2026-11-27)
* Player model generated by the owner's Schoolyard Character Generator add-on (`tools/blender/schoolyard/`), with the
  17 mocap clips retargeted; `gen_character.py` headless driver; test `player_model_from_schoolyard_addon`.
* Yelly (the player) built from the owner's reference photos: face fitted to the photo (`face=`, `face_tweak=`), tight
  sponge curls (`SY_CURL_SCALE`), second outfit — white tee, jorts, pink socks and sneakers (`yelly.args`, `yelly_face.json`).
  Add-on: PINK crew socks, curl-size control, new SPONGE hair style and SHORT fade (Yelly: short rounded natural afro all around, matte fuzz; thinner lips).

## Lived-in windows (2026-11-21)
* Every house pane paints its own curtains, blinds or sheet and a parallax room behind; lit rooms at night
  (`shaders/window_interior.gdshader`). Own character system started (`tools/blender/glasshuman/`), then paused.
* Wooden utility poles (3 variants) with sagging overhead wires along alleys and alley-less residential streets.
* Road wear (patches, cracks, tar snakes, oil), manholes and storm drains. East Toledo chunks rebuilt.
* Back-yard fences (chain-link / wood, instanced panels) and Toledo-style trash and clutter: 30 models, 5 per kind of
  place (litter, residential bulk, alley, business, parking, industrial) on gutters, sidewalks, grass strips, paths, lots.
* Sidewalk wear (cracks, weeds, gum, dirt) and lived-in cars (grime, faded beaters with rust).
* `source_data/toledo_fleet.json`: estimated top-200 vehicles on Toledo roads (model + generation, body family, share).
* Toledo traffic study + driver styles (calm/rushed/reckless/elderly/impaired at night), weekday traffic pattern.
* 20-minute work backups (`tools/backup.py`).

## Bully look and 3D grass (2026-11-21)
* Art direction is now "4K upscaled Bully" on modern geometry: hand-painted texture set (`textures_bully/`,
  `make_bully_textures.py`), `scripts/look.gd` switch (`source_data/look.json`, `--look=classic`), warm soft lighting.
* **3D grass** (`scripts/grass.gd`, `shaders/grass.gdshader`): instanced blade clumps on every lawn within 46 m,
  wind sway, distance fade, snow. Test `grass_grows_on_lawns`.
* Character creator (MPFB2): photo face fitting, stylized mode; EASTGATE theater marquee; README is the complete brief.

## Smartphone (2026-11-15)
* **Phone (`scripts/phone.gd`):** Tab opens it; arrows move, Enter opens, Backspace goes back. Apps:
  * **Maps** - a map of the whole island (`textures/phone_map.png` from `make_phone_map.py`), 13 categories of
    places (my places, food, groceries, bars, ATMs, jobs, dealers, auto shops, gyms & bowling, ballparks & cinemas,
    fishing, homes for rent, police & hospitals), nearest first; Enter sets the **GPS**: purple route along the roads
    on the radar, distance in miles, a light beam at the destination, "You've arrived".
  * **GlassPay** balance, cash and recent transactions · **Jobs** apply/quit from the phone · **Messages** - every
    on-screen notice is kept here · **Contacts** - Mike's Towing brings your car to you ($150), boss, landlord, transit,
    Mom · **My Stuff** cars (GPS to them), businesses, home · **News** - the Glass City Gazette, headlines from the
    weather, Swamp Rats, police and economy · **Profile** - needs, stats, fish log · **Camera** - photo mode: zoom
    (Z/X or wheel), filters (normal, black & white, warm, vivid), Space saves a PNG to `user://photos` ·
    **Settings** - wallpaper.
* Saved as section `phone`. 1 new test. Fixed a crash when quitting while far-city meshes were still building.

## Needs, inventory, activities (2026-11-15)
* **Needs (`scripts/needs.gd`, `source_data/life.json`):** health and stamina (the Bible's only formal attributes),
  hunger and fitness. Hunger empties over ~30 game hours (starving slowly costs health); sprinting uses stamina; max
  stamina and sprint speed grow with fitness; fitness rises with the gym and running and fades slowly. Weight moves
  each day with calories eaten vs burned (shown in lb; a simulation, not a body ideal). HUD line under the job line.
* **Inventory (`scripts/inventory.gd`):** weapons / food / misc, no weight limits. I opens it; numbers eat food.
* **Activities (`scripts/activities.gd`, places in `source_data/activities.json` from `make_activities.py`),
  T at each place:** eat at restaurants and fast food; buy groceries (3 home meals + a snack) and cook at home;
  gyms (17) - an hour's workout; bowling alleys (9) - a 10-frame game with a timing meter (Space); ballparks (42) -
  watch the Glass City Swamp Rats (minor-league baseball, evenings on game days); cinemas (4) - a movie; fishing
  (20 spots on the river and creeks) - cast, wait for the bite, Space; 7 local species, biggest catches logged,
  fish can be cooked at home.
* 2 new tests (50 game tests + 9 data tests in all).

## Vehicles: roster, ownership, dealers, stealing, damage, shops, camera views (2026-11-15)
* **Roster (`source_data/vehicles.json`):** 18 made-up models from 10 made-up makes (Halden, Corvane, Takumi, Hanzo,
  Overmark - "built in Glass City", Bulward, Kessler, Strato, Pellam, Freightline), each with size, body shape,
  price and performance. AI traffic is built from it, weighted like real Toledo traffic (about 86 % ordinary sedans,
  SUVs, pickups, compacts and minivans; under 3 % sports/luxury/exotic). The old placeholder names borrowed from GTA
  (Vapid, Declasse, Karin, Bravado, Albany, Grotti, Brute) are gone.
* **Your cars (`scripts/vehicles.gd`):** you start owning a beat-up Corvane Dutchess; the other cars at the start are
  other people's. Owned cars are saved (model, paint, damage, upgrades, where you left them or in the garage).
* **Buying:** 41 dealerships from the map (25 new-car dealers, 16 used lots, made-up names). K at the sign shows the
  cars, 1-9 buys; used lots sell 6 cars a day at 40-70 % of new in worse condition. The car waits at the curb.
* **Stealing:** E next to a stopped or slow AI car takes it (1 star if seen; 2 for a police car); unowned parked cars
  too. Stolen cars show STOLEN on the HUD; drive one into your garage (G) and it's yours.
* **Damage:** hard hits lower the car's health; a damaged car loses power and top speed and smokes below 35 %; at 0
  the engine dies. Health shows next to the speed.
* **Auto shops** (the 48 auto-shop workplaces): P repair (4 % of the car's price per 100 % damage), C respray $250,
  U upgrade engine/brakes/suspension (3 levels each).
* **Camera views:** V cycles chase, far chase, hood, bumper, cockpit (no modelled interior yet).
* Car physics now follow each model's size, mass, power, grip and steering. 4 new tests; `@roster` screenshot.

## Jobs, businesses, homes (2026-11-15)
* **Jobs (`scripts/jobs.gd`, `source_data/jobs.json`):** 11 basic jobs (stocker, cashier, attendant, crew member,
  server, sales associate, mechanic helper, delivery driver, warehouse worker, line worker...) at 706 real workplaces
  with made-up names (`source_data/workplaces.json` from `make_workplaces.py`). Apply in person at the "Now hiring"
  sign (E) or on the phone job board (J, then 1-6; 0 quits). Clock in with E at the sign during your shift. On shift
  you earn the hourly rate near work plus a bonus per task: a yellow beam marks the spot (restock, move a load, take
  an order, serve a customer, or drive a parcel 300-900 m away). Paycheck to your wallet at the end of the shift;
  missing a shift by an hour is a strike, 2 strikes = fired. HUD line under the stars. No construction sites in the
  map data yet.
* **Businesses (`scripts/business.gd`, `source_data/business.json`):** buy any of those workplaces at its sign (B).
  Price from kind, size and location (downtown +35 %); about 2 %/day income, +/-25 %. Auto-deposit to the wallet, or
  turn it off (N) and collect in person (B).
* **Homes (`scripts/homes.gd`, `source_data/homes.json` from `make_homes.py`):** 220 real houses/apartments with
  made-up addresses and For Rent / For Sale signs. R rents (charged every 7 game days; can't pay = evicted), B buys.
  At your home: E sleeps until 8 AM and saves; G stores the car next to you in the garage or takes it out.
* Saved sections `job`, `business`, `home`. 3 new tests. Sirens drive past cars that have pulled over; pedestrians
  only wait for moving cars on the street they're crossing; steadier service/police tests.

## Police: traffic stops, closing in, helicopter (2026-11-15)
* **Traffic stops:** a patrol car that sees you more than 15 mph over the limit, or running a red light, lights up
  and follows you ("Police: pull over!"). Stop within 30 m for 3 s; the officer checks your license (4 s), then it's a
  warning (30 %) or a ticket paid from your money: speeding $75 + $6 per mph beyond 10 over, red light $150. Drive
  off (130 m away, or not stopped in 25 s, or leaving mid-check) = 1 star for failure to stop, and that car chases you.
  1 minute cooldown between stops. During a chase a red light still adds a star.
* **Closing in:** units within 50 m of you that can see you leave the road and drive straight at you, stopping
  about 6 m away; they rejoin the roads when the chase ends or you get 90 m away (`traffic.gd` free-driving mode).
* **Helicopter** at 4+ stars: circles you (or where you were last seen) at 55 m, sees you from 130 m, so it's harder
  to lose; searchlight at night.
* Settings in `police.json` (`traffic_stop`, `helicopter`, `approach_*`). 2 new tests. Far-city worker threads no
  longer touch the streamer node (a shutdown crash).

## Money and wanted level (2026-11-15)
* **Money (`scripts/money.gd`, `source_data/economy.json`):** cash plus a digital wallet in a made-up payment app
  (placeholder name "GlassPay"). You start with $120 cash and $400 in the app. Paying takes cash first, then the app.
  72 ATMs, one outside every bank (made-up bank names, `source_data/atms.json` from `make_atms.py`):
  E withdraws $100, R deposits all your cash. Drinks at the bar counter cost $7. Saved (section `money`). HUD top-left.
* **Wanted level (`scripts/police.gd`, `source_data/police.json`):** hitting a car (1 star), hitting a person (2),
  ramming a police car (2), running a red light in front of police (1). It counts if police see it or a bystander
  reports it. Police units (stars, +1 from 3 stars) come with sirens, re-routing to where you were last seen. Stay out
  of sight 12 s + 5 s per star and you lose them (stars blink while they search). If a unit stops next to you while
  you're stopped: busted - one night in jail (Bible), released 8 am outside the nearest police station, fined $150
  per star. Your car now physically bumps AI cars. Police/fire/hospital locations in `source_data/stations.json`.
* `@chase` screenshot shot. 2 new tests.

## NPC schedules and stats saves (2026-11-15)
* **NPC schedules (Bible stage 3), `source_data/npc_schedules.json`:** pedestrians have roles (worker, student,
  shopper, resident, night owl), each with an hourly routine per area type (downtown, near bars, residential) and
  goals by hour (head downtown, home, to the nearest bar, or wander). How many people are out, and who, now follows
  those routines; walkers steer toward their goal at corners and cross the street when it's on the other side.
* **Stats (`scripts/stats.gd`), saved as world-state section `stats`:** distance walked and driven, top speed,
  days played, bars visited, emergencies seen. Time tests now restore only the clock section.
* Traffic doesn't cap itself before the road graph is measured (a flaky start-up case).

## Public services (Bible stage 3) (2026-11-15)
* **Buses:** 12 Glass City Transit routes from downtown to each town (`source_data/bus_routes.json`, made by
  `tools/pipeline/make_bus_routes.py` because the real route data couldn't be downloaded). Buses follow their route,
  obey one-way streets, stop about every 350 m for 7 s; stops get blue sign posts. Up to 4 buses near you.
* **Emergencies (`scripts/services.gd`):** every 1-3 minutes an incident happens near you and a police car, ambulance
  (new) or fire engine (new) drives there on the shortest route with flashing lights and a siren, through red lights
  at reduced speed, stays 30 s on scene, then rejoins traffic. Cars ahead pull right and slow down. HUD notice.
* Siren sound added to the procedural audio. Pedestrians may cross past a bus waiting at its stop.
* Chase-cam screenshots: `@bus` / `@responder` shot names. 2 new tests.

## Rough edges (2026-11-15)
* Traffic count now scales with how much road is near you (`traffic.json` `budget.cars_per_road_km`), so a lone
  country road no longer gets every car in the budget (it jammed).
* Far city has its own shader (`shaders/hlod.gdshader`): lit windows at night (window grid by floor and bay,
  occupancy by hour, like the near facades), slightly brighter to match the detailed materials, and guards against
  zero normals in merged meshes (they made coloured speckles).
* `--hour=H` for demo/screenshot runs.

## Performance, countryside, data, driving feel, audio, world state (2026-11-15)
* **Far city (HLOD), `scripts/hlod.gd`:** past the detailed streets the city is drawn as one merged low-detail mesh per
  400 m region (no porches, curbs, lines or shadows; ground coloured from the aerial photos), out to 3.2 km. Detail
  now loads whole regions so near and far never overlap. Benchmark peak draw calls **4,699 -> 2,711** (budget 3,000),
  peak loaded chunks 455 -> 116, and the skyline is visible from anywhere instead of ending at 650 m. `--no-hlod` turns it off.
* **Countryside:** crop fields (wheat, corn, soy, hay, plowed; new crop-row texture `textures/field.png`) fill the
  made-up land; farms are about twice as dense (about 1,180).
* **Map data:** aerial photos for every real-area chunk (16,000 new); LiDAR building heights and county records re-run
  over all real tiles.
* **Slippery roads:** wet roads cut tyre grip about 28 %, snow about 55 % (`climate.json` `surface.grip`); AI traffic
  drives slower on them.
* **Audio, `scripts/audio.gd`:** procedural (no sound files): engine with a 6-gear rpm model and wet-tyre hiss, rain,
  gusty wind, distant city hum, thunder after lightning. Levels in `source_data/audio.json`; `--mute`.
* **World state (Bible stage 3), `scripts/world_state.gd`:** one versioned save file with sections that any system
  registers (`clock`, `player`). Autosaves every 2 minutes and on quit; the game resumes where you left off
  (`--new-game` to start fresh). Old saves migrate.
* Pedestrians no longer walk a sidewalk that would overlap another road running alongside (found once more of the
  map loads at a time).
* 4 new game tests (grip, audio, far city, world state); `--only=name` runs a subset. 38 game + 9 data tests pass.

## Island countryside and town names (2026-11-15)
* The island is now real data in the middle and made-up countryside around it: about 690 farmsteads (house, barn,
  some silos, driveways), 160 woodlots, 4 villages, 101 real roads continued outward and a 166 km coast road.
* Real data is clipped to the real box (roads split at the edge so made-up roads join the traffic graph).
* New parody town names (Glass City, Pinewick, Kingsferry, ...) and river/lake names (Stone Ridge River, Northfork River,
  Mallard Creek, Lake Glassmere), from `source_data/place_names.json`.
* Build box grown to the whole island (`tools/build.sh`); all real tiles are staged in `osm/city_all`.
* Known limits: no aerial imagery or LiDAR for the made-up land yet (plain green ground); fields are not drawn.

## v0.5 (in progress), Step 3a: time of day and weather
* **Clock and calendar:** 1 real hour per game day (decision log 2026-11-14); 4 seasons × 12 days, weekdays, years.
  HUD shows time, date and weather. F6 = time ×60.
* **Sun path:** computed from Toledo's latitude and the season (DST honoured), so a June sunset is around 9:10 pm and a
  December one about 5:10 pm. A moonlight takes over at night.
* **Sky:** night, dusk and day palettes; a cloud layer that thickens with the weather; golden-hour colours.
* **Night lighting:** lit windows on every textured building (emission masks made by `make_textures.py`) and on
  facade-shader buildings (per-room warm and cool light, occupancy by hour), plus glowing street lamps.
* **Weather:** clear, partly cloudy, overcast, rain, thunderstorm (with lightning), fog and snow; spells follow
  per-season odds from `source_data/climate.json`; rain and snow particles; looks blend over about 45 game minutes.
  F7 cycles the weather.
* **Persistence:** time and weather are saved on quit (`user://world_state.json`).
* 6 new in-game tests and 1 new data test (23 total).
* **Street lamps:** about 4× more downtown (the map builder had been dropping every lamp that stood on a sidewalk);
  each casts a warm pool of light, and the 24 nearest the camera give off real light.
* **Car lights:** headlights at night or in dark weather (real spotlights on the driven car); tail lights brighten
  when braking.
* **Wet and snowy ground:** rain darkens roads and makes them glossy (lamp light reflects), then they dry over a few
  hours. Snow builds on flat ground and roofs, roads stay clearer than sidewalks (plowed), it melts by season, and
  melting leaves slush.
* **Traffic (step 3b part 1):**
  * The pipeline exports the drivable road network per chunk (segments with OSM node ids, road class, lanes,
    one-way, speed limit) and 11,030 intersection controls.
  * Controls are inferred from road classes: signals where major roads meet, stop signs on side streets,
    all-way stops on 4-way residential corners. Real OSM signal data replaces this automatically once
    `osm/extra/signals.json` downloads (Overpass was overloaded).
  * Up to 60 cars around the player (`source_data/traffic.json`), with density by hour, weekend and weather.
    The mix is ordinary Toledo traffic (sedans, SUVs, pickups, minivans, vans, box trucks, transit buses, rare
    sports cars and police cruisers; fictional makers).
  * Cars keep their lane, follow at safe gaps (Intelligent Driver Model), slow for turns, stop at red lights and
    stop signs, yield, drive slower in rain and snow, and stop for the player and the player's cars.
  * Headlights and tail lights glow at night. Cars are one draw call each plus their lights.
  * 6 traffic tests.
* **Pedestrians (step 3b part 2):**
  * Up to 80 people walk the real sidewalks (road widths now exported per segment). They turn at the
    corners and never walk down the median of a divided road.
  * They cross only at intersections: on the walk phase at signals, otherwise when no car is close. Cars
    stop for anyone in the crosswalk.
  * 32 procedural people (skin tones, clothes, heights, builds, some in dresses), with walk cycles animated
    in the shader (one draw call each). About half put up umbrellas in the rain.
  * Density by hour, weekday, weather and area (downtown vs. elsewhere); `source_data/pedestrians.json`.
  * 5 pedestrian tests.
* **Names:** all 184 schools in the full region have fictional names (`source_data/school_names.json`); University of
  Toledo is the University of Glass City. Every street has a parody name (`source_data/street_names.json`, 4,416
  names); numbered streets and routes keep their numbers.
* Test harness now fails a test that crashes instead of silently skipping it.
* Fix: window emission masks lit whole walls (Godot's emission ADD operator); now MULTIPLY.

## v0.4 (in progress), Stage 0 foundation + realistic city
### Foundation (Bible stage 0)
* Project renamed **GLASS CITY**; development bible v1.0 added under `docs/`.
* Git repository; generated data kept out of git; pipeline scripts and hand-authored data moved into the repo
  (`tools/pipeline/`, `source_data/`).
* `tools/build.sh` (one-command city rebuild), `tools/run_tests.sh` / `.bat` (all tests),
  `tools/run_benchmark.bat`.
* Automated tests: 9 in-game tests and 7 data tests.
* F3 performance overlay and `--benchmark` mode with JSON report; budgets in `docs/PERF_BUDGETS.md`.
* Docs: architecture, build, coding standards, data sources and licence register, performance budgets.
### City
* Whole map rebuilt on Lucas County footprints (132k) with county records: era- and material-correct house
  siding/brick, porches, garages, roof shapes; apartments, offices, hotels, churches and schools styled by record.
* Downtown: exact LiDAR massing for 670 buildings (0.5 m grid) with squared-up outlines; hand overrides with sources
  (One SeaGate tower, DiSalle, Four SeaGate, ProMedica Senior Care, Hotel SeaGate removed, Secor carved out of the
  convention centre).
* Facade shader: parametric windows, brick/stone coursing (with distance fade), storefronts and curtain walls;
  25 buildings matched to photos or published facts; era brick palettes; Italianate arched windows on pre-1900 brick.
### Bars
* 48 bars, 15 brands: neon signs, awnings and doors on the street; an enterable themed interior per brand (E to enter/leave).
### Fixes
* Leaving a bar after the world had re-centred put the player in the wrong place. Fixed: the return point is now
  stored in world coordinates (covered by test `bar_exit_after_origin_rebase`).
* Standart Lofts facade had been put on the wrong building (now 34 S Erie).

## v0.3: real-looking Toledo
LiDAR heights and roofs, landmarks, Anthony Wayne Bridge and Skyway, ballparks, aerial imagery, parody sign names.

## v0.2: whole city
## v0.1: downtown prototype

## Polish pass 3
- 2026-12-08: rivers, second pass. The lower reaches are drowned river mouths at Lake Erie's level: a DEM river level within 0.8 m of the lake is now the lake's level, blending into the measured level over the next metre (rivers.py `river_level()`), so creeks meet the Maumee without a step. `add_rivers.py --relevel` re-levels built cells (river water and older OSM creek polygons, both ways) and lowers the ground under bridges, which the DEM had draped at deck height and which hung in wedges once the river was cut out, to a bank sloping up from the water (`banks_under_bridges`, only where a bridge deck is right above). Done in 96 cells. Still on a new build: build_downtown drapes that ground from the DEM, so the bank fix runs in place only (run add_rivers.py --relevel after rebuilding a river cell).
- 2026-12-08: pools added to all 299 city and town cells: 1,356 pools (913 in-ground, 443 above-ground). Rivers in 129 cells. A fresh build (r09_c+09_clay) runs the new river / pool code cleanly.
- 2026-12-08: map leftovers (owner: "3"). (1) Rivers and creeks: every water body used to be drawn flat at Lake Erie's level (174.4 m) and most of the Ottawa River had no water polygon at all, so bridges crossed dry grass (Detroit Ave, Douglas Rd) and Swan Creek floated above its banks. New `tools/photoreal/rivers.py` (exec'd by build_downtown) follows every OSM river / canal / stream line: a level every 4 m from the hydro-flattened LiDAR ground across the channel (low percentile, running median, never rising downstream), water out to where the ground rises 0.10 m above it (always at least a minimum width, carried on under bridges where the DEM holds the deck); water under 20 ha is drawn at its river's level (`drape(flat=f(x, y))`), the Maumee and lake stay flat. `tools/photoreal/add_rivers.py` adds them to built cells in place (ground faces split exactly along the shore, trees out of the channel): 129 cells (106 main, 23 town pieces). (2) Graffiti on freight cars was already built (trains.py + graffiti.py): the "still to do" note was stale. (3) Saint James Prep's stadium (stjohns_stadium.json) is outside the condensed map (Airport Hwy): nothing to build. (4) University of Glass City: `landmarks/utcore_campus.json` hand-builds Savage Arena (1976 precast hall, roof drum, 2008 glass-and-brick entrance, the 90 ft steam stack), Carlson Library (1973 New Formalism: brown brick, tall arched slots between the piers, penthouse, 2017 east glass wall) and the Student Union (red brick, pitched grey roofs, the fountain on Centennial Mall); r08_c-06 / r08_c-07 rebuilt. (5) Swimming pools: none were drawn before. `tools/photoreal/pools.py` builds every OSM pool (336) and aerial pool plus backyard pools behind a stable share of houses (in-ground with deck and coping behind bigger houses, round above-ground pools behind smaller ones), clear of buildings, roads, LiDAR trunks and other pools; `add_pools.py` adds them to built cells in place, build_downtown on new builds. Shared helper `cellcut.py` cuts a shape out of a built cell's ground exactly along its edge. New `lookat.py` renders a cell from any camera spot. Town pieces (tags like r02_c-14_sylvania) read their study from rows/r02_c-14.
- 2026-12-08: docs: Unreal plan notes DLSS 5 (owner: the finished game moves to Unreal for performance).
- 2026-12-08: map cars are ONE object each (parts joined, per-face materials kept): the Jeep plant cell holds 8,329 parked cars and at ~110 parts a car (~900k object instances) it ran out of 8 GB; now the densest cell renders at 5.8 GB peak. 112,239 parked cars swapped across all 505 cells. New `tools/photoreal/lotview.py` renders a raised view over a cell's densest cluster of cars.
- 2026-12-08: the photocar fleet is in the photoreal map. `tools/photoreal/map_cars.py` makes a map version of every model (modifiers applied, decimated by part, ~58k triangles instead of ~390k; materials kept so each parked copy picks its own paint and dirt) into WORK/photoreal/lib/src_fleet_<model>.blend plus `fleet_map.json` (length, width, Toledo traffic share). `tools/photoreal/swap_cars.py` swaps the old low-poly parked cars in every built cell in place (no rebuild): each becomes a map car no more than 0.35 m longer, picked by traffic share from a stable set of at most 24 models per cell (all 99 at once ran a dense cell out of 8 GB; with 24 a dense cell renders at 5.9 GB peak), turned +90 degrees (old models faced +Y, new face +X); Jeep plant lots stay Overmark; freight cars are untouched. build_downtown.py now parks the same way on new builds (`GC_OLD_FLEET=1` keeps the old glbs). streetcheck.py counts `underlay_road` as road (it found no road after the underlay split and rendered nothing).
- 2026-12-08: SUV face kits are converted onto each base body (they are in Grand Ridgeback coordinates; on the narrower Halcyon and Ridgeback 05 bodies lamps reached past the corners and smeared), and `reshape(hood_dz=)` moves the face with the hood. New `tools/blender/rearview.py` renders a rear three-quarter studio view. All 99 models rebuilt and checked.
- 2026-12-08: owner: "Fix all of things you listed". (1) SUVs: new `reshape()` changes a body's silhouette (rear rake, roof drop toward the back, hood height, greenhouse height, beltline kick-up; side glass follows), with a shape per SUV in `SHAPES`, so upright truck-based SUVs and raked crossovers no longer share a few bodies. (2) Full-size vans: their own body (short sloping hood, tall slab sides, flat roof, vertical back with split barn doors via face `barn`, tall corner tail lamps); the Halden E-Hauler is a passenger van, the Corvane Courier a windowless cargo van; `cowl_d` sets a shallower cowl strip for steep windscreens. (3) Trapezoid and hexagon grilles are real outlines (narrower at the top) with a thin chrome surround and bars that stop at the outline (`grille` may be a point list with `grille_mesh=None`, `surround_w`), instead of a big rounded box that sat proud of the nose. 36 affected models rebuilt.
- 2026-12-08: all 100 fleet ranks built (99 models; rank 86 shares rank 46's car) as `.blend` with per-copy paint and dirt, in the work folder `/home/claude/cars/` (not in the repo: about 4 MB each). New `tools/blender/mixlot.py` renders a parking lot of different cars as collection instances.
- 2026-12-07: the side cut-off for face outlines is replaced by a wrap-depth limit: a front or rear outline may wrap at most 0.75 m round the corner (keeps wraparound lamps whole, stops long smears along the sides). Cars built under the cut-off are rebuilt.
- 2026-12-07: lamp and grille outlines seen from the front or rear no longer land on the body side (rays hitting a surface facing sideways are dropped); the Halcyon and Drifter lamps had smeared a dark band along the fender and red streaks on the rear quarter.
- 2026-12-07: `tools/blender/variety_check.py` renders eight parked copies of a car as collection instances to check per-copy paint. Note: a single object's random value comes from its name, so studio previews of `body` always show the same colour; instances in the map each get their own.
- 2026-12-07: car specs for fleet ranks 21-100 (79 new models; rank 86 repeats rank 46's car). New `rescale()` resizes any proven body (sedan, SUV, pickup, off-roader, van) including pickup beds and off-roader doors, with face kits per body kind (grilles: wide, trapezoid, slim, chrome, waterfall, split, hexagon, oval; lamps: swept, box, tall, slit, twin-round; tails: wide, vertical, rings). `FLEET100` lists the model for each rank. Builds queue with `/home/claude/runall.sh` (one at a time, skips built ones).
- 2026-12-07: cars get variety. Each parked copy picks its paint from the real US colour mix (white, black, grey, silver, blue, red, beige, green...) and its own amount of dirt, from Object Info Random; parts in the body colour are joined into the body so a car is one colour. New `trim=B` option: pickups get steel wheels and a toolbox, SUVs and minivans roof rails with crossbars, sedans a spoiler, dark wheels and tint. `paint=#rrggbb` still fixes a colour for previews. Fleet capped at 100 models.
- Player is visible in the driver's seat (legless seated body) through tinted see-through windows on drivable cars.
- Bowling has a graphical aim meter (red / yellow / green sweet spot) instead of a text bar.
- Inter is the project-wide UI font.

## Overhaul (playtest feedback)
- Ground: no more aerial-photo smears. Lots use the blurred photo only to decide lawn vs paving; new grass and concrete-slab textures.
- Your starting cars park in the curb lane of the real street, with a clear run ahead of your own car.
- GPS: proper A* routing (one-way streets ignored on foot); the route starts at you and ends at the place.
- Place signs sit just past the curb and their text shrinks to fit.
- Phone: portrait phone in the bottom-right (money and stars stay visible), status bar, app-icon home grid with a message badge, coloured app headers and card lists.
- Street furniture beside lamps: hydrants, trash cans, benches, news boxes, mailboxes.
- Building windows are glossy and pick up the sky; no more yellow "spreadsheet" squares by day. Downtown towers get storefront ground floors (city rebuilt).
- Denser traffic (90 cars max, 26 per road km).
- People: rounded torso and shoulders, idle breathing / weight shift / arm sway, soft rim light.
- Night: brighter sky and ambient, stronger moon and street lamps, a soft fill light on the player.
- Police: spawn closer (60-200 m), more units from 2 stars, faster dispatch.
- Minimap: a live top-down picture of the city (roofs, lawns, water, trees) under the road lines.

## Polish pass 4
- Emergency vehicles: glowing red/blue light bars that alternate (readable by day).
- Faces: eye whites, irises and pupils, eyelids, ears, lips; hands with thumbs.
- Title screen: clear air for the skyline (less haze); repeated notices refresh instead of stacking.
- Minimap picture refreshes twice a second (cheaper).
- Fishing: rod, line and bobber, plus a bite widget (only at fishing spots).

## Core mechanics pass
- Driving retuned from measurements (new feel probe test): family sedan 0-60 mph ~5-6 s, 60-0 braking ~25-30 m,
  stays on its wheels in a 60 mph swerve. Teleports/tows/rebases no longer register as crashes.
- Injury and death: hard landings, being hit by traffic, big crashes and bailing out of a moving car hurt you; red
  damage flash and a low-health pulse. At 0 health: WASTED, wake at the nearest hospital (bill, 6 hours gone,
  wanted level cleared). Falling in the river costs health instead of a fake "wasted".
- Getting out of a car picks a free spot (driver side, passenger side, front/back, or over the roof).
- Camera collision ignores passing traffic (no more camera jumps).
- F gets in and out of cars; E is only for using things (no more applying for a job when you meant to get in your car).
- Pedestrians hit by a car are knocked down (thrown, land, lie there) and get up and run, or stay injured and an
  ambulance is sent; people nearby scatter. Police still log it as a crime.

## Hand-to-hand combat (Bible section 14)
- Left click punch (tap for jab-cross-hook combos), right click kick, hold Q to guard (blocks ~80%), Ctrl to dodge.
- Auto lock-on to the nearest person in front; you turn to face them; red marker + their health over their head.
- People have health; hits make them flinch, heavy hits can floor them, at 0 they go down (get up later and run).
- Some fight back (step in, guard up, throw punches that hurt you), the rest run; bystanders scatter.
- A witnessed assault is a crime (1 star). Punches cost stamina; tired fighters swing slower.
- Poses come from the people shader (punch, kick, guard, flinch). Street furniture no longer renders inside-out.

## Advanced fighting AI
- Fighter styles (life.json-overridable): boxer, brawler, kicker, grappler, dirty - each with its own move mix,
  speed, guard, slip rate and nerve.
- Telegraphed moves: jab, hook (staggers), front kick (pushes back), leg sweep (puts you down), shove, tackle
  (lunges from ~3.5 m, takes you down and PINS you - mash Space to break free while they rain ground punches),
  stomp / ground punches when you're down.
- Opponents circle and keep range, block or slip when they see you wind up, counter after a block, and only two
  press you at a time while friends who joined circle. Beaten with low nerve they run or put their hands up.
- They adapt to how you fight: turtle behind your guard and they grab and shove; spam punches and they block and
  counter; dodge a lot and they sweep.
- You: tap Q right before a hit to PARRY (they stagger, your next hit x1.5), Z / middle click to tackle someone,
  ground punches on a downed opponent, Space to get up faster. Tackled opponents get up swinging.
- HUD: struggle meter when pinned, knockdown prompt.

## Weapons (Bible section 14)
- source_data/weapons.json: bat, knife, pistol, pump shotgun, carbine rifle, grenades; ammo types; 8 gun stores
  (E at the sign: buy guns and ammo with number keys).
- 1-6 select fists / melee / pistol / shotgun / rifle / grenades. Hold right mouse to aim (over-the-shoulder camera,
  crosshair, soft lock-on near the crosshair), left mouse to fire (rifle is automatic), R reload (auto when empty),
  C crouch. Hip fire spreads wide; moving spreads more; crouching tightens it. Headshots x2.5.
- Hitscan through the crosshair: people (capsule test), your cars (damage), the city (impacts); tracers, muzzle
  flash, procedural gunshot and explosion sounds, hit markers. Grenades arc, bounce and blow after a fuse
  (knock people and cars around, hurt you if you're close).
- People shot go down injured (ambulance comes); gunfire makes everyone nearby run; melee weapons swing through
  the fighting system with more damage and reach.
- Police: gunfire, shooting people or officers, explosions are serious crimes; a burst of fire is one incident.
  At 3+ stars (2 if you're armed) officers leave their cars armed (rifles at 5 stars) and fight on foot: they keep
  distance, strafe, aim (telegraphed), fire bursts, need a clear line to your chest (cars and walls are cover,
  crouching helps), move up when they lose sight of you. Some dirty fighters carry a pistol.

## GTA V-style gunplay and gun stores
- Controls now follow GTA V: Tab (hold) weapon wheel - time slows, move the mouse to pick, release; Up arrow
  takes the phone out (Backspace puts it away).
- Q snaps into cover against the wall or car in front (back to it, crouched behind low cover, slide along it,
  push away to leave). Aiming from low cover pops you up; firing without aiming is blind fire (wild).
- Right mouse hard-locks onto the person in front (hostiles first); the camera tracks them, nudge the mouse to
  fine-aim (go for the head), flick it to switch targets. Red lock marker.
- Recoil climbs the muzzle and kicks the camera; screen shake from firing and blasts; muzzle flash sprite;
  bullet holes on walls (decals); armed people drop their gun when they go down - walk over it to pick it up.
- Walk-in gun stores: shop floor with a glass counter, wall racks and a clerk. At the counter: GTA-style menu
  (categories, weapon on a turntable, stat bars, prices), ammo, attachments (scope = tighter + zoom, extended
  magazine, suppressor = quiet: no flash, people/police barely hear, grip = less recoil/spread, flashlight at
  night) and finishes (black, olive, tan, steel, gold, pink) shown on the gun.

## Own look for weapons and the gun store
- Weapon models with real proportions (scripts/gun_models.gd): slides, angled grips, trigger guards, sights, rails,
  barrels, pump forends, curved magazines, tapered stocks, a turned bat, a clip-point knife, grenade spoon and pin;
  attachments and finishes show on them; merged per material.
- Gun store interior redesigned as a Glass City armory in an old brick warehouse: photo brick and polished
  concrete, steel columns, exposed ducts and pendant lamps, a dark slatwall of long guns lit by cool LED strips, a
  backlit pistol cabinet, a walnut-and-glass counter, a window onto the shooting lanes, the store name in neon.
- Store menu in its own style: smoked-glass panels with an ice-blue accent, breadcrumb pills, segmented stat bars
  with your current gun as a comparison tick, weapon card, keycap hints; the gun turns on a lit display disc.
- Weapon wheel redrawn: a segmented glass ring with weapon silhouettes, ice-blue selection, the world dims.

## Blender model pass 1: street props, street lights, cars, weapons
- New Blender pipeline (bpy 5.0 as a Python module, `tools/blender/`): scripts build or convert models and export
  `.glb` into `assets/models/`; `scripts/model_lib.gd` loads a .glb into one ArrayMesh for MultiMesh/instance use.
- Street furniture: real CC0 photoscans (Poly Haven fire hydrant, metal trash can) decimated to ~2k tris in Blender
  (`decimate_scan.py`), plus Blender-modelled USPS-style mailbox, newspaper box and park bench (`street_props.py`).
- Street lights: modelled cobra-head light (tapered pole, swept arm, head, glass bowl bound to the day/night lamp material).
- Cars: `cars.py` generates every body type (sedan, coupe, sports, hatch, wagon, SUV, pickup, van, box truck, bus):
  lofted sections -> subdivision with creased shoulder/roof lines -> side-only wheel-arch booleans -> glass/trim/paint
  by region -> raycast-placed head/tail lights with housings, grille, bumpers, plates, mirrors, handles, door seams.
  `traffic.vehicle_mesh` scales the body to each roster size and re-codes it into the car-paint vertex conventions;
  police get white door panels. Wheels stay the game's own (now on every modelled body).
- Weapons: `guns.py` models pistol, shotgun, carbine, bat, knife, grenade and every attachment per weapon;
  `GunModels.build` uses them (finish colours still apply), old code is the fallback.

## Blender model pass 2: realistic people
- `tools/blender/people.py` builds 8 body variants (male/female x three ancestries + a heavier build) from the
  MakeHuman CC0 base mesh and targets (`tools/blender/mh/`, see SOURCE.md): arms reposed from the A-pose with the
  real rig's skin weights, elbows relaxed, stature normalised, decimated with the face kept dense (~4.5k tris body).
- Every vertex is tagged for `pedestrian.gdshader`: UV2 = part + blend weight (smooth hips/shoulders), UV = knee /
  elbow bend weight and joint height. The shader now bends knees through the stride and elbows at rest, in guards
  and when running, and rotates normals with the limbs.
- Faces carry regions (head, scalp, jaw, lips, neck, chest, hips, arms, hands, legs, feet). `humans.gd` dresses each
  person from their look: skin regions, a separate softened garment shell for clothes (tee / long sleeves / open
  jacket over a shirt, jeans / shorts / dress with the base mesh's skirt), beard on the jaw, hair or cap on the
  scalp (+ long-hair drape, bun, cap brim), real eyes (white/iris/pupil), brows and sneaker shells with soles.
  One draw call per person as before; the old code-built person is the fallback.

## Sky with substance
- `shaders/sky.gdshader` replaces the procedural gradient sky: deeper saturated zenith over a bright hazy horizon,
  warm forward-scatter glow around the sun and a dusk band toward it, limb-darkened sun disc; drifting cumulus with
  puffy relief (density read as a height map and lit by the sun), self-shadowing toward the sun, grey bellies,
  silver linings and aerial perspective into the horizon; high cirrus streaks; an overcast stratus sheet for bad
  weather; stars, moon and dark night clouds lit from below by the city glow.
- `time_of_day.gd` drives it from the climate palette and weather (fair-weather cumulus even on "clear" days, more
  cover, overcast and storm-dark bases as weather worsens). The sky's lighting probe updates incrementally with a
  cheap cloud pass. Demo shot `@sky` frames the sky over the street.

## Real-building replicas (Blender, one by one)
- Pipeline: `source_data/replicas.json` (candidates: every Toledo building with a Wikidata link in OSM + the
  downtown landmarks) -> `fetch_refs.py` / `fetch_named.py` (reference photos from Wikimedia Commons, reference
  only) -> `replica_massing.py` (exact LiDAR footprint/tiers per building) -> hand-written
  `tools/blender/replicas/<key>/spec.json` (floor rhythm, bays, window groups, piers, belts, cornice, storefronts,
  curtain walls, or composed parts with gable/hip/pyramid roofs, towers, arched and rose windows) ->
  `tools/blender/replica.py` -> `assets/models/bld_<key>.glb`.
- The city build leaves out a replica's generic geometry (and any footprint inside it); `scripts/replicas.gd`
  places the model in its chunk with trimesh collision, binds materials by name to the PBR textures and lights a
  share of the windows at night.
- Builder features: punched masonry facades (window groups, end bays, arched heads, transoms, sills, piers, belts,
  cornices, parapets, battlements), curtain walls, solid walls, Art Deco spandrels, storefronts, per-LiDAR-tier specs,
  outline orthogonalisation for noisy LiDAR, composed parts (gable/hip/pyramid/mansard roofs, towers, pinnacles,
  rose windows), giant-order porticos with or without pediments, domes on colonnaded drums with lanterns.
- Done so far (11): Nicholas Building, Fiberglas Tower / Tower on the Maumee, Fifth Third Center at One SeaGate,
  PNC Bank Building, Michael DiSalle Government Center, Spitzer Building, Lucas County Courthouse, Valentine
  Theatre building, Toledo Museum of Art, Ashland Avenue Baptist Church, Collingwood Arts Center.
- Reference photos: `fetch_named.py` downloads named Commons files with curl (Python urllib is throttled);
  `demo.gd` shots `@replica <key> <angle>` and `@cam [pos] [look]` for checking replicas in game.
- Fix: the exact downtown LiDAR massing was keyed to county-footprint ids from an older county join, so 638
  downtown buildings had their heights applied to unrelated houses (floating penthouses, wrong heights).
  Regenerated; the Hotel SeaGate demolition override now finds the building by county address.

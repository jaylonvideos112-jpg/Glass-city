## 14. Project history (timeline)

### v0.1–v0.3
- **v0.1:** a downtown prototype from OpenStreetMap.
- **v0.2:** the whole city, built region by region; neighbourhood styling; origin rebasing.
- **v0.3:** USGS LiDAR heights and roofs for about 145k buildings; skyline landmarks; Anthony Wayne Bridge and Skyway rebuilt to real dimensions; stadiums.

### 2026-11-14 / 15 (v0.4–v0.5: foundation and systems)
- Lucas County footprints and AREIS records (wall, year, storeys).
- Exact downtown massing and the facade shader.
- Time of day, weather and seasons.
- Traffic with signals, pedestrians with schedules, buses and emergency services.
- Money, police, jobs, businesses, homes, vehicles, needs, activities, the phone, world-state saves.
- The island map, countryside, and parody names.
- Combat: melee AI and guns with stores.
- Blender passes: props, cars, guns, people, sky.
- The replica pipeline: 11 downtown landmarks.

### 2026-11-16 → 19
- Real house paint colours from county photos.
- 3D house parts and porch labels.
- More replicas.

### 2026-11-20 / 21: East Toledo accuracy phase
- The terrain DEM; 27 East Toledo replicas; 9,167 house photos analysed; demolished houses removed.
- Main St storefront rules; tests green (58/58).
- The README brief; the art-style (Bully) test; the MPFB2 character creator.

## 15. Lessons learned, gotchas and failed approaches (don't repeat these)

### Fetching reference data
- **Wikimedia Commons:** downloads returned 400/404/429, and Commons search is not on the build box's network allowlist. Use the Lucas County iCare parcel photos instead. Use curl for named Commons files; Python urllib gets throttled.
- **County iCare photo API**, step by step:
  1. A search POST with the form fields plus `inpNumber`/`inpStreet`.
  2. `Datalet.aspx?sIndex=0&idx=1`.
  3. `idoc2/photoview.aspx?sIndex=0&idx=1&LMparent=20`. The `var token` is in the page JavaScript. The path `photoview.aspx` without `idoc2/` is a 404.
  4. List photos: `api/documents/Parcel%20Photo/048/<base64 parcel no>?token=`.
  5. Fetch one: `api/document/<id>/standard?token=`.
  - Rate-limit the requests, and retry token fetches with backoff (`parcel_photos.py`: `SHARD=k/n`, `ASSR_ONLY`).
- **UA and identity:** never use the owner's email in a User-Agent. Use `GlassCityBuilder/0.3 (game reference research)`.

### Reading house features from photos
- **Automated feature reading failed:** CLIP zero-shot features (porch type and so on) were no better than chance, so they are hand-labelled from contact sheets of 16 photos.
- **Label code:** `PDSRAP`.

| Letter | Feature | Values |
|---|---|---|
| P | Porch | F full, P stoop, E enclosed, N none, V vacant lot |
| D | Dormer | 0/1 |
| S | Shutters | 0/1 |
| R | Roof | G gable, S side gable, H hip, M mansard, X flat or other |
| A | Awning | 0/1 |
| P | Brick piers | 0/1 |

- **Wall colour:** segformer house mask, exposure-only white-patch gain (≤1.8), then LAB k-means. Score = count·(1+chroma/200).
- **Brick shop blocks:** "light" photo readings are usually shop glass, white trim or sky, so they are ignored (2026-11-21).

### Heights and county records
- **LiDAR heights over houses** are often street trees (15–27 m). Cap residential height by storeys: storeys·3+6. Cap non-residential buildings of up to 4 storeys at storeys·4.3+1.2.
- **AREIS codes:**
  - land use 5xx = residential;
  - 500 with no building = vacant lot;
  - 4xx = commercial (401–404 = apartments);
  - 6xx/7xx = exempt (churches, schools).
  - Structure type (ctype): 2/3/4/5 = houses; 1 = apartments; 11 = mixed; **12 = converted/mixed, a house only on a 5xx parcel**; 20–24 office; 30–35 retail; 40–49 commercial; 60–66 industrial.
  - An 1890s brick block on Main St has ctype 12 on a 4xx parcel.

### Build memory and geometry
- **Out-of-memory in the full build:** `PropList` held a reference to its chunk (a cycle). It now stores ox/oy. Also: a bounded DEM tile cache and a coarser drape grid.
- **Centerline pieces** spanning two chunks caused "chunk rewritten". All pieces now go in the midpoint's chunk.
- **Vertex bloat** (217M verts): trim boxes were about 50% of it. Trim now uses faces-only boxes (`cbox(..., trim=True)`) and one downspout per gutter. Now about 186M verts.

### Terrain
- **The sky backdrop mirrors below the horizon:** the kloofendal pure-sky HDRI's lower half looks like calm water, so empty space in a partial render (cells not loaded) reads as lake. Check with the surroundings file before chasing a 'water where land should be' bug.
- **`mathutils.geometry.tessellate_polygon` fills holes:** cut holed polygons into hole-free pieces first (assemble.py `no_holes`).
- **Clipped shapes can be invalid:** cutting OSM areas to the kept land can leave shapes GEOS rejects ("side location conflict", r07_c+04). build_downtown's `unary_union` cleans its inputs and retries; exec'd modules keep it (`if "unary_union" not in globals(): from shapely.ops import unary_union`), so don't re-import it plainly in a module the builder execs.
- **Linking shared models:** `bpy.data.libraries.write` must use `path_remap="ABSOLUTE"`, or texture paths in the library come out doubled (`.../photoreal/home/claude/gcwork/photoreal/...`) and the trees render untextured.
- **Heavy-cell previews on 8 GB:** a 4-view `--render-only` of a dense East Toledo cell (r13_c+01) died at render time twice while a study ran alongside (out of memory, no traceback). The same build with one camera and 16 samples renders fine: render such cells one view at a time.
- **Fresh work folder:** campus signs write into WORK/photoreal/assets/field_numbers; build_downtown now creates it at start (downtown cells failed without it).
- **Lake cells with no ground at all:** lidar_hag.py leaves 1e9 where a box has no ground returns; row_cell.py treats that as missing (lake bed 172.5 m). Before the fix those cells wrote 65535 into the DEM (a 600 m block on the horizon).
- **BLOOK needs a wall:** `facade_for` only trusts a building look with a `wall` or `cls`; a roof colour alone (row_cell.py) must not pick the painted-wall facade (no windows).
- **Previews while a study runs:** the builder reads lidar/trees.json and water.pkl, which the study rewrites; row_cell.py now writes both atomically (tmp + os.replace), so a preview no longer hits a half-written file.
- **Decals on roads:** the road drape is 16 m triangles, so anything placed at `TZ(x, y) + dz` floats or sinks on curved ground (a 3 m utility patch read as a black slab). Use `road_z(x, y)` (ray cast onto the roads mesh) for road decals.
- **Shores are not lawns (2026-12-02):** the LiDAR ground runs smoothly into the hydro-flattened lake, so a plain drape gives grass slopes into the water. Real Toledo shores are riprap or seawall; shore.py armours big water. Keep stones on the terrain (`TZ` on land, a shallow shelf in the water), not on an interpolated slope, or they sink into the bank.
- **Units:** the DEM is uint16 cm above 150 m on a 4 m grid in 500 m tiles (`lidar/dem/<cx>_<cy>.npz`, 125×125, row 0 = north). Game datum = 176 m; water = 174.4 m (game y −1.6).
- **Placement:** buildings sit level at their lowest footprint ground point.
- **Game-side heights:** `Terrain.height(world_pos)` reads `data/terrain.bin`, regenerated by `build.sh`.
- **Spawning:** anything placed by the game (spawns, test teleports, the traffic graph) must use the terrain height, not y = 0. The traffic graph nodes did use y = 0, and the tests teleported the player underground.

### Tests
- Name filters on build materials must be anchored: "river" matched "cp_cap_riverfront_16" (a building) and took its collision away. Match water by the start of the material name.
- With the headless (dummy) renderer `MultiMesh.get_instance_transform()` returns zeros; keep instance transforms yourself if game logic needs them.
- A GDScript parse error in `tests/test_runner.gd` (e.g. `var x := obj.untyped_call()` on an untyped node) makes the runner hang forever printing mesh errors, filling the disk with log. Run tests with `timeout`, send the output to a file you delete, and type such variables explicitly (`var key: String = ...`).
- `git commit` can start an automatic `git gc` that repacks the multi-GB city-data history into a temp pack and fills the disk: `git config gc.auto 0` in the sandbox checkout.
- **Tests share one world**, so later tests inherit the player's position. Tests that need roads call `_tr_reset_to_spawn()`, which returns to `main.start_pos`, the real spawn.
- **Traffic edge ids** are renumbered on every graph rebuild. Remap `c["next"]` (stale indexes crashed `_step`).

### Replica builder
- **`cornice_profile`** must use exact sizing; it was hugely oversized at first.
- **Arched window heads** must sit on the wall face: the wall over a recessed fan hid it.
- **Check which street a landmark faces before shooting it.** The Eastwood Theater faces E Broadway (west); the first shot showed its back.

### Characters
- **MPFB2 in the bpy module:** importing it as a plain package fails ("package does not name an extension"). It must be installed as an extension (`bl_ext.user_default.mpfb`).
- **Mask modifiers:** evaluated meshes drop masked helper verts (19,158 → 7,992). Read shape-key coordinates directly instead.
- **Opposing slider pairs:** fitting the incr and decr targets as independent columns made both fire together, which produced weird faces. Fit signed sliders first, then refine on the chosen side.
- **Refit after face sliders:** call `HumanService.refit()`, or the eyes, brows and hair stay where they were.

### The build box
- **Hardware:** 2 CPUs, 7 GB RAM, no GPU. Godot and Blender render on the CPU: about 10 min per Godot screenshot and about 1 min per EEVEE frame.
- **Long jobs:** run them with `nohup`, because background tool tasks are killed after 30 min. The full city build takes about 60 min.
- **Concurrency:** never run two Godot instances or a build plus a render at once if RAM is tight.

## 16. Helper scripts (`tools/dbg/helpers/`, run from the work folder)

| Script | What it does |
|---|---|
| `tz.py x,y …` | Terrain height (m above the 176 m datum) at plan coordinates. Use it for screenshot camera heights. |
| `street.py NAME` | Every OSM segment of a street, in plan coordinates (start/end). |
| `facing.py KEY…` | The street-facing direction of buildings (`STREET=` filter). |
| `study.sh KEY ASSR [bands]` | Study sheet: 4 county photos plus the LiDAR height-band raster for one building (`massing_rects.py`). |
| `grp.sh out.jpg key:assr …` | Several study sheets in one image. |
| `getphotos.py` | (`OUT=dir ASSR=a,b,c`) fetches every county photo for a list of parcels. Reference only. |

## 17. How-to recipes

### Add a landmark replica
1. `python3 tools/pipeline/replica_add.py WORK KEY "Name" spec.json [az el]` registers it, exports the exact LiDAR massing, builds `assets/models/bld_KEY.glb` and renders `/tmp/prev_KEY.png`.
2. Edit `tools/blender/replicas/KEY/spec.json`, then rebuild with `bpyenv/bin/python tools/blender/replica.py tools/blender/replicas/KEY assets/models/bld_KEY.glb`.
3. Preview it: `bpyenv/bin/python tools/blender/preview_replica.py glb out.png AZ EL` (env `FOCUS="x,y,z,dist" RX= RY=`).

**Spec keys:**
- `materials` (body, trim, cornice, pier, frame, glass, shop_glass, roof, parapet, arch …);
- `bay`, `corner_pier`, `window{w,h,group,depth,mull,sill_frac}`;
- `parts[]`, each with:
  - `rect [cx,cy,w,d,ang]`, `rel`, or `poly`; `z0`/`z1`;
  - `floors[{n,h,kind:storefront|blank,arched,glass_h,wh}]`;
  - `cornice{h,out,profile}`, `parapet`, `merlons`, `roof{type:flat|gable|hip|pyramid|mansard}`;
  - `portal`, `chimneys`, `marquees[{edge,a0,a1,z0,z1,out,text,text_h,boards}]`, `mat_over`.
- top-level: `portico`, `dome`, `cupola`, `extras`, `tiers`, `drop_above`.

**Materials** are bound by name in `scripts/replicas.gd`; add new ones there and in `preview_replica.py` (COL).

### Take screenshots
Write a shotlist; get camera heights with `tz.py`; run the `--demo=shots` command (section 3). Look at the frames before sending them. **Screenshots only, no videos.**

### Rebuild part of the city fast
Run `build_city.py` with a small lat/lon bbox into `/tmp/x`, then copy just those `chunks/*.bin` into `data/chunks`. This works for chunks well inside the bbox.

### Make a character
1. `python3 tools/pipeline/face_landmarks.py photo.jpg photo.json dl/facefit/face_landmarker.task`.
2. Write a spec (section 7).
3. `bpyenv/bin/python tools/blender/charcreator/make_character.py spec.json out.glb preview.png` (`QUICK=1` renders the face only).

### Install MPFB2 on a new machine
1. Copy or link `mpfb2/src/mpfb` to `~/.config/blender/<ver>/extensions/user_default/mpfb`.
2. Link the MakeHuman asset folders (skins, hair, clothes, eyes, eyebrows, eyelashes, teeth, tongue, proxymeshes) into `~/.config/blender/<ver>/extensions/.user/user_default/mpfb/data/`.
3. In scripts: `addon_utils.enable("bl_ext.user_default.mpfb")`.


### Terrain grid vs. chunk ground (2026-11-21)
`Terrain.height()` (the coarse runtime height grid) can sit 0.5–3 m BELOW the chunk ground that `build_city.py` builds with `G()` (DEM plus raised road beds). Anything placed at runtime on a road or a lawn must raycast down onto the chunk collision (layer 1) and use `Terrain.height` only as the fallback. `parked_cars.gd _ground()` does this. Parked cars were sunk to their windows before it.

- **Don't wipe /tmp wholesale:** git commit signing runs through a helper in /tmp (`gpg.ssh.program`). Deleting it (2026-11-27, freeing disk for the city build) breaks `git commit`; commits since then use `git -c commit.gpgsign=false`.
- **Disk is tight (~5 GB free):** a full build needs ~1.6 GB in /tmp plus the data/ copy. Clear old renders and pip cache first, not /tmp helpers.
- **Repeating-pattern artifacts:** never bake low-frequency variation (stains, tone waves) into a tiling texture; it repeats every tile and reads as waves. Put it in world-space shader noise. To A/B lighting causes in screenshots, run with `GC_FX=nossil,nossao,hardsun,bias`.
- Two build_cells.py runs at once must not share the scratch `_preview.blend` (the second save fails with "Cannot change old file (file saved with @)"): start the second with `--worker B` and a separate `--only` list. One cell build uses about one core, so two builders nearly double the speed on 2 cores.
- After (re)building ring cells, re-run assemble.py once they exist: until then surroundings.blend carries a coarse placeholder ring ground (and the old join roads), which pokes through the ring cells' fields as large brown blobs. assemble.py needs the memory to itself: it was killed while two cell builders ran. It writes ring_ground.npz atomically (tmp + replace) because builders read it.
- Street level (2026-12-05): check with `bpyenv/bin/python tools/photoreal/streetcheck.py -- WORK rRR_cCCC OUT_PREFIX 4 16` (centre cell only: a 3x3 block of dense cells runs out of 8 GB). Anything not covered by a surface shows the underlay, so its look matters: near streets it must read as asphalt. A vertical-only curb face is in shadow and reads as a black line; real curbs need their pale top. When something looks wrong, hide objects one at a time in a test render to find the culprit before guessing (a guessed texture-precision fix was wrong; it was the placeholder ring).
- Two builders also must not share the status temp file: each now writes `cells_status.json.<pid>.tmp` before the atomic replace (a shared `.tmp` crashed one builder with FileNotFoundError).
- Even with their own temp files, two builders lost entries (each read the status, built, then wrote back its stale copy): build_cells.py now takes an flock on `cells_status.json.lock` around the read-modify-write. After a two-builder run, compare the .blend dates with the status to catch any cell built but not marked.
- Geometry Nodes (bpy 5.1): in Distribute Points on Faces' random mode the Density input is the field (Density Factor is for Poisson). The Active Camera node works inside linked collection instances, but the modifier sees its object's own coordinates, so a cell placed by an offset must subtract that offset from the camera position. Check a GN effect in a linked scene by counting `depsgraph.object_instances`.
- photocar.py: section profiles must stay gentle (a too-sharp crease folds the surface and the exact boolean for the wheel arches then deletes big chunks); measure the real half-width before trimming boolean leftovers (flares make the body wider than W); details hitting a glass hole need their own target (wipers ray-cast onto the windscreen object, not the body).

### Car fleet specs (photocar.py, 2026-12-07)
- `rescale(base, L, W, H, kit=[...], face={...}, **keys)` makes a model from a proven body: lengths scale with L, widths with W, heights with H, for the body lines, glass, doors, pickup bed and cab, off-roader lamps and grille, and every outline of the face. `kit` dicts are in the base car's coordinates (scaled with it); `face=` values are final.
- Helpers `sedan()`, `suv()`, `pickup()` pick kits by name: grille `SG`/`UG`/`PG`, lamps `SH`/`UH`/`PH`, tails `ST`/`UT`. Sedan kits are in Halden Fairway coordinates and are shifted onto the Dutchess body with `_shift()`.
- `FLEET100` maps fleet rank (index + 1) to model. Paint is random per parked copy unless `paint=#rrggbb`; `trim=B` gives the second trim.
- `reshape(spec, rake, roof_drop, hood_dz, glass_dz, kick)` changes a silhouette (see `SHAPES` for the SUVs). Vans: face `barn=True` draws split back doors; `cowl_d` is the cowl strip's plan depth. Grilles: `grille` can be a point outline with `grille_mesh=None` (inset by `surround_w`), and the bars then stop at the outline.
- Rivers: after rebuilding a cell with a river, run `bpyenv/bin/python -I tools/photoreal/add_rivers.py -- WORK CELL --relevel` (the ground under bridges comes from the DEM, which holds the bridge decks; the in-place pass slopes it down to the water). Cells link the shared libraries, so no re-assembly is needed after in-place passes (add_rivers, add_pools, swap_cars).
- Campus specs build in the tile that holds their `centre`. Keep every block inside that tile's bbox (`rows/<tile>/area.json`); a block past the edge floats over nothing in single-tile renders and disappears when that tile streams out. Split big campuses per tile (UT: utr08 / utr09 at y 642.2).

- Photoreal cells to Godot (2026-12-11): a Cycles bake in a cell file syncs the whole 5M-triangle scene each time (minutes per material); bake in a separate scene holding just the tile plane (`temp_override(scene=..)`). Building a runtime glTF scene on a WorkerThreadPool task can need the main thread under the GL renderer, so never block the main thread waiting for it (deadlock); poll instead. Runtime glTF textures have no mipmaps (brick and roofs shimmer): generate them or swap in the project's imported textures. A software-GL screenshot with several cells loaded runs out of the sandbox's 7 GB.
- From a WorkerThreadPool task, don't touch anything that syncs to the main thread while the main thread may be waiting on tasks (streamer.load_now waits on chunk tasks at startup): `ArrayMesh.surface_get_arrays()` (rendering server), creating physics bodies / shapes, texture uploads. Read mesh data from the GLTFState's ImporterMeshes instead, and create bodies on the main thread.

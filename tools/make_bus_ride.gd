extends SceneTree
## Dev tool (2026-12-12): plans the opening's bus ride (owner: "After the hospital they catch the bus and it takes
## them to their side, all in one cutscene"). Everyone wakes at the West hospital; for each side it picks the real
## bus stop (bus_routes.json stops) nearest that side's centre inside the side's turf, finds a driving route from the
## hospital along the road graph in data/chunks (Dijkstra, big roads cheaper, one-ways obeyed), and writes
## source_data/bus_ride.json: per side the stop, the route polyline (game x/z) and its length.
## usage: godot --headless --path . -s tools/make_bus_ride.gd
const HOSPITAL := Vector2(-4974, -2549)
const CENTRES := {"north": Vector2(-175, -4141), "east": Vector2(3984, 312), "south": Vector2(-3502, 3651), "west": Vector2(-6829, -3028)}

func _init() -> void:
	var man = JSON.parse_string(FileAccess.get_file_as_string("res://data/manifest.json"))
	var npos := {}; var adj := {}
	for k in man["chunks"]:
		var b := FileAccess.get_file_as_bytes("res://data/chunks/%d_%d.bin" % [int(k[0]), int(k[1])])
		if b.size() < 8: continue
		var c = bytes_to_var(b.slice(8).decompress(b.decode_u32(4), FileAccess.COMPRESSION_DEFLATE))
		var ox: float = c["ox"]; var oz: float = c["oz"]
		for r in c.get("roads", []):
			var cls := int(r[6])
			if cls > 6: continue
			var a: int = int(r[0]); var bb: int = int(r[1])
			var pa := Vector2(ox + r[2], oz + r[3]); var pb := Vector2(ox + r[4], oz + r[5])
			npos[a] = pa; npos[bb] = pb
			var cost := pa.distance_to(pb) * (1.0 + 0.25 * maxf(0.0, cls - 1))
			if not adj.has(a): adj[a] = []
			if not adj.has(bb): adj[bb] = []
			adj[a].append([bb, cost])
			if not bool(r[8]): adj[bb].append([a, cost])
	print("nodes ", npos.size())
	var T = JSON.parse_string(FileAccess.get_file_as_string("res://source_data/turf_blocks.json"))
	var C = JSON.parse_string(FileAccess.get_file_as_string("res://source_data/crews.json"))
	var crews: Array = C["crews"] if C is Dictionary else C
	var B = JSON.parse_string(FileAccess.get_file_as_string("res://source_data/bus_routes.json"))
	var stops := {}
	for rt in B["routes"]:
		for s in rt["stops"]:
			if npos.has(int(s)) and adj.has(int(s)) and not adj[int(s)].is_empty(): stops[int(s)] = rt["name"]
	var start := _nearest(npos, adj, HOSPITAL)
	var out := {"_doc": "made by tools/make_bus_ride.gd: the opening bus ride from the West hospital to a real bus stop in each side's turf (game x/z metres). opening.gd / bus_ride.gd films it.", "hospital": [HOSPITAL.x, HOSPITAL.y], "sides": {}}
	for side in CENTRES:
		var best := -1; var bd := 1e18
		for s in stops:
			var p: Vector2 = npos[s]
			if _side_at(T, crews, p) != side: continue
			var d := p.distance_to(CENTRES[side])
			if d < bd: bd = d; best = s
		if best < 0: print("no stop for ", side); continue
		var path := _dijkstra(adj, start, best)
		if path.is_empty(): print("no route for ", side); continue
		var pts := []; var length := 0.0
		for i in path.size():
			var p: Vector2 = npos[path[i]]
			if i > 0: length += p.distance_to(npos[path[i - 1]])
			pts.append([snappedf(p.x, 0.1), snappedf(p.y, 0.1)])
		out["sides"][side] = {"stop": [snappedf(npos[best].x, 0.1), snappedf(npos[best].y, 0.1)], "route_name": stops[best], "km": snappedf(length / 1000.0, 0.01), "path": pts}
		print(side, " stop ", npos[best], " ", stops[best], " ", length, " m, ", pts.size(), " points")
	var f := FileAccess.open("res://source_data/bus_ride.json", FileAccess.WRITE)
	f.store_string(JSON.stringify(out))
	quit()

func _side_at(T: Dictionary, crews: Array, p: Vector2) -> String:
	var bx := int(floor(p.x / float(T["block_m"]))) - int(T["bx0"]); var bz := int(floor(p.y / float(T["block_m"]))) - int(T["bz0"])
	if bz < 0 or bz >= int(T["h"]) or bx < 0 or bx >= int(T["w"]): return ""
	var ch: String = T["rows"][bz][bx]
	if ch == ".": return ""
	return crews[ch.unicode_at(0) - 97]["side"]

func _nearest(npos: Dictionary, adj: Dictionary, p: Vector2) -> int:
	var best := -1; var bd := 1e18
	for n in npos:
		if not adj.has(n) or adj[n].is_empty(): continue
		var d: float = (npos[n] as Vector2).distance_squared_to(p)
		if d < bd: bd = d; best = n
	return best

func _dijkstra(adj: Dictionary, a: int, b: int) -> Array:
	# binary heap of [cost, node]
	var heap := [[0.0, a]]; var dist := {a: 0.0}; var came := {}; var done := {}
	while not heap.is_empty():
		var top = heap[0]; var last = heap.pop_back()
		if not heap.is_empty():
			heap[0] = last; _down(heap, 0)
		var cur: int = top[1]
		if done.has(cur): continue
		done[cur] = true
		if cur == b: break
		for nb in adj.get(cur, []):
			var nd: float = float(top[0]) + float(nb[1])
			if nd < float(dist.get(nb[0], 1e18)):
				dist[nb[0]] = nd; came[nb[0]] = cur
				heap.append([nd, nb[0]]); _up(heap, heap.size() - 1)
	if not came.has(b): return []
	var out := [b]
	while out[0] != a: out.push_front(came[out[0]])
	return out

func _up(h: Array, i: int) -> void:
	while i > 0:
		var p := (i - 1) / 2
		if h[p][0] <= h[i][0]: break
		var t = h[p]; h[p] = h[i]; h[i] = t; i = p

func _down(h: Array, i: int) -> void:
	var n := h.size()
	while true:
		var l := 2 * i + 1; var r := l + 1; var m := i
		if l < n and h[l][0] < h[m][0]: m = l
		if r < n and h[r][0] < h[m][0]: m = r
		if m == i: break
		var t = h[m]; h[m] = h[i]; h[i] = t; i = m

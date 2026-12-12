extends SceneTree
## Dev tool (2026-12-12): writes every road segment and street name in data/chunks to a JSON (game x/z, class, name) for
## tools/pipeline/make_phone_map_condensed.py, plus the water triangles. usage: godot --headless --path . -s tools/dump_roads.gd -- OUT.json
func _init() -> void:
	var out := []; var names := []; var water := []; var mats := {}
	var man = JSON.parse_string(FileAccess.get_file_as_string("res://data/manifest.json"))
	for k in man["chunks"]:
		var b := FileAccess.get_file_as_bytes("res://data/chunks/%d_%d.bin" % [int(k[0]), int(k[1])])
		if b.size() < 8: continue
		var c = bytes_to_var(b.slice(8).decompress(b.decode_u32(4), FileAccess.COMPRESSION_DEFLATE))
		var ox: float = c["ox"]; var oz: float = c["oz"]
		for r in c.get("roads", []): out.append([snappedf(ox + r[2], 0.1), snappedf(oz + r[3], 0.1), snappedf(ox + r[4], 0.1), snappedf(oz + r[5], 0.1), r[6]])
		for ly in c.get("layers", []):
			mats[ly["mat"]] = mats.get(ly["mat"], 0) + 1
			if ly["mat"] in ["water", "river", "lake"]:
				var v: PackedVector3Array = ly["v"]
				var tri := []
				for i in range(0, v.size() - 2, 3): tri.append([snappedf(ox + v[i].x, 1), snappedf(oz + v[i].z, 1), snappedf(ox + v[i + 1].x, 1), snappedf(oz + v[i + 1].z, 1), snappedf(ox + v[i + 2].x, 1), snappedf(oz + v[i + 2].z, 1)])
				water.append_array(tri)
		for s in c.get("streets", []): names.append([s[0], snappedf(ox + (s[1] + s[3]) * 0.5, 1), snappedf(oz + (s[2] + s[4]) * 0.5, 1)])
	var f := FileAccess.open(OS.get_cmdline_user_args()[0], FileAccess.WRITE)
	f.store_string(JSON.stringify({"roads": out, "names": names, "water": water})); f.close()
	print("roads ", out.size(), " water tris ", water.size(), " mats ", mats)
	quit()

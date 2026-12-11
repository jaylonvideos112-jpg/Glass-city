extends SceneTree
## Dev tool (2026-12-11): scans every map chunk for the parody streets the 16 crews are named after and writes their
## segment midpoints (game x,z) to a JSON file, so tools/pipeline/crew_anchors.py can snap each crew anchor onto its street.
## usage: godot --headless --path . -s tools/crew_street_points.gd -- OUT.json
const NAMES := ["Dorsey Avenue", "Ashton Avenue", "Bobbin Avenue", "Montague Avenue", "Stark Avenue", "Caldwell Street",
	"Periwinkle Avenue", "Brady", "Stockyard Avenue", "Howell Avenue", "Barnes Road", "Lockhart Avenue", "Munro Street",
	"Gentry Avenue", "Grover Road", "West Lockhart Avenue", "West Gentry Avenue", "South Brady", "Barnes Hill Court", "South Fisk Road"]
func _init() -> void:
	var out_path: String = OS.get_cmdline_user_args()[0]
	var pts := {}
	var d := DirAccess.open("res://data/chunks/")
	var n := 0
	for f in d.get_files():
		if not f.ends_with(".bin"): continue
		var a := f.trim_suffix(".bin").split("_")
		var k := Vector2i(int(a[0]), int(a[1]))
		var bytes := FileAccess.get_file_as_bytes("res://data/chunks/" + f)
		if bytes.size() > 8 and bytes.slice(0, 4).get_string_from_ascii() == "TCZ1":
			bytes = bytes.slice(8).decompress(bytes.decode_u32(4), FileAccess.COMPRESSION_DEFLATE)
		var c = bytes_to_var(bytes) if bytes.size() > 0 else null
		n += 1
		if not (c is Dictionary) or not c.has("streets"): continue
		var ox := k.x * 200.0; var oz := -k.y * 200.0
		for s in c["streets"]:
			var nm: String = s[0]
			if nm in NAMES:
				if not pts.has(nm): pts[nm] = []
				pts[nm].append([ox + (s[1] + s[3]) * 0.5, oz + (s[2] + s[4]) * 0.5])
	var fa := FileAccess.open(out_path, FileAccess.WRITE)
	fa.store_string(JSON.stringify(pts))
	print("scanned ", n, " chunks; streets found: ", pts.keys())
	quit()

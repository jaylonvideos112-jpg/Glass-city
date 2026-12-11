extends SceneTree
## Dev tool (2026-12-11): packs a .glb into Godot's zstd-compressed file format (.glbz, about a third of the size) for
## the photoreal map cells; scripts/photoreal_map.gd reads it back with FileAccess.open_compressed + append_from_buffer.
## usage: godot --headless -s tools/pack_glbz.gd -- IN.glb OUT.glbz [IN2.glb OUT2.glbz ...]
func _init() -> void:
	var a := OS.get_cmdline_user_args()
	for i in range(0, a.size() - 1, 2):
		var b := FileAccess.get_file_as_bytes(a[i])
		var f := FileAccess.open_compressed(a[i + 1], FileAccess.WRITE, FileAccess.COMPRESSION_ZSTD)
		f.store_32(b.size()); f.store_buffer(b); f.close()
		print("packed %s %.1f MB -> %.1f MB" % [a[i].get_file(), b.size() / 1e6, FileAccess.get_file_as_bytes(a[i + 1]).size() / 1e6])
	quit()

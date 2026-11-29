"""Renders the views a photoreal build saved into its .blend, in a fresh process (build_downtown.py execs this after
saving, so the build's Python data is gone before Cycles copies the scene).
usage: bpyenv/bin/python tools/photoreal/render_views.py FILE.blend '[["cam_0", "/out.png"], ...]'"""
import sys, json
import bpy

bpy.ops.wm.open_mainfile(filepath=sys.argv[1])
SC = bpy.context.scene
for cam, out in json.loads(sys.argv[2]):
    SC.camera = bpy.data.objects[cam]
    SC.render.filepath = out
    bpy.ops.render.render(write_still=True)
    print("rendered", out, flush=True)

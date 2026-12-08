# usage: bpyenv/bin/python -I tools/blender/rearview.py -- CAR.blend OUT.png   a rear three-quarter studio view of a built car
import bpy, sys, math
a = sys.argv[sys.argv.index("--") + 1:]
bpy.ops.wm.open_mainfile(filepath=a[0]); sc = bpy.context.scene
sc.render.engine = "CYCLES"; sc.cycles.device = "CPU"; sc.cycles.samples = 24
w = bpy.data.worlds.new("w"); sc.world = w; w.use_nodes = True; w.node_tree.nodes["Background"].inputs[0].default_value = (0.55, 0.62, 0.75, 1)
sd = bpy.data.lights.new("sun", "SUN"); sd.energy = 4.0; so = bpy.data.objects.new("sun", sd); so.rotation_euler = (math.radians(40), 0, math.radians(200)); sc.collection.objects.link(so)
bpy.ops.mesh.primitive_plane_add(size=40); g = bpy.context.object; gm = bpy.data.materials.new("asph"); gm.use_nodes = True
gm.node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value = (0.08, 0.08, 0.08, 1); g.data.materials.append(gm)
cd = bpy.data.cameras.new("c"); cd.lens = 35; cam = bpy.data.objects.new("cam", cd); sc.collection.objects.link(cam); sc.camera = cam
cam.location = (-7.5, 4.8, 2.2)
d = -cam.location.copy(); d.z += 1.0; cam.rotation_euler = d.to_track_quat("-Z", "Y").to_euler()
sc.render.resolution_x, sc.render.resolution_y = 1280, 720; sc.render.filepath = a[1]
bpy.ops.render.render(write_still=True)

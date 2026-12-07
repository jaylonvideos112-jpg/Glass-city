# usage: bpyenv/bin/python -I tools/blender/variety_check.py -- CAR.blend OUT.png   eight parked copies of one car (collection instances), each its own paint and dirt
import bpy, sys, math
a = sys.argv[sys.argv.index("--") + 1:]
bpy.ops.wm.open_mainfile(filepath=a[0])
sc = bpy.context.scene
cars = [o for o in sc.objects if o.type in ("MESH", "EMPTY", "CURVE") and o.name not in ("ground",) and not o.name.startswith("Plane")]
col = bpy.data.collections.new("car"); 
for o in cars:
    if o.parent is None or o.parent in cars:
        for c in list(o.users_collection): c.objects.unlink(o)
        col.objects.link(o)
bpy.context.scene.collection.children.link(col); bpy.context.view_layer.layer_collection.children[col.name].exclude = True
for i in range(8):
    e = bpy.data.objects.new("park_%d" % i, None); e.instance_type = "COLLECTION"; e.instance_collection = col
    e.location = (-3.0 * (i % 4) + 4.5, (i // 4) * 6.0 - 3.0, 0); e.rotation_euler = (0, 0, math.radians(90)); sc.collection.objects.link(e)
cd = bpy.data.cameras.new("c"); cam = bpy.data.objects.new("cam", cd); sc.collection.objects.link(cam); sc.camera = cam; cam.location = (0.0, -15.5, 7.5); cam.rotation_euler = (math.radians(66), 0, 0); cam.data.lens = 30
sc.render.engine = "CYCLES"; sc.cycles.device = "CPU"
w = bpy.data.worlds.new("w"); sc.world = w; w.use_nodes = True; w.node_tree.nodes["Background"].inputs[0].default_value = (0.55, 0.62, 0.75, 1); w.node_tree.nodes["Background"].inputs[1].default_value = 0.9
sd = bpy.data.lights.new("sun", "SUN"); sd.energy = 4.0; so = bpy.data.objects.new("sun", sd); so.rotation_euler = (math.radians(40), 0, math.radians(30)); sc.collection.objects.link(so)
bpy.ops.mesh.primitive_plane_add(size=60); g = bpy.context.object; gm = bpy.data.materials.new("asph"); gm.use_nodes = True
gm.node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value = (0.09, 0.09, 0.09, 1); gm.node_tree.nodes["Principled BSDF"].inputs["Roughness"].default_value = 0.85; g.data.materials.append(gm)
sc.render.resolution_x, sc.render.resolution_y = 1280, 620; sc.cycles.samples = 24; sc.render.filepath = a[1]
bpy.ops.render.render(write_still=True)

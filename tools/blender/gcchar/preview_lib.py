"""Look-dev renders for the character builder: full body front / three-quarter / side and two head close-ups,
joined into one image. Cycles, soft three-light studio, grey backdrop."""
import bpy, math
from mathutils import Vector


def lookdev(path, J, samples=24):
    sc = bpy.context.scene
    w = bpy.data.worlds.new("w"); sc.world = w; w.use_nodes = True
    w.node_tree.nodes["Background"].inputs[0].default_value = (0.52, 0.55, 0.6, 1); w.node_tree.nodes["Background"].inputs[1].default_value = 0.7
    for nm, rotd, en in (("key", (50, 0, 35), 3.2), ("fill", (70, 0, -60), 1.1), ("rim", (60, 0, 160), 2.4)):
        ld = bpy.data.lights.new(nm, "SUN"); ld.energy = en; ld.angle = 0.25; lo = bpy.data.objects.new(nm, ld); sc.collection.objects.link(lo)
        lo.rotation_euler = [math.radians(x) for x in rotd]
    sc.render.engine = "CYCLES"; sc.cycles.samples = samples; sc.cycles.use_denoising = True
    shots = []
    H = J["H"]; hz = J["chin"][2] + J["hh"] * 0.5
    views = [(0, 4.3, H / 2, 50, (420, 760)), (35, 4.3, H / 2, 50, (420, 760)), (90, 4.3, H / 2, 50, (420, 760)),
             (0, 1.05, hz, 85, (520, 760)), (35, 1.05, hz, 85, (520, 760))]
    for i, (ang, dist, tz, lens, (rx, ry)) in enumerate(views):
        cd = bpy.data.cameras.new("c"); cd.lens = lens; c = bpy.data.objects.new("c", cd); sc.collection.objects.link(c)
        t = Vector((0, 0, tz)); a_ = math.radians(ang)
        c.location = t + Vector((dist * math.sin(a_), -dist * math.cos(a_), 0.02))
        c.rotation_euler = (t - c.location).to_track_quat("-Z", "Y").to_euler(); sc.camera = c
        sc.render.resolution_x, sc.render.resolution_y = rx, ry
        fp = path.replace(".png", "_%d.png" % i); sc.render.filepath = fp; bpy.ops.render.render(write_still=True); shots.append(fp)
    from PIL import Image
    ims = [Image.open(x) for x in shots]; o = Image.new("RGB", (sum(i.width for i in ims), max(i.height for i in ims)), (130, 135, 145)); x = 0
    for im in ims: o.paste(im, (x, 0)); x += im.width
    o.save(path); print("preview", path)

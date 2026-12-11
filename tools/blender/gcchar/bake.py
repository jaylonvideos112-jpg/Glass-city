"""Bake the fine shape of the face into a normal map (the GTA IV / V way: detail from a high-resolution version is
baked onto the lighter game mesh, so lips, lid creases, nostrils and folds read crisply at a game polygon count).
Own code; uses Blender's built-in Cycles bake.

bake_head_normals(o, hprm, O, hs, zc, res): builds head2 at high resolution for this character, bakes tangent-space
normals from it onto o's UVs (head island), fills the body half of the map with the flat normal, and wires the map
into o's skin material.
"""
import bpy
import numpy as np


def bake_head_normals(o, hprm, O, hs, zc, res=1024, hi=(560, 420)):
    import head2
    V, F, caps, _L, _e = head2.build(hprm, nth=hi[0], nph=hi[1], ph_min=-72.0, dens=0.5)
    V = O + V * hs
    keep = [tuple(f) for f in F if V[f, 2].min() > zc - 0.01] + [tuple(c[:3]) for c in caps]
    me = bpy.data.meshes.new("gc_hi"); me.from_pydata(V.tolist(), [], keep); me.update()
    for p in me.polygons: p.use_smooth = True
    hi_o = bpy.data.objects.new("gc_hi", me); bpy.context.scene.collection.objects.link(hi_o)
    # outward normals
    bpy.ops.object.select_all(action="DESELECT"); hi_o.select_set(True); bpy.context.view_layer.objects.active = hi_o
    bpy.ops.object.mode_set(mode="EDIT"); bpy.ops.mesh.select_all(action="SELECT"); bpy.ops.mesh.normals_make_consistent(inside=False)
    bpy.ops.object.mode_set(mode="OBJECT")
    img = bpy.data.images.new(o.name + "_normal", res, res, alpha=False, float_buffer=False)
    img.colorspace_settings.name = "Non-Color"
    mat = o.data.materials[0]; nt = mat.node_tree
    tn = nt.nodes.new("ShaderNodeTexImage"); tn.image = img; tn.interpolation = "Linear"
    for n in nt.nodes: n.select = False
    tn.select = True; nt.nodes.active = tn
    sc = bpy.context.scene; eng = sc.render.engine
    sc.render.engine = "CYCLES"; sc.cycles.samples = 1
    sc.render.bake.use_selected_to_active = True; sc.render.bake.cage_extrusion = 0.006 * hs
    sc.render.bake.max_ray_distance = 0.02 * hs; sc.render.bake.margin = 6
    bpy.ops.object.select_all(action="DESELECT"); hi_o.select_set(True); o.select_set(True)
    bpy.context.view_layer.objects.active = o
    bpy.ops.object.bake(type="NORMAL", normal_space="TANGENT")
    sc.render.engine = eng
    # the body half of the texture: flat normal; skin micro detail (pores, fine creases) added on the head half
    px = np.array(img.pixels[:], np.float32).reshape(res, res, 4)
    rng = np.random.default_rng(7)
    from scipy import ndimage
    pores = ndimage.gaussian_filter(rng.standard_normal((res, res)).astype(np.float32), 0.9 * res / 1024)
    pores = pores / (pores.std() + 1e-6)
    fine = ndimage.gaussian_filter(rng.standard_normal((res, res)).astype(np.float32), 2.5 * res / 1024)
    fine = fine / (fine.std() + 1e-6)
    hgt = 0.6 * pores + 0.4 * fine
    gy, gx = np.gradient(hgt)
    amp = 0.045
    px[..., 0] = np.clip(px[..., 0] - amp * gx, 0, 1); px[..., 1] = np.clip(px[..., 1] - amp * gy, 0, 1)
    px[:, res // 2 + 2:, :3] = (0.5, 0.5, 1.0)
    img.pixels.foreach_set(px.ravel()); img.pack()
    nm = nt.nodes.new("ShaderNodeNormalMap"); nm.inputs["Strength"].default_value = 1.0
    nt.links.new(tn.outputs["Color"], nm.inputs["Color"])
    bsdf = [n for n in nt.nodes if n.type == "BSDF_PRINCIPLED"][0]
    nt.links.new(nm.outputs["Normal"], bsdf.inputs["Normal"])
    bpy.data.objects.remove(hi_o, do_unlink=True)
    return img

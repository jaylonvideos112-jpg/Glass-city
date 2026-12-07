# exec'd by build_downtown.py after the lawns are draped (owner, 2026-12-06: "Fix it", lawns read as carpet at eye level).
# Real grass blades on every lawn, grown at render time by a Geometry Nodes modifier on the "grass" object: clumps of
# 7 curved blades are scattered only within ~40 m of whichever camera renders the scene (thinning out from 15 m), so a
# cell file stays small and any street-level view, anywhere on the map, gets a 3D lawn. The cell's own offset on the
# assembled map (PIECE_OFF; 100 km for ring cells) is fed in so the distance is measured where the cell really sits.
import bpy, bmesh, math, random as _rnd


def _blade_clump():
    """one clump: 7 tapered, curved blades 6-13 cm tall (a lawn a week after mowing), as a mesh in collection src_blades"""
    if "src_blades" in bpy.data.collections: return bpy.data.collections["src_blades"]
    C = bpy.data.collections.new("src_blades")
    me = bpy.data.meshes.new("blade_clump"); bm = bmesh.new(); r = _rnd.Random(7)
    for k in range(7):
        a = r.uniform(0, 2 * math.pi); ox, oy = math.cos(a) * r.uniform(0, 0.025), math.sin(a) * r.uniform(0, 0.025)
        h = r.uniform(0.06, 0.13); w = r.uniform(0.003, 0.0055); lean = r.uniform(0.3, 0.8); d = r.uniform(0, 2 * math.pi)
        dx, dy = math.cos(d), math.sin(d); px, py = -dy, dx
        prev = None
        for s in range(4):
            t = s / 3.0; z = h * t; bend = lean * h * t * t
            cx, cy = ox + dx * bend, oy + dy * bend; ww = w * (1 - t * 0.92)
            v1 = bm.verts.new((cx - px * ww, cy - py * ww, z)); v2 = bm.verts.new((cx + px * ww, cy + py * ww, z))
            if prev: bm.faces.new((prev[0], prev[1], v2, v1))
            prev = (v1, v2)
    bm.to_mesh(me); bm.free()
    m = bpy.data.materials.new("lawn_blade"); m.use_nodes = True; nt = m.node_tree; N, L = nt.nodes, nt.links
    b = N["Principled BSDF"]; b.inputs["Roughness"].default_value = 0.55
    oi = N.new("ShaderNodeObjectInfo"); ramp = N.new("ShaderNodeValToRGB")
    ramp.color_ramp.elements[0].color = (0.035, 0.09, 0.015, 1); ramp.color_ramp.elements[1].color = (0.13, 0.16, 0.045, 1)
    e = ramp.color_ramp.elements.new(0.55); e.color = (0.06, 0.13, 0.025, 1)
    L.new(oi.outputs["Random"], ramp.inputs["Fac"])
    tc = N.new("ShaderNodeTexCoord"); sep = N.new("ShaderNodeSeparateXYZ"); L.new(tc.outputs["Object"], sep.inputs[0])
    mr = N.new("ShaderNodeMapRange"); mr.inputs["From Min"].default_value = 0.0; mr.inputs["From Max"].default_value = 0.12
    mr.inputs["To Min"].default_value = 0.45; mr.inputs["To Max"].default_value = 1.15; L.new(sep.outputs["Z"], mr.inputs["Value"])
    mul = N.new("ShaderNodeMix"); mul.data_type = "RGBA"; mul.blend_type = "MULTIPLY"; mul.inputs["Factor"].default_value = 1
    L.new(ramp.outputs["Color"], mul.inputs["A"]); L.new(mr.outputs["Result"], mul.inputs["B"])   # darker at the roots
    L.new(mul.outputs["Result"], b.inputs["Base Color"])
    if "Subsurface Weight" in b.inputs: b.inputs["Subsurface Weight"].default_value = 0.15
    if "Transmission Weight" in b.inputs: b.inputs["Transmission Weight"].default_value = 0.12
    me.materials.append(m)
    ob = bpy.data.objects.new("blade_clump", me); C.objects.link(ob)
    return C


def add_lawn_blades(obj, off_xy=(0.0, 0.0), near=15.0, far=40.0, density=300.0):
    C = _blade_clump()
    ng = bpy.data.node_groups.new("lawn_blades", "GeometryNodeTree")
    ng.interface.new_socket("Geometry", in_out="INPUT", socket_type="NodeSocketGeometry")
    ng.interface.new_socket("Geometry", in_out="OUTPUT", socket_type="NodeSocketGeometry")
    N, L = ng.nodes, ng.links
    gi = N.new("NodeGroupInput"); go = N.new("NodeGroupOutput")
    cam = N.new("GeometryNodeInputActiveCamera"); oi = N.new("GeometryNodeObjectInfo"); oi.transform_space = "ORIGINAL"
    L.new(cam.outputs[0], oi.inputs["Object"])
    off = N.new("FunctionNodeInputVector"); off.vector = (off_xy[0], off_xy[1], 0.0)
    cpos = N.new("ShaderNodeVectorMath"); cpos.operation = "SUBTRACT"; L.new(oi.outputs["Location"], cpos.inputs[0]); L.new(off.outputs[0], cpos.inputs[1])
    flat = N.new("ShaderNodeVectorMath"); flat.operation = "MULTIPLY"; flat.inputs[1].default_value = (1, 1, 0)

    def dist_from(pos_socket):
        a = N.new("ShaderNodeVectorMath"); a.operation = "MULTIPLY"; a.inputs[1].default_value = (1, 1, 0); L.new(pos_socket, a.inputs[0])
        b = N.new("ShaderNodeVectorMath"); b.operation = "MULTIPLY"; b.inputs[1].default_value = (1, 1, 0); L.new(cpos.outputs[0], b.inputs[0])
        d = N.new("ShaderNodeVectorMath"); d.operation = "DISTANCE"; L.new(a.outputs[0], d.inputs[0]); L.new(b.outputs[0], d.inputs[1])
        return d.outputs["Value"]
    # keep only lawn faces near the camera (faces are up to 16 m: margin), then scatter clumps thinning out with distance
    pos = N.new("GeometryNodeInputPosition")
    cmp = N.new("FunctionNodeCompare"); cmp.data_type = "FLOAT"; cmp.operation = "GREATER_THAN"; cmp.inputs[1].default_value = far + 24.0
    L.new(dist_from(pos.outputs[0]), cmp.inputs[0])
    dele = N.new("GeometryNodeDeleteGeometry"); dele.domain = "FACE"
    L.new(gi.outputs[0], dele.inputs["Geometry"]); L.new(cmp.outputs[0], dele.inputs["Selection"])
    dist = N.new("GeometryNodeDistributePointsOnFaces"); dist.distribute_method = "RANDOM"
    dist.inputs["Density"].default_value = density
    pos2 = N.new("GeometryNodeInputPosition")
    fade = N.new("ShaderNodeMapRange"); fade.inputs["From Min"].default_value = near; fade.inputs["From Max"].default_value = far
    fade.inputs["To Min"].default_value = 1.0; fade.inputs["To Max"].default_value = 0.0
    L.new(dist_from(pos2.outputs[0]), fade.inputs["Value"])
    dm = N.new("ShaderNodeMath"); dm.operation = "MULTIPLY"; dm.inputs[1].default_value = density
    L.new(fade.outputs["Result"], dm.inputs[0]); L.new(dm.outputs[0], dist.inputs["Density"])   # Density is a field in random mode
    L.new(dele.outputs["Geometry"], dist.inputs["Mesh"])
    ci = N.new("GeometryNodeCollectionInfo"); ci.inputs["Collection"].default_value = C; ci.inputs["Separate Children"].default_value = False
    inst = N.new("GeometryNodeInstanceOnPoints")
    rot = N.new("FunctionNodeRandomValue"); rot.data_type = "FLOAT_VECTOR"; rot.inputs["Min"].default_value = (0, 0, 0); rot.inputs["Max"].default_value = (0.25, 0.25, 6.283)
    scl = N.new("FunctionNodeRandomValue"); scl.data_type = "FLOAT"; scl.inputs[2].default_value = 0.7; scl.inputs[3].default_value = 1.35
    L.new(dist.outputs["Points"], inst.inputs["Points"]); L.new(ci.outputs[0], inst.inputs["Instance"])
    L.new(rot.outputs[0], inst.inputs["Rotation"]); L.new(scl.outputs[1], inst.inputs["Scale"])
    jn = N.new("GeometryNodeJoinGeometry"); L.new(gi.outputs[0], jn.inputs[0]); L.new(inst.outputs[0], jn.inputs[0])
    L.new(jn.outputs[0], go.inputs[0])
    md = obj.modifiers.new("lawn_blades", "NODES"); md.node_group = ng
    return md


if "grass" in bpy.data.objects and OPT.get("lawn3d", "1") != "0":
    add_lawn_blades(bpy.data.objects["grass"], tuple(PIECE_OFF[:2]) if "PIECE_OFF" in globals() else (0.0, 0.0))
    print("lawn blades: geometry nodes on grass (render-time, within 40 m of the camera)")

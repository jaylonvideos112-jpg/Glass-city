"""The game skeleton of the GLASS CITY character builder (our own code; Blender built-ins only).

Bones are placed from the character's own joints (body.joints, body.hand_points_world), with the same Unreal-style
names the rest of the cast uses (pelvis, spine_01..03, neck_01, head, clavicle / upperarm / lowerarm / hand, finger
chains thumb / index / middle / ring / pinky _01.._03, thigh / calf / foot / ball, _l and _r), so the game's mocap
retarget (tools/blender/rigged_people.py) works unchanged. Extra face bones: jaw, eye_l, eye_r.
Skinning: Blender's built-in bone-heat automatic weights; eyes ride the eye bones, the rest of the head the head bone.
"""
import bpy
import numpy as np
from mathutils import Vector
from body import hand_points_world


def build_rig(obj, eyes, J, fat, name="rig", rigid=()):
    """rigid: extra (object, bone name) pairs that ride a bone without skinning (hair on the head)"""
    arm = bpy.data.armatures.new(name); ro = bpy.data.objects.new(name, arm)
    bpy.context.scene.collection.objects.link(ro)
    bpy.context.view_layer.objects.active = ro
    bpy.ops.object.mode_set(mode="EDIT")
    eb = arm.edit_bones
    V3 = lambda p: Vector((float(p[0]), float(p[1]), float(p[2])))

    def bone(n, h, t, parent=None, roll=0.0, connect=False):
        b = eb.new(n); b.head = V3(h); b.tail = V3(t); b.roll = roll
        if parent: b.parent = eb[parent]; b.use_connect = connect
        return b

    H = J["H"]
    bone("root", (0, 0, 0), (0, 0.15, 0))
    pel = J["pelvis"]; wa = J["waist"]; ch = J["chest"]; nb = J["neck_base"]; nk = J["neck"]; chin = J["chin"]
    bone("pelvis", pel, pel + np.array([0, 0, 0.08]), "root")
    s1 = pel + (wa - pel) * 0.9
    bone("spine_01", pel + np.array([0, 0, 0.08]), wa, "pelvis", connect=True)
    bone("spine_02", wa, ch, "spine_01", connect=True)
    bone("spine_03", ch, nb, "spine_02", connect=True)
    bone("neck_01", nb, nk + np.array([0, 0, 0.03]), "spine_03", connect=True)
    hb = nk + np.array([0, 0, 0.03])
    bone("head", hb, (0, hb[1], J["top"][2]), "neck_01", connect=True)
    hs = J["hh"] / 0.23
    bone("jaw", (0, chin[1] + 0.02 * hs, chin[2] + 0.085 * hs), (0, chin[1] - 0.07 * hs, chin[2] + 0.01 * hs), "head")
    for e, sname in zip(eyes, ("eye_l", "eye_r")):
        c = e.location
        bone(sname, (c.x, c.y, c.z), (c.x, c.y - 0.03, c.z), "head")
    for s in ("l", "r"):
        sh, el, wr, hd = J["shoulder_" + s], J["elbow_" + s], J["wrist_" + s], J["hand_" + s]
        bone("clavicle_" + s, (0.02 * (1 if s == "l" else -1), nb[1] - 0.01, sh[2] + 0.02), sh, "spine_03")
        bone("upperarm_" + s, sh, el, "clavicle_" + s, connect=True)
        bone("lowerarm_" + s, el, wr, "upperarm_" + s, connect=True)
        bone("hand_" + s, wr, hd, "lowerarm_" + s, connect=True)
        for fname, pts in hand_points_world(J, s, fat).items():
            par = "hand_" + s
            for k in range(3):
                n = "%s_%02d_%s" % (fname, k + 1, s)
                bone(n, pts[k], pts[k + 1], par, connect=(k > 0)); par = n
        hp, kn, an, toe = J["hip_" + s], J["knee_" + s], J["ankle_" + s], J["toe_" + s]
        bone("thigh_" + s, hp, kn, "pelvis")
        bone("calf_" + s, kn, an, "thigh_" + s, connect=True)
        ball = an + (toe - an) * 0.72; ball[2] = 0.02
        bone("foot_" + s, an, ball, "calf_" + s, connect=True)
        bone("ball_" + s, ball, (toe[0], toe[1], 0.02), "foot_" + s, connect=True)
    bpy.ops.object.mode_set(mode="OBJECT")
    # skin: bone heat on the body; eyes follow their bones
    bpy.ops.object.select_all(action="DESELECT")
    obj.select_set(True); ro.select_set(True); bpy.context.view_layer.objects.active = ro
    for b in ("root", "eye_l", "eye_r", "jaw"):
        ro.data.bones[b].use_deform = False          # eyes ride their bones; the jaw is for a later face rig
    bpy.ops.object.parent_set(type="ARMATURE_AUTO")
    bpy.context.view_layer.update()
    for e, sname in list(zip(eyes, ("eye_l", "eye_r"))) + list(rigid):
        mw = e.matrix_world.copy()
        e.parent = ro; e.parent_type = "BONE"; e.parent_bone = sname
        bpy.context.view_layer.update(); e.matrix_world = mw
    fill_unweighted(obj, ro)
    n_unweighted = sum(1 for v in obj.data.vertices if not v.groups)
    print("rig: %d bones, %d unweighted vertices" % (len(ro.data.bones), n_unweighted))
    return ro


def seg_dist(P, a, b):
    ab = b - a; t = np.clip(((P - a) @ ab) / max(ab @ ab, 1e-12), 0, 1)
    return np.linalg.norm(P - (a + t[:, None] * ab), axis=1)


def fill_unweighted(obj, ro):
    """bone heat can fail on parts of the mesh (thin or touching parts); those vertices get weights from the two
    nearest deforming bones by distance to the bone segment (own fallback)"""
    me = obj.data
    miss = [v.index for v in me.vertices if not v.groups]
    if not miss: return 0
    P = np.array([me.vertices[i].co for i in miss], np.float32)
    bones = [b for b in ro.data.bones if b.use_deform]
    D = np.stack([seg_dist(P, np.array(b.head_local), np.array(b.tail_local)) for b in bones], 1)
    order = np.argsort(D, 1)[:, :2]
    for k, i in enumerate(miss):
        b0, b1 = order[k]; d0, d1 = D[k, b0] + 1e-4, D[k, b1] + 1e-4
        w0 = (1 / d0 ** 2) / (1 / d0 ** 2 + 1 / d1 ** 2)
        for b, w in ((b0, w0), (b1, 1 - w0)):
            nm = bones[b].name
            g = obj.vertex_groups.get(nm) or obj.vertex_groups.new(name=nm)
            g.add([i], float(w), "REPLACE")
    return len(miss)

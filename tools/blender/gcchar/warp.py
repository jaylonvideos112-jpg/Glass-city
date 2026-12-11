"""Skeletal pre-warp: carry the template from the neutral skeleton to a character's skeleton before projecting it onto
the character's surface (our own code). Without it, a vertex on an arm that moved sideways would slide to the wrong
place on the new surface; with it, every vertex rides along with its bones (blend of per-bone rigid moves, weighted
by distance to each bone), so the final projection only fixes thickness and shape.
"""
import numpy as np

BONES = [("pelvis", "waist"), ("waist", "chest"), ("chest", "neck_base"), ("neck_base", "neck"), ("neck", "chin"),
         ("chin", "top"),
         ("shoulder_l", "elbow_l"), ("elbow_l", "wrist_l"), ("wrist_l", "hand_l"),
         ("shoulder_r", "elbow_r"), ("elbow_r", "wrist_r"), ("wrist_r", "hand_r"),
         ("hip_l", "knee_l"), ("knee_l", "ankle_l"), ("ankle_l", "toe_l"),
         ("hip_r", "knee_r"), ("knee_r", "ankle_r"), ("ankle_r", "toe_r")]


def _rot_between(a, b):
    a = a / np.linalg.norm(a); b = b / np.linalg.norm(b)
    v = np.cross(a, b); c = float(np.dot(a, b))
    if np.linalg.norm(v) < 1e-9: return np.eye(3)
    K = np.array([[0, -v[2], v[1]], [v[2], 0, -v[0]], [-v[1], v[0], 0]])
    return np.eye(3) + K + K @ K * (1 / (1 + c))


def seg_dist(P, a, b):
    ab = b - a; t = np.clip(((P - a) @ ab) / max(float(ab @ ab), 1e-12), 0, 1)
    return np.linalg.norm(P - (a + t[:, None] * ab), axis=1), t


def warp(P, J0, J, power=6.0):
    P = np.asarray(P, np.float64)
    out = np.zeros_like(P); wsum = np.zeros(len(P))
    hs0 = J0["hh"]; hs = J["hh"]
    for a_, b_ in BONES:
        A0, B0 = np.asarray(J0[a_], float), np.asarray(J0[b_], float); A, B = np.asarray(J[a_], float), np.asarray(J[b_], float)
        d, t = seg_dist(P, A0, B0)
        w = 1.0 / (d ** power + 1e-12)
        if a_ in ("chin",):              # the head: uniform scale about the chin
            q = A + (P - A0) * (hs / hs0)
        else:
            R = _rot_between(B0 - A0, B - A); L0 = np.linalg.norm(B0 - A0); L = np.linalg.norm(B - A)
            u = (B0 - A0) / L0
            rel = P - A0; along = rel @ u
            rel2 = rel + np.outer(along * (L / L0 - 1), u)       # stretch along the bone only
            q = A + rel2 @ R.T
        out += q * w[:, None]; wsum += w
    return (out / wsum[:, None]).astype(np.float32)

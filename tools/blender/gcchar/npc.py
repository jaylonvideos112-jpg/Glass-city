"""Random townspeople for the GLASS CITY character builder: writes character specs (and optionally builds them).

usage: python3 tools/blender/gcchar/npc.py OUTDIR [count=12] [seed=1] [build=0] [preview=0]
  OUTDIR/npc_<seed>_<n>.json is one person; with build=1 each is made into OUTDIR/npc_<seed>_<n>.glb by
  make_character.py (about 2 minutes each here), with preview=1 also a look-dev PNG.
Same seed = same people. Every face slider moves a little round its default, body sizes follow a believable spread
(height by gender, weight, muscle, age), skin tones run the whole human range, hair type and style are drawn
independently of tone. Nothing here copies a real person.
"""
import os, sys, json, subprocess
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
from head import HEAD_DEFAULTS

TONES = ["#f2d5c2", "#e6bea4", "#d6a688", "#c39072", "#ae7b5b", "#966447", "#7d5036", "#653f29", "#4e2f1e", "#3b2216"]
HAIR = {"black": "#141010", "dark brown": "#2a1c12", "brown": "#4a3020", "light brown": "#7a5a3a",
        "blonde": "#b8945a", "auburn": "#6a2e18", "grey": "#8a8580"}
EYES = {"brown": "#4a3020", "dark brown": "#2c1c12", "hazel": "#6a5a2a", "green": "#4a6a3a", "blue": "#4a6a8a", "grey": "#6a7078"}
STYLES = {"coily": ["afro", "fade", "waves", "cornrows", "buzz", "bald", "crop"],
          "wavy": ["crop", "fade", "buzz", "bald"], "straight": ["crop", "fade", "buzz", "bald"]}
CLOTH = ["#1c1c1e", "#e8e6e0", "#5a6270", "#2a3a5a", "#6a2a2a", "#3a5a3a", "#8a7a5a", "#b04a2a", "#d8c8a0",
         "#4a4a4e", "#7a8a9a", "#2a2a3a", "#9a3a5a", "#c8a030"]
DENIM = ["#2e3c5c", "#34466a", "#4a5e80", "#22283a", "#5a6a7e", "#1c1c20"]
# sliders that are scale factors (around 1) vs 0..1 / offset sliders
SCALE = {"head_w", "head_l", "head_h", "jaw_w", "chin_len", "eye_size"}


def person(rng, n):
    male = rng.random() < 0.5
    g = float(np.clip((0.92 if male else 0.06) + rng.normal(0, 0.05), 0, 1))
    age = float(np.clip(rng.gamma(4.0, 9.0) + 16, 18, 82))
    h = float(np.clip(rng.normal(1.765 if male else 1.635, 0.068 if male else 0.062), 1.5, 2.02))
    weight = float(np.clip(rng.beta(2.2, 3.0) + 0.1 * (age > 40), 0, 1))
    muscle = float(np.clip(rng.beta(2.0, 3.0) * (1.2 if male else 0.8) - 0.15 * (age > 55), 0, 1))
    body = dict(gender=g, height=h, age=age, weight=weight, muscle=muscle,
                shoulders=float(np.clip(rng.normal(0.5, 0.15), 0, 1)), hips=float(np.clip(rng.normal(0.5, 0.15), 0, 1)),
                belly=float(np.clip(rng.normal(0.1, 0.2) + 0.3 * (weight - 0.5), 0, 1)),
                breasts=0.0 if male else float(np.clip(rng.normal(0.5, 0.2), 0, 1)),
                arm_len=float(np.clip(rng.normal(0.5, 0.12), 0, 1)), leg_len=float(np.clip(rng.normal(0.5, 0.12), 0, 1)))
    head = {}
    for k, v in HEAD_DEFAULTS.items():
        if k in SCALE: head[k] = float(v * (1 + rng.normal(0, 0.04)))
        elif k in ("fat", "age"): continue
        elif v == 0.0 and k not in ("chin_cleft", "nose_hump", "cheek_hollow", "double_chin", "lip_corners"):
            head[k] = float(np.clip(rng.normal(0, 0.45), -1, 1))
        else: head[k] = float(np.clip(v + rng.normal(0, 0.18), 0, 1))
    head["fat"] = float(np.clip(0.15 + 0.6 * weight + rng.normal(0, 0.08), 0, 1))
    head["age"] = float(np.clip((age - 18) / 60, 0, 1))
    if not male:
        head.update(jaw_w=head["jaw_w"] * 0.93, brow_ridge=head["brow_ridge"] * 0.5, adams_apple=0.0, chin_w=head["chin_w"] * 0.8)
    tone = TONES[int(rng.integers(len(TONES)))]
    htype = ["straight", "wavy", "coily"][int(rng.integers(3))]
    hc = list(HAIR)[int(rng.integers(len(HAIR) - 1))]
    if age > 55 and rng.random() < 0.6: hc = "grey"
    style = STYLES[htype][int(rng.integers(len(STYLES[htype])))]
    if not male:
        opts = ["long", "long", "long", "crop"] + (["afro", "cornrows", "long"] if htype == "coily" else [])
        style = opts[int(rng.integers(len(opts)))]
    ec = list(EYES)[int(rng.choice(len(EYES), p=[0.42, 0.2, 0.12, 0.08, 0.12, 0.06]))]
    skin = dict(tone=tone, hair_colour=HAIR[hc], eye_colour=EYES[ec], res=1024,
                stubble=float(rng.random() * 0.8) if male else 0.0, freckles=float(rng.random() < 0.15) * 0.5,
                age_lines=float(np.clip((age - 35) / 40, 0, 1)))
    pick = lambda L: L[int(rng.integers(len(L)))]
    top = pick(["tshirt", "tshirt", "longsleeve", "hoodie", "tank", "tshirt"])
    clothes = [dict(type=top, colour=pick(CLOTH), loose=float(rng.random() * 0.6))]
    if top in ("tshirt", "longsleeve") and rng.random() < 0.2:
        clothes.append(dict(type="jacket", colour=pick(CLOTH)))
    bottom = pick(["jeans", "jeans", "pants", "shorts"])
    clothes.append(dict(type=bottom, colour=pick(DENIM) if bottom == "jeans" else pick(CLOTH), loose=float(rng.random() * 0.5)))
    clothes.append(dict(type=pick(["sneakers", "sneakers", "boots"]), colour=pick(CLOTH), colour2=pick(["#f4f2ee", "#1c1c1c", "#8a6a4a"])))
    return dict(name="npc_%d" % n, body=body, head=head, skin=skin, clothes=clothes,
                hair=dict(style=style, colour=HAIR[hc], type=htype, length=float(rng.random()),
                          hairline=float(np.clip(rng.normal(0.3, 0.2) + (0.4 * (age > 45) if male else 0), 0, 1)),
                          fade_h=float(rng.random()), rows=int(rng.integers(6, 12))))


if __name__ == "__main__":
    out = sys.argv[1]; kv = dict(x.split("=", 1) for x in sys.argv[2:] if "=" in x)
    count = int(kv.get("count", 12)); seed = int(kv.get("seed", 1))
    os.makedirs(out, exist_ok=True)
    rng = np.random.default_rng(seed)
    py = os.environ.get("GC_BPY", "/home/claude/bpyenv/bin/python")
    for n in range(count):
        sp = person(rng, n); sp["name"] = "npc_%d_%d" % (seed, n)
        f = os.path.join(out, sp["name"] + ".json"); json.dump(sp, open(f, "w"), indent=1)
        print(f, sp["body"]["gender"] > 0.5 and "man" or "woman", "%.2f m" % sp["body"]["height"], sp["skin"]["tone"], sp["hair"]["style"])
        if kv.get("build") == "1":
            args = [py, os.path.join(HERE, "make_character.py"), "--", f, f[:-5] + ".glb"]
            if kv.get("preview") == "1": args.append("preview=" + f[:-5] + ".png")
            subprocess.run(args, check=False)

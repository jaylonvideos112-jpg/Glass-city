"""Neutral grey copies of wall textures for colour-matched walls (bigspec.py): the Poly Haven sets carry their own
colour (box_profile_metal_sheet is rust-red, concrete_block_wall dark brown), so a tint can never reach a measured
pale grey or blue. Writes WORK/photoreal/assets/tex/<name>_n/{diff,nor,rough}.jpg: diffuse turned to luminance and
scaled to a 0.745 mean, so the material tint IS the wall colour. Outside the repo (38 MB); re-run in a new workspace.
usage: python3 neutral_tex.py [WORK]"""
import sys, os, shutil
import numpy as np
from PIL import Image
WORK = sys.argv[1] if len(sys.argv) > 1 else "/home/claude/gcwork"
PBR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "textures", "pbr")
for t in ("box_profile_metal_sheet", "concrete_block_wall", "white_stucco", "brushed_concrete", "exterior_wall_cladding",
          "brick_wall_005", "white_sandstone_bricks"):
    out = os.path.join(WORK, "photoreal", "assets", "tex", t + "_n"); os.makedirs(out, exist_ok=True)
    a = np.asarray(Image.open(os.path.join(PBR, t + "_diff.jpg")).convert("L")).astype(np.float32)
    Image.fromarray(np.clip(a / max(1.0, a.mean()) * 190.0, 0, 255).astype(np.uint8)).convert("RGB").save(os.path.join(out, "diff.jpg"), quality=90)
    for k, alts in (("nor", ("_nor_gl.jpg", "_nor.jpg")), ("rough", ("_rough.jpg",))):
        for a_ in alts:
            if os.path.exists(os.path.join(PBR, t + a_)): shutil.copy(os.path.join(PBR, t + a_), os.path.join(out, k + ".jpg")); break
    print(t)

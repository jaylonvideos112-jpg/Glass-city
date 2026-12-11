"""Big-building photo-match, step 3: rebuild every map tile whose big buildings all have hand notes (bigspec.py), once.
Loops: regenerate landmarks/big_*_campus.json from the notes, pick a finished tile that has not been rebuilt with its
current notes, rebuild it (build_cells.py), re-level its rivers, repaint measured house colours if any, record it.
usage: python3 bigmatch_rebuild.py REFDIR [--once]       (one build at a time: a tile build peaks at 3-6 GB)"""
import sys, os, json, time, subprocess, hashlib, fcntl
REF = sys.argv[1]; ONCE = "--once" in sys.argv
HERE = os.path.dirname(os.path.abspath(__file__)); REPO = os.path.dirname(os.path.dirname(HERE))
BPY = "/home/claude/bpyenv/bin/python"; WORK = "/home/claude/gcwork"
DONE_F = os.path.join(REF, "rebuilt.json")
while True:
    L = json.load(open(os.path.join(REF, "list.json"))); H = json.load(open(os.path.join(REF, "hand.json")))
    done = json.load(open(DONE_F)) if os.path.exists(DONE_F) else {}
    bytile = {}
    for b in L: bytile.setdefault(b["cell"], []).append(str(b["n"]))
    ready = []
    for t, ns in bytile.items():
        if all(n in H for n in ns):
            sig = hashlib.md5(json.dumps([H[n] for n in sorted(ns)], sort_keys=True).encode()).hexdigest()
            if done.get(t) != sig: ready.append((len(ns), t, sig))
    if not ready:
        if ONCE: break
        time.sleep(120); continue
    ready.sort(reverse=True); _, t, sig = ready[0]
    subprocess.run(["python3", os.path.join(HERE, "bigspec.py"), "build", os.path.join(REF, "hand.json"), os.path.join(REF, "list.json"), REF, os.path.join(HERE, "landmarks")], capture_output=True)
    st = os.path.join(HERE, "cells_status.json")
    with open(st + ".lock", "w") as lk:
        fcntl.flock(lk, fcntl.LOCK_EX); s = json.load(open(st))
        pieces = [k for k in s if k == t or k.startswith(t + "_")]
        for k in pieces: s[k]["ok"] = False
        json.dump(s, open(st, "w"), indent=1)
    for k in pieces:
        subprocess.run([BPY, "-I", os.path.join(HERE, "build_cells.py"), "--only", k, "--no-check", "--worker", "big"], cwd=REPO, capture_output=True)
        subprocess.run([BPY, "-I", os.path.join(HERE, "add_rivers.py"), "--", WORK, k, "--relevel"], cwd=REPO, capture_output=True)
        hk = os.path.join(WORK, "looks", "et", "keys.json")
        if os.path.exists(hk):
            subprocess.run([BPY, "-I", os.path.join(HERE, "add_houselooks.py"), "--", WORK, hk, k], cwd=REPO, capture_output=True)
    ok = all(json.load(open(st))[k].get("ok") for k in pieces)
    done[t] = sig if ok else "failed"; json.dump(done, open(DONE_F, "w"), indent=0)
    print(time.strftime("%H:%M"), t, "ok" if ok else "FAILED", flush=True)
    if ONCE: break

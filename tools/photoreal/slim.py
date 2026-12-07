"""Slim cell file for the assembled photoreal map (exec'd at the end of build_downtown.py when cell_out=PATH is given).

A full preview build was ~220 MB a cell, and most of it was not the cell (measured on r15_c-03, 2026-12-04):
  * the lake, barren far land and beach drawn out to the horizon (sea.py) - about 2.3 M points, only for previews;
  * the shared source models every cell imports again (Poly Haven tree_small_02 alone is 1.8 M points, plus shrubs,
    benches, the fleet cars) with 86 MB of their textures packed in.
The slim file drops the surroundings and replaces every shared source collection ("src_*") with a LINK to one library
file per asset in WORK/photoreal/lib/ (written by the first cell that uses it, compressed). Instances keep pointing at
the same collection, so the cell looks the same; the map assembly opens the cells and they all share one copy.
Needs: bpy, os, WORK, OPT. The preview .blend (OUT) is saved before this and is unchanged."""


def slim_save(path):
    for n in ("sea", "far_land", "beach"):
        o = bpy.data.objects.get(n)
        if o:
            me = o.data; bpy.data.objects.remove(o)
            if me and me.users == 0: bpy.data.meshes.remove(me)
    lib = os.path.join(WORK, "photoreal", "lib"); os.makedirs(lib, exist_ok=True)
    nlink = 0
    for c in [c for c in bpy.data.collections if c.name.startswith("src_") and c.library is None]:
        f = os.path.join(lib, c.name + ".blend")
        if not os.path.exists(f):
            bpy.data.libraries.write(f, {c}, path_remap="ABSOLUTE", fake_user=True, compress=True)
        name = c.name
        with bpy.data.libraries.load(f, link=True) as (src, dst):
            dst.collections = [name] if name in src.collections else []
        if not dst.collections: continue
        lc = dst.collections[0]
        for o in list(c.all_objects): bpy.data.objects.remove(o)
        c.user_remap(lc)
        for par in list(bpy.data.collections) + [bpy.context.scene.collection]:
            if par.library is None and lc.name in par.children: par.children.unlink(lc)
        bpy.data.collections.remove(c); nlink += 1
    bpy.data.orphans_purge(do_local_ids=True, do_linked_ids=False, do_recursive=True)
    bpy.context.preferences.filepaths.save_version = 0   # no .blend1 backups (they doubled the work folder to 15 GB)
    bpy.ops.wm.save_as_mainfile(filepath=path, compress=True, copy=True)
    print("slim cell saved", path, "%.1f MB" % (os.path.getsize(path) / 1e6), "linked sources", nlink)


slim_save(OPT["cell_out"])

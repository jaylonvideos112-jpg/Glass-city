"""3D crops near the render cameras (owner, 2026-12-02: every model photoreal; the flat crop rows only read from a car or
the air). Exec'd by build_downtown.py after the 3D grass; uses CS_FIELDS from countryside.py ([(polygon, crop, angle)]).

Plants are real geometry built once into a few small tiles and instanced along the field rows (rows turned to the field
angle), like the 3D grass, within crop_r of a camera (default 70 m; a full field build would be hundreds of millions of
leaves; the far rows keep the row-textured ground):
  corn   stalks with arching ribbon leaves, a tassel and an ear; each field is young (knee-high) or grown (2.2-2.7 m)
  soy    bushy rows of trifoliate leaves on stems, about 0.5 m
  wheat  dense stems with grain heads, about 0.9 m, golden
  hay    tall uncut grass and clover tufts; fallow: sparse weeds
Leaves have a per-leaf colour variation (attribute), darker toward the stalk, light transmission."""
CR = float(OPT.get("crop_r", 70))
if CAMS and globals().get("CS_FIELDS"):
    near_c = unary_union([Point(cx, cy).buffer(CR) for cx, cy in CAMS])
    todo = [(g.intersection(near_c), crop, ang) for g, crop, ang in CS_FIELDS if g.intersects(near_c)]
    todo = [(g, c, a) for g, c, a in todo if not g.is_empty and c in ("corn", "soy", "wheat", "hay", "fallow")]
    if todo:
        def leaf_mat(name, root, tip, var_hi=(1.15, 1.05, 0.8)):
            m = bpy.data.materials.new(name); m.use_nodes = True; N, L = m.node_tree.nodes, m.node_tree.links; b_ = N["Principled BSDF"]
            tc = N.new("ShaderNodeTexCoord"); sx = N.new("ShaderNodeSeparateXYZ"); L.new(tc.outputs["Object"], sx.inputs[0])
            hz = N.new("ShaderNodeMath"); hz.operation = "MULTIPLY"; hz.inputs[1].default_value = 0.6; hz.use_clamp = True; L.new(sx.outputs["Z"], hz.inputs[0])
            rp = N.new("ShaderNodeValToRGB"); rp.color_ramp.elements[0].color = (*root, 1); rp.color_ramp.elements[1].color = (*tip, 1); L.new(hz.outputs[0], rp.inputs["Fac"])
            at = N.new("ShaderNodeAttribute"); at.attribute_name = "leaf_rand"
            rv = N.new("ShaderNodeValToRGB"); E = rv.color_ramp.elements; E[0].color = (0.75, 0.85, 0.75, 1); E[1].color = (*var_hi, 1); L.new(at.outputs["Fac"], rv.inputs["Fac"])
            mx = N.new("ShaderNodeMix"); mx.data_type = "RGBA"; mx.blend_type = "MULTIPLY"; mx.inputs["Factor"].default_value = 1
            L.new(rp.outputs["Color"], mx.inputs["A"]); L.new(rv.outputs["Color"], mx.inputs["B"]); L.new(mx.outputs["Result"], b_.inputs["Base Color"])
            b_.inputs["Roughness"].default_value = 0.78
            if "Specular IOR Level" in b_.inputs: b_.inputs["Specular IOR Level"].default_value = 0.25
            if "Transmission Weight" in b_.inputs: b_.inputs["Transmission Weight"].default_value = 0.04
            return m

        M_LEAF = leaf_mat("crop_leaf", (0.02, 0.06, 0.008), (0.08, 0.2, 0.03))
        M_SOY = leaf_mat("soy_leaf", (0.02, 0.07, 0.01), (0.11, 0.25, 0.04))
        M_WHEAT = leaf_mat("wheat_stem", (0.3, 0.24, 0.1), (0.78, 0.62, 0.3), (1.1, 1.0, 0.85))
        M_TASSEL = leaf_mat("corn_tassel", (0.45, 0.38, 0.18), (0.75, 0.6, 0.3))

        def mk_tile(name, build, mat, seed):
            r_ = random.Random(seed); V = []; F = []; C = []
            build(r_, V, F, C)
            me = bpy.data.meshes.new(name); me.from_pydata(V, [], F); me.update()
            at = me.attributes.new("leaf_rand", "FLOAT", "FACE")
            for i, c in enumerate(C): at.data[i].value = c
            for m in (mat if isinstance(mat, list) else [mat]): me.materials.append(m)
            if isinstance(mat, list):                   # material index per face (packed in C as negative marker)
                pass
            o = bpy.data.objects.new(name, me); c = src_coll(name); c.objects.link(o); return c

        def ribbon(V, F, C, pts, w, rv):
            """a leaf: ribbon along pts [(x,y,z)], width w tapering to the tip"""
            n = len(pts); o = len(V)
            for i, (x, y, z) in enumerate(pts):
                if i + 1 < n: dx, dy = pts[i + 1][0] - x, pts[i + 1][1] - y
                else: dx, dy = x - pts[i - 1][0], y - pts[i - 1][1]
                L_ = math.hypot(dx, dy) or 1; px, py = -dy / L_, dx / L_; ww = w * (1 - i / (n - 1)) ** 0.7 * (0.5 if i == 0 else 1)
                V += [(x - px * ww, y - py * ww, z), (x + px * ww, y + py * ww, z)]
            for i in range(n - 1):
                F.append([o + 2 * i, o + 2 * i + 1, o + 2 * i + 3, o + 2 * i + 2]); C.append(rv)

        def corn_plant(r_, V, F, C, x, y, H):
            rv = r_.random(); o = len(V); s = 0.012 * (H / 2.4) + 0.006                       # stalk: tapering square prism
            Hs = H if H > 1.4 else H * 0.35                                                   # young corn: a short whorl, leaves fan up
            V += [(x - s, y - s, 0), (x + s, y - s, 0), (x + s, y + s, 0), (x - s, y + s, 0),
                  (x - s * 0.5, y - s * 0.5, Hs), (x + s * 0.5, y - s * 0.5, Hs), (x + s * 0.5, y + s * 0.5, Hs), (x - s * 0.5, y + s * 0.5, Hs)]
            for f in ([0, 1, 5, 4], [1, 2, 6, 5], [2, 3, 7, 6], [3, 0, 4, 7]): F.append([o + i for i in f]); C.append(rv)
            nl = r_.randint(8, 12) if H > 1.4 else r_.randint(5, 8)
            a0 = r_.uniform(0, 6.28)
            for k in range(nl):                          # leaves alternate sides, arching out and down
                z0 = Hs * (0.12 + 0.78 * k / nl); a = a0 + (math.pi if k % 2 else 0) + r_.uniform(-0.5, 0.5)
                L_ = (0.55 + 0.45 * math.sin(math.pi * (k + 1) / (nl + 1))) * (0.95 if H > 1.4 else 0.7)
                ca, sa = math.cos(a), math.sin(a); up = r_.uniform(0.35, 0.7) if H > 1.4 else r_.uniform(1.1, 1.7); pts = []
                for j in range(6):
                    t = j / 5; d = L_ * t; zz = z0 + L_ * (up * t - (up + 0.35) * t * t)
                    pts.append((x + ca * d, y + sa * d, zz))
                ribbon(V, F, C, pts, 0.045 if H > 1.4 else 0.035, r_.random())
            if H > 1.6:                                  # tassel
                for k in range(r_.randint(5, 8)):
                    a = r_.uniform(0, 6.28); o = len(V)
                    V += [(x, y, H), (x + 0.004, y, H), (x + math.cos(a) * 0.12, y + math.sin(a) * 0.12, H + r_.uniform(0.15, 0.3))]
                    F.append([o, o + 1, o + 2]); C.append(-1.0)
                ea = a0 + 0.8; o = len(V); ez = H * 0.45                                # ear
                V += [(x + math.cos(ea) * 0.03, y + math.sin(ea) * 0.03, ez), (x + math.cos(ea) * 0.06, y + math.sin(ea) * 0.06, ez + 0.05),
                      (x + math.cos(ea) * 0.09, y + math.sin(ea) * 0.09, ez + 0.25), (x + math.cos(ea) * 0.05, y + math.sin(ea) * 0.05, ez + 0.24)]
                F.append([o, o + 1, o + 2, o + 3]); C.append(rv)

        def corn_tile(H):
            def b(r_, V, F, C):
                for row in range(5):
                    yy = -1.9 + 0.38 + row * 0.76
                    for k in range(19):
                        if r_.random() < 0.05: continue
                        corn_plant(r_, V, F, C, -1.9 + 0.1 + k * 0.2 + r_.uniform(-0.04, 0.04), yy + r_.uniform(-0.04, 0.04), H * r_.uniform(0.88, 1.08))
            return b

        def soy_tile(r_, V, F, C):
            for row in range(10):
                yy = -1.9 + 0.19 + row * 0.38
                for k in range(26):
                    x, y = -1.9 + k * 0.146 + r_.uniform(-0.05, 0.05), yy + r_.uniform(-0.05, 0.05); h = r_.uniform(0.35, 0.6)
                    for j in range(r_.randint(3, 5)):    # stems, each ending in a trifoliate leaf
                        a = r_.uniform(0, 6.28); d = r_.uniform(0.05, 0.16); hz = h * r_.uniform(0.5, 1.0)
                        tx, ty = x + math.cos(a) * d, y + math.sin(a) * d; o = len(V)
                        V += [(x, y, 0), (x + 0.004, y, 0), (tx, ty, hz)]; F.append([o, o + 1, o + 2]); C.append(0.3)
                        for lf in range(3):
                            la = a + (lf - 1) * 1.0; ca, sa = math.cos(la), math.sin(la); l = r_.uniform(0.06, 0.09); w = l * 0.45
                            o = len(V)
                            V += [(tx, ty, hz), (tx + ca * l * 0.5 - sa * w, ty + sa * l * 0.5 + ca * w, hz + 0.01), (tx + ca * l, ty + sa * l, hz - 0.01), (tx + ca * l * 0.5 + sa * w, ty + sa * l * 0.5 - ca * w, hz + 0.01)]
                            F.append([o, o + 1, o + 2, o + 3]); C.append(r_.random())

        def wheat_tile(r_, V, F, C):
            for k in range(1400):
                x, y = r_.uniform(-1, 1), r_.uniform(-1, 1); h = r_.uniform(0.75, 1.0); a = r_.uniform(0, 6.28); lean = r_.uniform(0, 0.12)
                tx, ty = x + math.cos(a) * lean, y + math.sin(a) * lean; o = len(V)
                V += [(x - 0.0025, y, 0), (x + 0.0025, y, 0), (tx, ty, h)]; F.append([o, o + 1, o + 2]); C.append(r_.random())
                o = len(V); ca, sa = math.cos(a + 1.57), math.sin(a + 1.57)
                V += [(tx - ca * 0.006, ty - sa * 0.006, h), (tx + ca * 0.006, ty + sa * 0.006, h), (tx + ca * 0.005 + math.cos(a) * 0.02, ty + sa * 0.005 + math.sin(a) * 0.02, h + 0.08), (tx - ca * 0.005 + math.cos(a) * 0.02, ty - sa * 0.005 + math.sin(a) * 0.02, h + 0.08)]
                F.append([o, o + 1, o + 2, o + 3]); C.append(r_.random())

        def tall_grass_tile(n, h0, h1):
            def b(r_, V, F, C):
                for k in range(n):
                    x, y = r_.uniform(-1, 1), r_.uniform(-1, 1); h = r_.uniform(h0, h1); a = r_.uniform(0, 6.28); bend = r_.uniform(0.1, 0.45) * h
                    ca, sa = math.cos(a), math.sin(a); ba = r_.uniform(0, 6.28); bx_, by_ = math.cos(ba) * bend, math.sin(ba) * bend; w = 0.004; o = len(V)
                    V += [(x - ca * w, y - sa * w, 0), (x + ca * w, y + sa * w, 0), (x + bx_ * 0.4 - ca * w * 0.6, y + by_ * 0.4 - sa * w * 0.6, h * 0.55),
                          (x + bx_ * 0.4 + ca * w * 0.6, y + by_ * 0.4 + sa * w * 0.6, h * 0.55), (x + bx_, y + by_, h)]
                    F += [[o, o + 1, o + 3, o + 2], [o + 2, o + 3, o + 4]]; C += [r_.random()] * 2
            return b

        T = {"corn_t": [mk_tile("corn_tall_%d" % i, corn_tile(2.45), M_LEAF, 100 + i) for i in range(3)],
             "corn_y": [mk_tile("corn_young_%d" % i, corn_tile(0.8), M_LEAF, 110 + i) for i in range(3)],
             "soy": [mk_tile("soy_%d" % i, soy_tile, M_SOY, 120 + i) for i in range(3)],
             "wheat": [mk_tile("wheat_%d" % i, wheat_tile, M_WHEAT, 130 + i) for i in range(3)],
             "hay": [mk_tile("hay_%d" % i, tall_grass_tile(900, 0.3, 0.65), M_LEAF, 140 + i) for i in range(2)],
             "fallow": [mk_tile("weeds_%d" % i, tall_grass_tile(160, 0.2, 0.8), M_WHEAT, 150 + i) for i in range(2)]}
        nt = 0
        for g, crop, ang in todo:
            key = crop
            if crop == "corn": key = "corn_t" if (shash((round(g.centroid.x / 200), round(g.centroid.y / 200))) % 3) else "corn_y"
            tiles = T[key]; step = 3.8 if crop in ("corn", "soy") else 2.0
            ca, sa = math.cos(ang), math.sin(ang)
            P_ = prep(g.buffer(1.2 if crop in ("corn", "soy") else 0.3)); c0 = g.centroid      # tiles reach the field edge
            minx, miny, maxx, maxy = g.bounds; Rr = math.hypot(maxx - minx, maxy - miny) / 2 + step
            for i in np.arange(-Rr, Rr, step):
                for j in np.arange(-Rr, Rr, step):
                    x = c0.x + ca * i - sa * j; y = c0.y + sa * i + ca * j
                    if not P_.contains(Point(x, y)): continue
                    put(rng.choice(tiles), x, y, ang + (0 if crop in ("corn", "soy") else rng.uniform(0, 6.28)), "crop", col="crops3d", s=1.0, z=TZ(x, y) + 0.08)
                    nt += 1
        print("crop tiles", nt)

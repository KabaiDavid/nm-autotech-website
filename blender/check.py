"""Geometry QA for the assembled model.

  * interference: triangle/triangle intersections between meshes that belong
    to different components (BVH overlap on the evaluated, world-space mesh);
  * floating: components whose meshes come no closer than a threshold to any
    mesh of another component (nothing holds them);
  * mesh hygiene: non-manifold edges, zero-area faces, loose verts, missing UVs.

Run through build.py with --check (writes a JSON report next to --check PATH).
"""
import json
import math
from collections import defaultdict

import bpy
from mathutils import Vector
from mathutils.bvhtree import BVHTree


def component_of(ob):
    p = ob
    while p is not None:
        if p.get('component'):
            return p['component']
        if p.type == 'EMPTY' and p.parent is not None and p.parent.name in GROUP_NAMES:
            return p.name
        p = p.parent
    return None


GROUP_NAMES = {'BODY', 'CHASSIS', 'FRONT_SUSPENSION', 'REAR_SUSPENSION', 'WHEELS', 'ENGINE', 'TRANSMISSION',
               'DRIVETRAIN', 'EXHAUST', 'ELECTRICAL'}


def mesh_data(dg):
    out = {}
    for ob in bpy.data.objects:
        if ob.type != 'MESH' or ob.get('preview_only'):
            continue
        ev = ob.evaluated_get(dg)
        me = ev.to_mesh()
        mw = ob.matrix_world
        verts = [mw @ v.co for v in me.vertices]
        polys = [tuple(p.vertices) for p in me.polygons]
        stats = dict(nverts=len(me.vertices), faces=len(me.polygons), uv=len(me.uv_layers) > 0)
        ev.to_mesh_clear()
        if not verts:
            continue
        lo = Vector((min(v.x for v in verts), min(v.y for v in verts), min(v.z for v in verts)))
        hi = Vector((max(v.x for v in verts), max(v.y for v in verts), max(v.z for v in verts)))
        out[ob.name] = dict(ob=ob, comp=component_of(ob), verts=verts, polys=polys, lo=lo, hi=hi,
                            bvh=BVHTree.FromPolygons(verts, polys, epsilon=0.0), **stats)
    return out


def boxes_near(a, b, pad):
    return all(a['lo'][i] - pad <= b['hi'][i] and b['lo'][i] - pad <= a['hi'][i] for i in range(3))


def min_distance(a, b, cap):
    """Approximate closest distance between meshes a and b (vertex → surface, both ways)."""
    best = cap
    for src, dst in ((a, b), (b, a)):
        step = max(1, len(src['verts']) // 4000)
        for v in src['verts'][::step]:
            hit = dst['bvh'].find_nearest(v, best)
            if hit[0] is not None:
                best = min(best, hit[3])
                if best < 1e-5:
                    return best
    return best


def hygiene(ob):
    import bmesh
    bm = bmesh.new()
    dg = bpy.context.evaluated_depsgraph_get()
    ev = ob.evaluated_get(dg)
    me = ev.to_mesh()
    bm.from_mesh(me)
    ev.to_mesh_clear()
    nm = sum(1 for e in bm.edges if not e.is_manifold)
    zero = sum(1 for f in bm.faces if f.calc_area() < 1e-10)
    loose = sum(1 for v in bm.verts if not v.link_edges)
    bm.free()
    return nm, zero, loose


def run(path, float_gap=0.003):
    bpy.context.view_layer.update()
    dg = bpy.context.evaluated_depsgraph_get()
    md = mesh_data(dg)
    names = sorted(md)
    by_comp = defaultdict(list)
    for n in names:
        by_comp[md[n]['comp']].append(n)

    # interference between components
    hits = []
    for i, an in enumerate(names):
        a = md[an]
        for bn in names[i + 1:]:
            b = md[bn]
            if a['comp'] == b['comp'] or not boxes_near(a, b, 0.0):
                continue
            pairs = a['bvh'].overlap(b['bvh'])
            if pairs:
                pts = []
                for ia, ib in pairs[:4000]:
                    pa = a['polys'][ia]
                    pts.append(sum((a['verts'][k] for k in pa), Vector()) / len(pa))
                lo = Vector((min(p.x for p in pts), min(p.y for p in pts), min(p.z for p in pts)))
                hi = Vector((max(p.x for p in pts), max(p.y for p in pts), max(p.z for p in pts)))
                hits.append((len(pairs), an, a['comp'], bn, b['comp'], tuple(round(c, 3) for c in (lo + hi) / 2),
                             tuple(round(c, 3) for c in (hi - lo))))
    hits.sort(key=lambda h: -h[0])
    touching = {h[2] for h in hits} | {h[4] for h in hits}

    # floating components
    floating = []
    nearest = {}
    for c, members in by_comp.items():
        best = (1e9, None)
        for an in members:
            a = md[an]
            for bn in names:
                b = md[bn]
                if b['comp'] == c or not boxes_near(a, b, 0.05):
                    continue
                d = min_distance(a, b, 0.05)
                if d < best[0]:
                    best = (d, b['comp'])
                if best[0] < 1e-4:
                    break
            if best[0] < 1e-4:
                break
        nearest[c] = best
        if best[0] > float_gap and c not in touching:
            floating.append((c, round(best[0], 4), best[1]))

    # hygiene
    bad = []
    tot_v = tot_f = 0
    for n in names:
        tot_v += md[n]['nverts']
        tot_f += md[n]['faces']
        nm, zero, loose = hygiene(md[n]['ob'])
        if zero or loose or not md[n]['uv']:
            bad.append(dict(mesh=n, zero_faces=zero, loose_verts=loose, uv=md[n]['uv'], non_manifold_edges=nm))

    report = dict(meshes=len(names), components=len(by_comp), verts=tot_v, faces=tot_f,
                  interference=[dict(tris=t, a=an, a_comp=ac, b=bn, b_comp=bc, at=c, size=sz) for t, an, ac, bn, bc, c, sz in hits],
                  floating=[dict(component=c, gap_m=g, nearest=nc) for c, g, nc in floating],
                  hygiene=bad)
    with open(path, 'w') as f:
        json.dump(report, f, indent=1)
    print(f'[check] {len(names)} meshes, {len(by_comp)} components, {tot_v} verts, {tot_f} faces')
    print(f'[check] interference pairs: {len(hits)}; floating components: {len(floating)}; hygiene issues: {len(bad)}')
    for t, an, ac, bn, bc, c, sz in hits:
        print(f'   {t:6d}  {an:34s} x {bn:34s} at {c} size {sz}')
    for c, g, nc in floating:
        print(f'   floating {c}: {g * 1000:.1f} mm from {nc}')
    return report

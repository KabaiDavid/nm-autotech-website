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


# Mesh pairs that are meant to touch: mating faces, bolted joints, shafts in
# bearings, hoses on spigots, chains and belts on their sprockets and pulleys.
# Everything else that intersects is reported as unexpected.
DESIGNED = [
    (r'cvt_belt', r'(primary|secondary)_clutch', 'CVT belt seated in the pulley sheaves'),
    (r'crankshaft|cam_sprockets', r'timing_chains', 'cam chain engaged on its sprocket'),
    (r'exhaust_(flanges|headers)', r'head_(front|rear)', 'header and flange on the exhaust port spigot'),
    (r'head_(front|rear)', r'intake_runners', 'intake runner on the port spigot'),
    (r'intake_(boot|runners)', r'throttle_body', 'boot / plenum clamped on the throttle body'),
    (r'exhaust_headers', r'muffler_link_pipe', 'link pipe inserted in the collector'),
    (r'crankcase_left', r'crankcase_right', 'crankcase halves on the parting plane'),
    (r'cvt_cover', r'cvt_housing', 'CVT cover on the housing (parting face)'),
    (r'cvt_air_ducts', r'cvt_housing', 'air duct fitted to the CVT case'),
    (r'crankcase_(left|right)', r'starter|water_pump|oil_filter|output_(housing|shaft)', 'bolted to the crankcase'),
    (r'output_shaft', r'propshaft_(front|rear)_ujoints', 'propshaft yoke on the output shaft'),
    (r'front_diff|rear_gearcase', r'propshaft_(front|rear)_ujoints', 'propshaft yoke on the pinion'),
    (r'cv_axle_\w+_joints', r'front_diff|rear_gearcase', 'CV joint in the differential side gear'),
    (r'hub_\w\w$', r'wheel_\w\w_centre', 'wheel bolted to the hub'),
    (r'brake_disc_carrier_\w\w', r'hub_\w\w$', 'brake disc bolted to the hub'),
    (r'caliper_\w\w', r'knuckle_\w\w', 'caliper bracket bolted to the knuckle'),
    (r'arm_(upper|lower)_\w\w', r'ball_joints_\w\w|ball_joint_boots_\w\w|knuckle_\w\w', 'ball joint in the A-arm, stud through the knuckle'),
    (r'arm_lower_\w\w', r'shock_\w\w_shaft', 'shock lower eye in the A-arm clevis'),
    (r'arm_lower_\w\w', r'sway_bar_links', 'sway-bar drop link on the A-arm'),
    (r'knuckle_\w\w', r'toe_link_\w\w|steering_linkage', 'rod end bolted to the knuckle arm'),
    (r'frame_brackets', r'shock_\w\w_body', 'shock upper eye between the frame tabs'),
    (r'frame_tubes', r'sway_bar', 'sway-bar bushing clamps on the frame'),
    (r'frame_tubes', r'brake_hose_\w\w', 'brake hose clipped to the frame rail'),
    (r'frame_(tubes|brackets)', r'footwell_\w|skid_plate|rear_bumper|winch_mount|muffler_hangers|battery_tray|airbox_mounts|radiator_core|fan_shroud',
     'mounted to the frame'),
    (r'fan_shroud', r'radiator_(fins|tanks)', 'fan shroud bolted to the radiator'),
    (r'coolant_hoses', r'water_pump|radiator_tanks', 'hose clamped on a spigot / neck'),
    (r'front_bumper', r'front_rack', 'bumper bolted to the front rack'),
    (r'front_bumper_mounts', r'lower_fascia', 'bumper mount through the lower fascia'),
    (r'front_fascia', r'headlight_\w_housing|front_reflector_\w', 'lamp set into the front fascia'),
    (r'rear_fascia', r'taillight_bezels', 'tail lamps set into the rear fascia'),
    (r'front_fascia|console|side_panel_\w|rear_fascia', r'front_fender_\w|rear_fender_\w|rear_mudguard_\w|side_panel_\w', 'body panels overlapping at a seam'),
    (r'console|display_bezel|handlebar_clamp', r'handlebar_clamp|pod|steering_column', 'cockpit: riser, clamp and display in the pod'),
]


def designed(a, b):
    import re
    for pa, pb, why in DESIGNED:
        if (re.search(pa, a) and re.search(pb, b)) or (re.search(pa, b) and re.search(pb, a)):
            return why
    return None


def mesh_data(dg):
    out = {}
    for ob in bpy.data.objects:
        if ob.type != 'MESH' or ob.get('preview_only'):
            continue
        ev = ob.evaluated_get(dg)
        me = ev.to_mesh()
        mw = ob.matrix_world
        verts = [mw @ v.co for v in me.vertices]
        me.calc_loop_triangles()
        polys = [tuple(t.vertices) for t in me.loop_triangles]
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

    rows = [dict(tris=t, a=an, a_comp=ac, b=bn, b_comp=bc, at=c, size=sz, designed=designed(an, bn))
            for t, an, ac, bn, bc, c, sz in hits]
    report = dict(meshes=len(names), components=len(by_comp), verts=tot_v, faces=tot_f,
                  unexpected=[r for r in rows if not r['designed']],
                  designed=[r for r in rows if r['designed']],
                  floating=[dict(component=c, gap_m=g, nearest=nc) for c, g, nc in floating],
                  hygiene=bad)
    with open(path, 'w') as f:
        json.dump(report, f, indent=1)
    print(f'[check] {len(names)} meshes, {len(by_comp)} components, {tot_v} verts, {tot_f} faces')
    unexpected = [r for r in rows if not r['designed']]
    print(f'[check] contacts: {len(rows)} ({len(rows) - len(unexpected)} designed, {len(unexpected)} unexpected); '
          f'floating components: {len(floating)}; hygiene issues: {len(bad)}')
    for r in unexpected:
        print(f"   UNEXPECTED {r['tris']:6d}  {r['a']:32s} x {r['b']:32s} at {r['at']} size {r['size']}")
    for r in rows:
        if r['designed']:
            print(f"   designed   {r['tris']:6d}  {r['a']:32s} x {r['b']:32s} {r['designed']}")
    for c, g, nc in floating:
        print(f'   floating {c}: {g * 1000:.1f} mm from {nc}')
    return report


def _area(verts, poly):
    if len(poly) < 3:
        return 0.0
    a = verts[poly[0]]
    s = Vector()
    for k in range(1, len(poly) - 1):
        s += (verts[poly[k]] - a).cross(verts[poly[k + 1]] - a)
    return s.length / 2


def detail(spec, cell=0.01):
    """Locate the contacts of selected mesh pairs: for every intersecting polygon
    pair take the centroid of the smaller polygon, cluster on a `cell` grid and
    print the clusters (centre, count, extent). spec: 'a:b,c:d' (mesh names)."""
    bpy.context.view_layer.update()
    dg = bpy.context.evaluated_depsgraph_get()
    md = mesh_data(dg)
    for item in [s for s in spec.split(',') if s]:
        an, bn = item.split(':')
        if an not in md or bn not in md:
            print(f'[detail] {item}: unknown mesh')
            continue
        a, b = md[an], md[bn]
        pairs = a['bvh'].overlap(b['bvh'])
        cl = defaultdict(list)
        for ia, ib in pairs:
            pa, pb = a['polys'][ia], b['polys'][ib]
            src, poly = (a, pa) if _area(a['verts'], pa) <= _area(b['verts'], pb) else (b, pb)
            c = sum((src['verts'][k] for k in poly), Vector()) / len(poly)
            cl[tuple(int(math.floor(v / (cell * 4))) for v in c)].append(c)
        print(f'[detail] {an} x {bn}: {len(pairs)} polygon pairs, {len(cl)} clusters')
        for key, pts in sorted(cl.items(), key=lambda kv: -len(kv[1]))[:12]:
            lo = Vector((min(p.x for p in pts), min(p.y for p in pts), min(p.z for p in pts)))
            hi = Vector((max(p.x for p in pts), max(p.y for p in pts), max(p.z for p in pts)))
            m = (lo + hi) / 2
            print(f'          {len(pts):5d}  at ({m.x:+.3f}, {m.y:+.3f}, {m.z:+.3f})  extent ({hi.x - lo.x:.3f}, {hi.y - lo.y:.3f}, {hi.z - lo.z:.3f})')

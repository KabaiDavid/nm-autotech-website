"""Geometry helpers for the Outlander build.

All builders return a bmesh in world coordinates (metres; Blender axes:
+X forward, +Y vehicle left, +Z up; origin on the ground midway between
the axles). `obj()` turns a bmesh into a named, parented, UV-mapped mesh
object with a material and sensible shading.
"""
import math
import bmesh
import bpy
from mathutils import Matrix, Vector

V = Vector
TAU = math.tau


# ── objects ───────────────────────────────────────────────────────────
def empty(name, parent=None, location=(0, 0, 0)):
    e = bpy.data.objects.new(name, None)
    e.empty_display_type = 'PLAIN_AXES'
    e.empty_display_size = 0.08
    bpy.context.scene.collection.objects.link(e)
    if parent:
        e.parent = parent
        e.matrix_parent_inverse = Matrix()
        e.matrix_basis = parent.matrix_world.inverted() @ Matrix.Translation(location)
    else:
        e.location = location
    bpy.context.view_layer.update()
    return e


def obj(name, bm, mat, parent, *, smooth=True, sharp=35.0, uv=0.25, origin=None, mats=None):
    """Create a mesh object.

    mat     single material (or None when `mats` given with per-face indices)
    sharp   auto-sharp angle in degrees (None = fully smooth)
    uv      box-projection texel scale (metres per UV unit); None = keep
    origin  pivot point (world); geometry is re-centred on it
    """
    if uv is not None:
        box_uv(bm, uv)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
    if name in bpy.data.objects:
        # the component empty usually carries the bare name: keep names unique and readable
        base = name + '_mesh'
        name, i = base, 2
        while name in bpy.data.objects:
            name, i = f'{base}_{i}', i + 1
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    for m in (mats or [mat]):
        if m is not None:
            me.materials.append(m)
    if smooth:
        me.shade_smooth()
        if sharp is not None:
            me.set_sharp_from_angle(angle=math.radians(sharp))
    else:
        me.shade_flat()
    o = bpy.data.objects.new(name, me)
    bpy.context.scene.collection.objects.link(o)
    world = Matrix()
    if origin is not None:
        p = V(origin)
        me.transform(Matrix.Translation(-p))
        world = Matrix.Translation(p)
    if parent:
        o.parent = parent
        o.matrix_parent_inverse = Matrix()
        o.matrix_basis = parent.matrix_world.inverted() @ world
    else:
        o.matrix_basis = world
    return o


def join(*bms):
    """Merge several bmeshes into the first one."""
    out = bms[0]
    for b in bms[1:]:
        me = bpy.data.meshes.new('_tmp')
        b.to_mesh(me)
        out.from_mesh(me)
        bpy.data.meshes.remove(me)
        b.free()
    return out


def xform(bm, matrix):
    bmesh.ops.transform(bm, matrix=matrix, verts=bm.verts[:])
    return bm


def mirror_y(bm):
    """Mirror a bmesh across the vehicle centre plane (Y)."""
    bmesh.ops.scale(bm, vec=(1, -1, 1), verts=bm.verts[:])
    bmesh.ops.reverse_faces(bm, faces=bm.faces[:])
    return bm


def copy(bm):
    me = bpy.data.meshes.new('_tmp')
    bm.to_mesh(me)
    b = bmesh.new()
    b.from_mesh(me)
    bpy.data.meshes.remove(me)
    return b


# ── baking and boolean cuts ───────────────────────────────────────────
def bake(o, sharp=None):
    """Evaluate o's modifier stack into its mesh data and clear the stack."""
    bpy.context.view_layer.update()
    dg = bpy.context.evaluated_depsgraph_get()
    me = bpy.data.meshes.new_from_object(o.evaluated_get(dg), preserve_all_data_layers=True, depsgraph=dg)
    old = o.data
    name = old.name
    o.modifiers.clear()
    o.data = me
    bpy.data.meshes.remove(old)
    me.name = name
    if sharp is not None:
        me.set_sharp_from_angle(angle=math.radians(sharp))
    return o


def cut(o, cutter, sharp=40.0):
    """Subtract the closed bmesh `cutter` (world space) from o now.

    The modifiers already on o (e.g. solidify) are baked first; add finishing
    modifiers such as bevels after the cut so they also round the new edges."""
    me = bpy.data.meshes.new('_cutter')
    cutter.to_mesh(me)
    cutter.free()
    c = bpy.data.objects.new('_cutter', me)
    bpy.context.scene.collection.objects.link(c)
    m = o.modifiers.new('Cut', 'BOOLEAN')
    m.operation = 'DIFFERENCE'
    m.solver = 'EXACT'
    m.use_self = True            # operands may be unions of overlapping closed parts
    m.use_hole_tolerant = True
    m.object = c
    bake(o)
    bpy.data.objects.remove(c)
    bpy.data.meshes.remove(me)
    clean(o, sharp)
    return o


def clean(o, sharp=40.0, dist=1e-5):
    """Tidy boolean output: merge coincident verts, dissolve degenerate geometry."""
    bm = bmesh.new()
    bm.from_mesh(o.data)
    bmesh.ops.remove_doubles(bm, verts=bm.verts[:], dist=dist)
    bmesh.ops.dissolve_degenerate(bm, dist=dist, edges=bm.edges[:])
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
    bm.to_mesh(o.data)
    bm.free()
    if sharp is not None:
        o.data.set_sharp_from_angle(angle=math.radians(sharp))
    return o


# ── modifiers ─────────────────────────────────────────────────────────
def bevel(o, width=0.002, segments=2, angle=30.0, profile=0.5, harden=True):
    m = o.modifiers.new('Bevel', 'BEVEL')
    m.width = width
    m.segments = segments
    m.limit_method = 'ANGLE'
    m.angle_limit = math.radians(angle)
    m.profile = profile
    m.harden_normals = harden
    m.miter_outer = 'MITER_ARC'
    return m


def weighted_normals(o):
    m = o.modifiers.new('WeightedNormal', 'WEIGHTED_NORMAL')
    m.keep_sharp = True
    m.weight = 50
    return m


def subsurf(o, levels=1):
    m = o.modifiers.new('Subdivision', 'SUBSURF')
    m.levels = levels
    m.render_levels = levels
    m.uv_smooth = 'PRESERVE_BOUNDARIES'
    return m


def solidify(o, thickness=0.004, offset=-1.0, rim=True):
    m = o.modifiers.new('Solidify', 'SOLIDIFY')
    m.thickness = thickness
    m.offset = offset
    m.use_even_offset = True
    m.use_rim = rim
    return m


def hard_surface(o, width=0.002, segments=2, angle=30.0):
    bevel(o, width, segments, angle)
    weighted_normals(o)
    return o


def panel(o, thickness=0.0035, levels=1, edge=0.0012):
    """Moulded plastic panel: smooth surface, wall thickness, rounded edges."""
    subsurf(o, levels)
    solidify(o, thickness)
    bevel(o, edge, 1, 50.0, harden=False)
    return o


# ── UVs ───────────────────────────────────────────────────────────────
def box_uv(bm, scale=0.25):
    """Per-face box projection (texel density: `scale` metres per UV unit)."""
    layer = bm.loops.layers.uv.verify()
    s = 1.0 / scale
    for f in bm.faces:
        n = f.normal
        ax = max(range(3), key=lambda i: abs(n[i]))
        u, v = [(1, 2), (0, 2), (0, 1)][ax]
        for loop in f.loops:
            co = loop.vert.co
            loop[layer].uv = (co[u] * s, co[v] * s)


# ── curves & frames ───────────────────────────────────────────────────
def fillet(points, radius, steps=6):
    """Round the interior corners of a polyline (bent-tube look)."""
    pts = [V(p) for p in points]
    if len(pts) < 3 or radius <= 0:
        return pts
    out = [pts[0]]
    for i in range(1, len(pts) - 1):
        a, p, b = pts[i - 1], pts[i], pts[i + 1]
        d1 = (p - a)
        d2 = (b - p)
        l1, l2 = d1.length, d2.length
        if l1 < 1e-6 or l2 < 1e-6:
            continue
        d1.normalize()
        d2.normalize()
        ang = d1.angle(d2, 0.0)
        if ang < 1e-3:
            out.append(p)
            continue
        t = min(radius * math.tan(ang / 2), l1 * 0.48, l2 * 0.48)
        s0 = p - d1 * t
        s1 = p + d2 * t
        for k in range(steps + 1):
            u = k / steps
            q = (1 - u) ** 2 * s0 + 2 * (1 - u) * u * p + u * u * s1
            out.append(q)
    out.append(pts[-1])
    return out


def catmull(points, steps=6, closed=False):
    """Smooth spline through points."""
    P = [V(p) for p in points]
    n = len(P)
    out = []
    rng = range(n) if closed else range(n - 1)
    for i in rng:
        p0 = P[(i - 1) % n] if closed else P[max(i - 1, 0)]
        p1 = P[i]
        p2 = P[(i + 1) % n]
        p3 = P[(i + 2) % n] if closed else P[min(i + 2, n - 1)]
        for k in range(steps):
            t = k / steps
            t2, t3 = t * t, t * t * t
            out.append(0.5 * ((2 * p1) + (-p0 + p2) * t + (2 * p0 - 5 * p1 + 4 * p2 - p3) * t2 + (-p0 + 3 * p1 - 3 * p2 + p3) * t3))
    if not closed:
        out.append(P[-1])
    return out


def frames(points, closed=False, up=None):
    """Rotation-minimising frames (tangent, normal, binormal) along a polyline."""
    n = len(points)
    T = []
    for i in range(n):
        if closed:
            t = points[(i + 1) % n] - points[(i - 1) % n]
        elif i == 0:
            t = points[1] - points[0]
        elif i == n - 1:
            t = points[-1] - points[-2]
        else:
            t = points[i + 1] - points[i - 1]
        T.append(t.normalized())
    ref = V(up) if up else (V((0, 0, 1)) if abs(T[0].z) < 0.9 else V((1, 0, 0)))
    N0 = (ref - T[0] * ref.dot(T[0])).normalized()
    N = [N0]
    for i in range(1, n):
        prev = N[-1]
        nn = prev - T[i] * prev.dot(T[i])
        if nn.length < 1e-8:
            nn = prev
        N.append(nn.normalized())
    B = [T[i].cross(N[i]) for i in range(n)]
    return T, N, B


# ── primitives ────────────────────────────────────────────────────────
def circle_profile(r, seg):
    return [(r * math.cos(TAU * i / seg), r * math.sin(TAU * i / seg)) for i in range(seg)]


def rounded_rect_profile(w, h, r, seg_corner=3):
    pts = []
    r = min(r, w / 2 - 1e-4, h / 2 - 1e-4)
    for cx, cy, a0 in ((w / 2 - r, h / 2 - r, 0), (-w / 2 + r, h / 2 - r, 90), (-w / 2 + r, -h / 2 + r, 180), (w / 2 - r, -h / 2 + r, 270)):
        for k in range(seg_corner + 1):
            a = math.radians(a0 + 90 * k / seg_corner)
            pts.append((cx + r * math.cos(a), cy + r * math.sin(a)))
    return pts


def sweep(points, profile, closed=False, caps=True, scales=None, up=None, twist=0.0):
    """Sweep a 2D profile (list of (x, y)) along a 3D polyline."""
    pts = [V(p) for p in points]
    T, N, B = frames(pts, closed, up)
    bm = bmesh.new()
    rings = []
    m = len(profile)
    for i, p in enumerate(pts):
        s = scales[i] if scales else 1.0
        tw = twist * i / max(1, len(pts) - 1)
        c, si = math.cos(tw), math.sin(tw)
        ring = []
        for (x, y) in profile:
            xr, yr = x * c - y * si, x * si + y * c
            ring.append(bm.verts.new(p + N[i] * (xr * s) + B[i] * (yr * s)))
        rings.append(ring)
    count = len(rings) if closed else len(rings) - 1
    for i in range(count):
        a, b = rings[i], rings[(i + 1) % len(rings)]
        for j in range(m):
            bm.faces.new((a[j], a[(j + 1) % m], b[(j + 1) % m], b[j]))
    if caps and not closed:
        bm.faces.new(list(reversed(rings[0])))
        bm.faces.new(rings[-1])
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
    return bm


def tube(points, radius, seg=16, bend=None, closed=False, caps=True, steps=6):
    pts = fillet(points, bend, steps) if bend else [V(p) for p in points]
    return sweep(pts, circle_profile(radius, seg), closed=closed, caps=caps)


def loft(sections, closed=True, cap_start=False, cap_end=False):
    """Skin a list of equal-length point loops (closed) or rows (open)."""
    bm = bmesh.new()
    rows = [[bm.verts.new(V(p)) for p in sec] for sec in sections]
    n = len(rows[0])
    for i in range(len(rows) - 1):
        a, b = rows[i], rows[i + 1]
        for j in range(n if closed else n - 1):
            bm.faces.new((a[j], a[(j + 1) % n], b[(j + 1) % n], b[j]))
    if cap_start:
        bm.faces.new(list(reversed(rows[0])))
    if cap_end:
        bm.faces.new(rows[-1])
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
    return bm


def lathe(profile, seg=48, axis='Z', center=(0, 0, 0), cap=False, a0=0.0, a1=TAU):
    """Surface of revolution. profile: list of (radius, height)."""
    bm = bmesh.new()
    full = abs((a1 - a0) - TAU) < 1e-6
    steps = seg if full else seg + 1
    rings = []
    for i in range(steps):
        a = a0 + (a1 - a0) * i / seg
        c, s = math.cos(a), math.sin(a)
        rings.append([bm.verts.new((r * c, r * s, h)) for (r, h) in profile])
    m = len(profile)
    for i in range(seg):
        a, b = rings[i], rings[(i + 1) % steps]
        for j in range(m - 1):
            bm.faces.new((a[j], b[j], b[j + 1], a[j + 1]))
    bmesh.ops.remove_doubles(bm, verts=bm.verts[:], dist=1e-6)
    if cap and full:
        for j in (0, m - 1):
            if profile[j][0] > 1e-6:
                loop = [r[j] for r in rings]
                try:
                    bm.faces.new(loop if j == m - 1 else list(reversed(loop)))
                except ValueError:
                    pass
    rot = {'Z': Matrix(), 'X': Matrix.Rotation(math.pi / 2, 4, 'Y'), 'Y': Matrix.Rotation(-math.pi / 2, 4, 'X')}[axis]
    bmesh.ops.transform(bm, matrix=Matrix.Translation(center) @ rot, verts=bm.verts[:])
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
    return bm


def prism(poly, depth, matrix=Matrix(), center=False):
    """Extrude a 2D polygon (x, y) along local +Z by depth."""
    bm = bmesh.new()
    z0 = -depth / 2 if center else 0.0
    bottom = [bm.verts.new((x, y, z0)) for x, y in poly]
    top = [bm.verts.new((x, y, z0 + depth)) for x, y in poly]
    n = len(poly)
    bm.faces.new(list(reversed(bottom)))
    bm.faces.new(top)
    for i in range(n):
        j = (i + 1) % n
        bm.faces.new((bottom[i], bottom[j], top[j], top[i]))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
    bmesh.ops.transform(bm, matrix=matrix, verts=bm.verts[:])
    return bm


def box(size, center=(0, 0, 0), matrix=None):
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
    bmesh.ops.scale(bm, vec=size, verts=bm.verts[:])
    m = Matrix.Translation(center) if matrix is None else matrix @ Matrix.Translation(center)
    bmesh.ops.transform(bm, matrix=m, verts=bm.verts[:])
    return bm


def cylinder(r, length, seg=24, axis='Z', center=(0, 0, 0), r2=None):
    r2 = r if r2 is None else r2
    return lathe([(0, -length / 2), (r, -length / 2), (r2, length / 2), (0, length / 2)], seg, axis, center)


def hexagon(r_flat, length, axis='Z', center=(0, 0, 0)):
    r = r_flat / math.cos(math.pi / 6)
    return lathe([(0, -length / 2), (r, -length / 2), (r, length / 2), (0, length / 2)], 6, axis, center)


def orient(bm, origin, direction, up=(0, 0, 1)):
    """Map local +Z onto `direction`, placed at `origin`."""
    d = V(direction).normalized()
    u = V(up)
    if abs(d.dot(u)) > 0.99:
        u = V((1, 0, 0))
    x = u.cross(d).normalized()
    y = d.cross(x)
    m = Matrix((
        (x.x, y.x, d.x, origin[0]),
        (x.y, y.y, d.y, origin[1]),
        (x.z, y.z, d.z, origin[2]),
        (0, 0, 0, 1),
    ))
    bmesh.ops.transform(bm, matrix=m, verts=bm.verts[:])
    return bm


def helix(radius, pitch, turns, wire, seg=10, steps_per_turn=36, axis_from=(0, 0, 0), axis_to=(0, 0, 1), closed_ends=True):
    """Coil spring between two points (ends ground flat if closed_ends)."""
    a = V(axis_from)
    b = V(axis_to)
    L = (b - a).length
    n = int(turns * steps_per_turn)
    pts = []
    for i in range(n + 1):
        t = i / n
        ang = TAU * turns * t
        z = L * t
        if closed_ends:
            # dead coils at both ends
            e = 1.0 / turns
            if t < e:
                z = wire * (t / e)
            elif t > 1 - e:
                z = L - wire * ((1 - t) / e)
            else:
                z = wire + (L - 2 * wire) * (t - e) / (1 - 2 * e)
        pts.append(V((radius * math.cos(ang), radius * math.sin(ang), z)))
    bm = sweep(pts, circle_profile(wire / 2, seg), up=(1, 0, 0))
    return orient(bm, a, b - a)


def arc_points(center, radius, a0, a1, steps, plane='XZ'):
    out = []
    for i in range(steps + 1):
        a = a0 + (a1 - a0) * i / steps
        c, s = math.cos(a), math.sin(a)
        if plane == 'XZ':
            out.append(V((center[0] + radius * c, center[1], center[2] + radius * s)))
        elif plane == 'XY':
            out.append(V((center[0] + radius * c, center[1] + radius * s, center[2])))
        else:
            out.append(V((center[0], center[1] + radius * c, center[2] + radius * s)))
    return out


def grid_surface(fn, nu, nv, closed_u=False):
    """Parametric surface fn(u, v) -> Vector, u,v in [0,1]."""
    bm = bmesh.new()
    cols = nu if closed_u else nu + 1
    verts = [[bm.verts.new(fn(i / nu, j / nv)) for j in range(nv + 1)] for i in range(cols)]
    for i in range(nu):
        a = verts[i]
        b = verts[(i + 1) % cols]
        for j in range(nv):
            bm.faces.new((a[j], b[j], b[j + 1], a[j + 1]))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
    return bm


def spin_copies(bm_factory, count, axis_point, axis='Y', phase=0.0):
    """Build `count` copies of bm_factory() rotated about an axis; returns merged bmesh."""
    out = None
    for i in range(count):
        b = bm_factory(i)
        rot = Matrix.Translation(axis_point) @ Matrix.Rotation(phase + TAU * i / count, 4, axis) @ Matrix.Translation(-V(axis_point))
        bmesh.ops.transform(b, matrix=rot, verts=b.verts[:])
        out = b if out is None else join(out, b)
    return out


# ── components (explodable assemblies) ────────────────────────────────
def component(ctx, cid, group, location, *, label, explode=(0, 0, 0), delay=0.0, layer='outer', focus=None):
    """An assembly node: an empty that owns the meshes of one component.

    explode  offset (Blender axes, metres) applied at full explode
    layer    'outer' | 'approach' | 'engine' — when it reveals on the site
    """
    e = empty(cid, ctx['G'][group], location)
    e.empty_display_size = 0.05
    ctx['parts'][cid] = dict(obj=e, label=label, group=group, explode=tuple(explode),
                             delay=delay, layer=layer, focus=focus)
    return e


# ── 2D helpers ────────────────────────────────────────────────────────
def hull2d(points):
    """Convex hull (monotone chain), counter-clockwise."""
    pts = sorted(set((round(x, 7), round(y, 7)) for x, y in points))
    if len(pts) <= 2:
        return pts

    def cross(o, a, b):
        return (a[0] - o[0]) * (b[1] - o[1]) - (a[1] - o[1]) * (b[0] - o[0])
    lower, upper = [], []
    for p in pts:
        while len(lower) >= 2 and cross(lower[-2], lower[-1], p) <= 0:
            lower.pop()
        lower.append(p)
    for p in reversed(pts):
        while len(upper) >= 2 and cross(upper[-2], upper[-1], p) <= 0:
            upper.pop()
        upper.append(p)
    return lower[:-1] + upper[:-1]


def round_poly(poly, radius, steps=4):
    """Fillet the corners of a closed 2D polygon."""
    n = len(poly)
    pts3 = [V((x, y, 0)) for x, y in poly]
    out = []
    for i in range(n):
        a, p, b = pts3[i - 1], pts3[i], pts3[(i + 1) % n]
        d1, d2 = (p - a), (b - p)
        l1, l2 = d1.length, d2.length
        if l1 < 1e-7 or l2 < 1e-7:
            continue
        d1.normalize()
        d2.normalize()
        ang = d1.angle(d2, 0.0)
        if ang < 1e-3:
            out.append((p.x, p.y))
            continue
        t = min(radius * math.tan(ang / 2), l1 * 0.45, l2 * 0.45)
        s0, s1 = p - d1 * t, p + d2 * t
        for k in range(steps + 1):
            u = k / steps
            q = (1 - u) ** 2 * s0 + 2 * (1 - u) * u * p + u * u * s1
            out.append((q.x, q.y))
    return out


def resample_loop(poly, n):
    """Resample a closed 2D polyline to n points evenly by arc length."""
    pts = [V((x, y, 0)) for x, y in poly]
    seg = [(pts[i], pts[(i + 1) % len(pts)]) for i in range(len(pts))]
    lens = [(b - a).length for a, b in seg]
    total = sum(lens)
    out = []
    for k in range(n):
        d = total * k / n
        i = 0
        while d > lens[i] and i < len(lens) - 1:
            d -= lens[i]
            i += 1
        a, b = seg[i]
        t = d / lens[i] if lens[i] > 0 else 0
        q = a.lerp(b, t)
        out.append((q.x, q.y))
    return out


def ring_prism(outer, inner, z0, z1):
    """Solid between an outer and an inner closed loop (same count), along Z."""
    bm = bmesh.new()
    n = len(outer)
    oa = [bm.verts.new((x, y, z0)) for x, y in outer]
    ob = [bm.verts.new((x, y, z1)) for x, y in outer]
    ia = [bm.verts.new((x, y, z0)) for x, y in inner]
    ib = [bm.verts.new((x, y, z1)) for x, y in inner]
    for i in range(n):
        j = (i + 1) % n
        bm.faces.new((ob[i], ob[j], ib[j], ib[i]))
        bm.faces.new((oa[j], oa[i], ia[i], ia[j]))
        bm.faces.new((oa[i], oa[j], ob[j], ob[i]))
        bm.faces.new((ia[j], ia[i], ib[i], ib[j]))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
    return bm


def open_prism(poly, depth, open_end='start'):
    """Prism along +Z with one end left open (for shells via Solidify)."""
    bm = bmesh.new()
    n = len(poly)
    a = [bm.verts.new((x, y, 0.0)) for x, y in poly]
    b = [bm.verts.new((x, y, depth)) for x, y in poly]
    for i in range(n):
        j = (i + 1) % n
        bm.faces.new((a[i], a[j], b[j], b[i]))
    if open_end != 'start':
        bm.faces.new(list(reversed(a)))
    if open_end != 'end':
        bm.faces.new(b)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
    return bm


def gear_profile(r_root, r_tip, teeth, samples_per_tooth=4):
    pts = []
    for t in range(teeth):
        for k in range(samples_per_tooth):
            a = TAU * (t + k / samples_per_tooth) / teeth
            r = r_tip if k in (1, 2) else r_root
            pts.append((r * math.cos(a), r * math.sin(a)))
    return pts


def gear(r_root, r_tip, teeth, width, bore=0.0, axis='Y', center=(0, 0, 0)):
    outer = gear_profile(r_root, r_tip, teeth)
    if bore > 0:
        inner = [(bore * math.cos(TAU * i / len(outer)), bore * math.sin(TAU * i / len(outer))) for i in range(len(outer))]
        bm = ring_prism(outer, inner, -width / 2, width / 2)
    else:
        bm = prism(outer, width, center=True)
    rot = {'Z': Matrix(), 'X': Matrix.Rotation(math.pi / 2, 4, 'Y'), 'Y': Matrix.Rotation(-math.pi / 2, 4, 'X')}[axis]
    bmesh.ops.transform(bm, matrix=Matrix.Translation(center) @ rot, verts=bm.verts[:])
    return bm


# ── surfaces for bodywork ─────────────────────────────────────────────
def skin(sections, su=3, sv=3, closed_v=False, mat_fn=None, cap=False):
    """Smooth surface through control sections (equal-length lists of 3D points).

    Sections are interpolated with Catmull-Rom both along each section (v)
    and across sections (u). mat_fn(u, v) -> material index (u, v in 0..1).
    """
    rows = [catmull(sec, sv, closed=closed_v) for sec in sections]
    ncol = len(rows[0])
    cols = [catmull([rows[i][j] for i in range(len(rows))], su) for j in range(ncol)]
    nrow = len(cols[0])
    bm = bmesh.new()
    verts = [[bm.verts.new(cols[j][i]) for j in range(ncol)] for i in range(nrow)]
    span = ncol if closed_v else ncol - 1
    for i in range(nrow - 1):
        for j in range(span):
            j2 = (j + 1) % ncol
            f = bm.faces.new((verts[i][j], verts[i][j2], verts[i + 1][j2], verts[i + 1][j]))
            if mat_fn:
                f.material_index = mat_fn((i + 0.5) / (nrow - 1), (j + 0.5) / span)
    if cap and closed_v:
        bm.faces.new(list(reversed(verts[0])))
        bm.faces.new(verts[-1])
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
    return bm


def patch(outline, to3d, rings=6, center=None):
    """Smooth patch filling a closed 2D outline; to3d(a, b) -> Vector."""
    n = len(outline)
    if center is None:
        center = (sum(p[0] for p in outline) / n, sum(p[1] for p in outline) / n)
    bm = bmesh.new()
    c = bm.verts.new(to3d(*center))
    prev = None
    for r in range(1, rings + 1):
        t = r / rings
        ring = [bm.verts.new(to3d(center[0] + (a - center[0]) * t, center[1] + (b - center[1]) * t)) for a, b in outline]
        if prev is None:
            for k in range(n):
                bm.faces.new((c, ring[k], ring[(k + 1) % n]))
        else:
            for k in range(n):
                bm.faces.new((prev[k], ring[k], ring[(k + 1) % n], prev[(k + 1) % n]))
        prev = ring
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
    return bm


def smoothstep(e0, e1, x):
    t = min(1.0, max(0.0, (x - e0) / (e1 - e0)))
    return t * t * (3 - 2 * t)


def interp(table, x):
    """Piecewise-linear lookup in [(x, y), ...] sorted by x, smoothed by catmull."""
    xs = [p[0] for p in table]
    if x <= xs[0]:
        return table[0][1]
    if x >= xs[-1]:
        return table[-1][1]
    i = 1
    while xs[i] < x:
        i += 1
    x0, y0 = table[i - 1]
    x1, y1 = table[i]
    t = (x - x0) / (x1 - x0)
    t = t * t * (3 - 2 * t) * 0.5 + t * 0.5
    return y0 + (y1 - y0) * t


def face_out(bm, inside):
    """Orient a consistently-wound open surface so its normals point away from `inside`."""
    bm.normal_update()
    p = V(inside)
    s = sum((f.calc_center_median() - p).dot(f.normal) * f.calc_area() for f in bm.faces)
    if s < 0:
        bmesh.ops.reverse_faces(bm, faces=bm.faces[:])
    return bm


def slab(outline, f_front, f_back, rings=3):
    """Closed solid between two surfaces over a 2D outline.

    f_front(a, b) / f_back(a, b) map outline coordinates to 3D points; the
    front and back faces are filled patches, the side wall is lofted between
    their boundaries and shared vertices are welded (manifold result).
    """
    front = patch(outline, f_front, rings=rings)
    back = patch(outline, f_back, rings=rings)
    n = len(outline)
    wall = loft([[f_front(a, b) for a, b in outline], [f_back(a, b) for a, b in outline]], closed=True)
    bm = join(front, back, wall)
    bmesh.ops.remove_doubles(bm, verts=bm.verts[:], dist=1e-6)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
    return bm


def rounded_rect(cx, cy, hw, hh, r, steps=3):
    """Closed 2D rounded rectangle (counter-clockwise)."""
    return round_poly([(cx - hw, cy - hh), (cx + hw, cy - hh), (cx + hw, cy + hh), (cx - hw, cy + hh)], r, steps)


def bvh_of(ob):
    """World-space BVH of an object's evaluated mesh (modifiers applied)."""
    from mathutils.bvhtree import BVHTree
    bpy.context.view_layer.update()
    if isinstance(ob, str):
        ob = bpy.data.objects[ob]
    dg = bpy.context.evaluated_depsgraph_get()
    ev = ob.evaluated_get(dg)
    me = ev.to_mesh()
    mw = ob.matrix_world
    verts = [mw @ v.co for v in me.vertices]
    polys = [tuple(p.vertices) for p in me.polygons]
    ev.to_mesh_clear()
    return BVHTree.FromPolygons(verts, polys)


def drop(tree, x, y, z_from=2.0, default=None):
    """Ray-cast straight down onto a BVH; returns the hit point."""
    hit, _, _, _ = tree.ray_cast(V((x, y, z_from)), V((0, 0, -1)))
    return hit if hit is not None else default

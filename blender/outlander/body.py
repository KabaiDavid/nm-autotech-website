"""Bodywork: front and rear racks, front fascia, fenders, side panels,
footwells, console, instrument pod, seat, tubular bumpers, handlebar.

Every panel is laid out from BRP's MY25 studio views (side / front / top
/ back), calibrated on the published wheelbase (see spec.py, REF). The
surfaces are smooth reconstructions of those silhouettes, not scans:
expect ±10-20 mm on outlines and more on hidden surfaces. Decals and
logos are deliberately omitted.
"""
import math
import bmesh
from mathutils import Matrix, Vector
from . import geo, spec
from .geo import V, TAU, interp, smoothstep

PANEL_T = 0.0040     # moulded plastic wall thickness


def mirror_pts(pts):
    return [V((p.x, -p.y, p.z)) for p in pts]


def panel_obj(name, bm, mats, comp, *, inside, thickness=PANEL_T, edge=0.0015, uv=0.15, sharp=40):
    geo.face_out(bm, inside)
    o = geo.obj(name, bm, None, comp, mats=mats, sharp=sharp, uv=uv)
    geo.solidify(o, thickness, offset=-1.0)
    geo.bevel(o, edge, 1, 50.0, harden=False)
    return o


# ── fenders ───────────────────────────────────────────────────────────
FF = dict(  # front fender (left)
    xs=[0.300, 0.330, 0.380, 0.460, 0.580, 0.700, 0.820, 0.900, 0.950, 0.985],
    zs=[(0.30, 0.975), (0.40, 1.003), (0.60, 1.013), (0.85, 1.005), (0.95, 0.992), (0.985, 0.982)],
    ze=[(0.30, 0.640), (0.33, 0.760), (0.38, 0.850), (0.46, 0.890), (0.58, 0.902), (0.75, 0.897), (0.85, 0.872),
        (0.92, 0.835), (0.985, 0.770)],
    yo=[(0.30, 0.572), (0.40, 0.590), (0.75, 0.596), (0.90, 0.590), (0.985, 0.572)],
    yi=[(0.30, 0.215), (0.50, 0.235), (0.58, 0.465), (0.985, 0.465)],
)
RF = dict(  # rear fender (left)
    xs=[-1.100, -1.075, -1.030, -0.950, -0.820, -0.680, -0.560, -0.450, -0.380, -0.330, -0.300],
    zs=[(-1.10, 0.955), (-1.00, 0.985), (-0.80, 1.000), (-0.55, 0.995), (-0.40, 0.975), (-0.30, 0.952)],
    ze=[(-1.10, 0.760), (-1.04, 0.815), (-0.95, 0.858), (-0.80, 0.885), (-0.60, 0.888), (-0.45, 0.862), (-0.38, 0.800),
        (-0.33, 0.720), (-0.30, 0.640)],
    yo=[(-1.10, 0.540), (-1.03, 0.585), (-0.70, 0.598), (-0.45, 0.592), (-0.30, 0.570)],
    yi=[(-1.10, 0.465), (-0.66, 0.465), (-0.58, 0.212), (-0.30, 0.212)],
)


def fender_sections(F):
    secs = []
    for x in F['xs']:
        zs, ze = interp(F['zs'], x), interp(F['ze'], x)
        yo, yi = interp(F['yo'], x), interp(F['yi'], x)
        h = zs - ze
        pts = [
            (yi, zs + 0.010),
            (yi + (yo - yi) * 0.45, zs + 0.007),
            (yo - 0.040, zs - 0.002),
            (yo - 0.008, zs - 0.028),
            (yo, zs - 0.40 * (h - 0.03) - 0.030),
            (yo + 0.002, ze + 0.25 * (h - 0.03) + 0.010),
            (yo - 0.003, ze + 0.008),
            (yo - 0.032, ze),
        ]
        secs.append([V((x, y, z)) for y, z in pts])
    return secs


def fender(F, name, comp, M, right):
    secs = fender_sections(F)
    if right:
        secs = [mirror_pts(s) for s in secs]
    # grey painted top & side, black moulded lower lip
    bm = geo.skin(secs, su=4, sv=3, mat_fn=lambda u, v: 1 if v > 0.80 else 0)
    inside = V((sum(F['xs']) / len(F['xs']), (-0.35 if right else 0.35), 0.80))
    o = panel_obj(name, bm, [M['paint_mineral_grey'], M['plastic_black']], comp, inside=inside)
    geo.weighted_normals(o)
    return o


# ── racks ─────────────────────────────────────────────────────────────
def rack_deck(x0, x1, z_fn, hw_fn, nu=28, nv=24):
    def f(u, v):
        x = x0 + (x1 - x0) * u
        hw = hw_fn(x)
        y = -hw + 2 * hw * v
        return V((x, y, z_fn(x, y)))
    return geo.grid_surface(f, nu, nv)


def rack_block(x0, x1, z_fn, hw_fn, zb_fn, n=26):
    """Rack moulding as a closed solid: textured deck on a skirt that sits on the body."""
    secs = []
    for k in range(n + 1):
        x = x0 + (x1 - x0) * k / n
        hw = hw_fn(x)
        zb = zb_fn(x)

        def zt(y):
            return z_fn(x, y)
        prof = [(0.0, zb), (hw - 0.020, zb), (hw, zb + 0.014), (hw, zt(hw) - 0.012), (hw - 0.012, zt(hw)), (hw * 0.5, zt(hw * 0.5)),
                (0.0, zt(0.0)), (-hw * 0.5, zt(-hw * 0.5)), (-hw + 0.012, zt(-hw)), (-hw, zt(-hw) - 0.012), (-hw, zb + 0.014),
                (-hw + 0.020, zb)]
        secs.append([V((x, y, z)) for y, z in prof])
    return geo.skin(secs, su=1, sv=3, closed_v=True, cap=True)


def rack_rail(x0, x1, z_fn, hw_fn, lift=0.014, r=0.010, n=60):
    """Raised perimeter rail following the deck outline."""
    pts = []
    for k in range(n):
        x = x0 + (x1 - x0) * k / (n - 1)
        pts.append(V((x, hw_fn(x) - 0.012, z_fn(x, hw_fn(x)) + lift)))
    back = [V((p.x, -p.y, p.z)) for p in reversed(pts)]
    loop = pts + back
    return geo.sweep(loop, geo.rounded_rect_profile(0.022, 0.026, 0.008, 2), closed=True, up=(0, 0, 1))


def rack_ribs(x0, x1, z_fn, hw_fn, count, width=0.014):
    ribs = []
    for i in range(count):
        x = x0 + (x1 - x0) * (i + 0.5) / count
        hw = hw_fn(x) - 0.05
        z = z_fn(x, 0)
        ribs.append(geo.box((width, 2 * hw, 0.010), center=(x, 0, z + 0.004)))
    return geo.join(*ribs)


def linq_sockets(points, z_fn):
    out = []
    for (x, y) in points:
        z = z_fn(x, y)
        b = geo.box((0.050, 0.026, 0.008), center=(x, y, z + 0.002))
        out.append(b)
    return geo.join(*out)


def front_rack(ctx):
    M = ctx['M']
    x0, x1 = 0.600, 1.050

    def z_fn(x, y):
        return 1.088 - 0.034 * (x - x0) / (x1 - x0) - 0.010 * (abs(y) / 0.5) ** 4

    def hw_fn(x):
        return 0.497 - 0.085 * smoothstep(0.93, 1.05, x) ** 1.6 - 0.030 * (1 - smoothstep(x0, x0 + 0.05, x))

    k = geo.component(ctx, 'front_rack', 'BODY', V(((x0 + x1) / 2, 0, 1.06)), label='Front rack · 54.4 kg capacity',
                      explode=(0.10, 0.0, 0.62), delay=0.0)
    deck = rack_block(x0, x1, z_fn, hw_fn, lambda x: 1.030 - 0.040 * smoothstep(0.95, 1.04, x))
    o = geo.obj('front_rack', deck, M['plastic_black'], k, sharp=40, uv=0.12)
    geo.bevel(o, 0.004, 2, 40, harden=False)
    geo.weighted_normals(o)
    o = geo.obj('front_rack_rail', rack_rail(x0 + 0.01, x1 - 0.01, z_fn, hw_fn), M['plastic_black'], k, sharp=45, uv=0.1)
    o = geo.obj('front_rack_ribs', geo.join(rack_ribs(x0 + 0.05, x1 - 0.06, z_fn, hw_fn, 7),
                                            linq_sockets([(0.64, 0.36), (0.64, -0.36), (0.98, 0.36), (0.98, -0.36)], z_fn)),
                M['plastic_dark_grey'], k, sharp=40, uv=0.08)
    return k


def rear_rack(ctx):
    M = ctx['M']
    x0, x1 = -1.072, -0.640

    def z_fn(x, y):
        return 1.066 - 0.006 * (x - x0) / (x1 - x0) - 0.010 * (abs(y) / 0.5) ** 4

    def hw_fn(x):
        return 0.502 - 0.070 * (1 - smoothstep(x0, x0 + 0.09, x)) ** 1.6

    k = geo.component(ctx, 'rear_rack', 'BODY', V(((x0 + x1) / 2, 0, 1.05)), label='Rear rack · 109 kg capacity',
                      explode=(-0.12, 0.0, 0.62), delay=0.0)
    deck = rack_block(x0, x1, z_fn, hw_fn, lambda x: 1.016 - 0.020 * (1 - smoothstep(-1.07, -1.00, x)))
    o = geo.obj('rear_rack', deck, M['plastic_black'], k, sharp=40, uv=0.12)
    geo.bevel(o, 0.004, 2, 40, harden=False)
    geo.weighted_normals(o)
    geo.obj('rear_rack_rail', rack_rail(x0 + 0.01, x1 - 0.01, z_fn, hw_fn), M['plastic_black'], k, sharp=45, uv=0.1)
    # side arms reaching forward beside the seat (top view)
    arms = []
    for s in (1, -1):
        arms.append(geo.box((0.110, 0.190, 0.032), center=(-0.590, s * 0.400, 1.046)))
    o = geo.obj('rear_rack_arms', geo.join(*arms), M['plastic_black'], k, sharp=40, uv=0.1)
    geo.bevel(o, 0.008, 2, 40, harden=False)
    geo.obj('rear_rack_ribs', geo.join(rack_ribs(x0 + 0.05, x1 - 0.03, z_fn, hw_fn, 6),
                                       linq_sockets([(-1.00, 0.36), (-1.00, -0.36), (-0.70, 0.36), (-0.70, -0.36)], z_fn)),
            M['plastic_dark_grey'], k, sharp=40, uv=0.08)
    return k


# ── front fascia, grille, lower fascia ───────────────────────────────
FASCIA_XF = [(0.0, 1.035), (0.25, 1.066), (0.55, 1.078), (0.80, 1.072), (1.0, 1.046)]
FASCIA_W = [(0.0, 0.535), (0.5, 0.560), (1.0, 0.548)]
FASCIA_Z0, FASCIA_Z1 = 0.700, 0.990


def fascia_point(u, v):
    """u: -1..1 across, v: 0..1 bottom→top."""
    w = interp(FASCIA_W, v)
    z0 = FASCIA_Z0 - 0.070 * abs(u) ** 3
    z = z0 + (FASCIA_Z1 - z0) * v
    x = interp(FASCIA_XF, v) - 0.105 * abs(u) ** 2.4
    return V((x, u * w, z))


def fascia_xyz(y, z):
    """Point on the fascia at a given (y, z) (Newton-free: sample search)."""
    best = None
    for i in range(41):
        v = i / 40
        for j in range(81):
            u = -1 + 2 * j / 80
            p = fascia_point(u, v)
            d = (p.y - y) ** 2 + (p.z - z) ** 2
            if best is None or d < best[0]:
                best = (d, u, v)
    _, u, v = best
    return fascia_point(u, v), (u, v)


def fascia_uv(y, z, iters=10):
    """(u, v) of the fascia point at a given (y, z): Newton on fascia_point."""
    v = min(1.0, max(0.0, (z - FASCIA_Z0) / (FASCIA_Z1 - FASCIA_Z0)))
    u = max(-1.0, min(1.0, y / interp(FASCIA_W, v)))
    e = 1e-4
    for _ in range(iters):
        p = fascia_point(u, v)
        fu = (fascia_point(u + e, v) - fascia_point(u - e, v)) / (2 * e)
        fv = (fascia_point(u, v + e) - fascia_point(u, v - e)) / (2 * e)
        a, b, c, d = fu.y, fv.y, fu.z, fv.z
        det = a * d - b * c
        ry, rz = y - p.y, z - p.z
        u += (ry * d - b * rz) / det
        v += (a * rz - c * ry) / det
    return u, v


def fascia_x(y, z):
    return fascia_point(*fascia_uv(y, z)).x


def fascia_normal(u, v):
    e = 1e-3
    p = fascia_point(u, v)
    du = fascia_point(min(1, u + e), v) - fascia_point(max(-1, u - e), v)
    dv = fascia_point(u, min(1, v + e)) - fascia_point(u, max(0, v - e))
    n = du.cross(dv).normalized()
    return n if n.x > 0 else -n


def fascia(ctx):
    M = ctx['M']
    k = geo.component(ctx, 'front_fascia', 'BODY', V((1.04, 0, 0.85)), label='Front fascia',
                      explode=(0.52, 0.0, 0.10), delay=0.02)
    bm = geo.grid_surface(lambda u, v: fascia_point(-1 + 2 * u, v), 48, 20)
    for f in bm.faces:
        c = f.calc_center_median()
        f.material_index = 0 if c.z > 0.905 else 1
    o = panel_obj('front_fascia', bm, [M['paint_mineral_grey'], M['plastic_black']], k, inside=V((0.85, 0, 0.85)))
    geo.weighted_normals(o)
    # grille: recessed slats between the headlights
    slats = []
    for i in range(5):
        z = 0.742 + i * 0.016
        p, (u, v) = fascia_xyz(0.0, z)
        slats.append(geo.box((0.010, 0.40 - i * 0.02, 0.006), center=(p.x + 0.002, 0, z)))
    geo.obj('front_grille', geo.join(*slats), M['plastic_dark_grey'], k, sharp=40, uv=0.05)
    # emblem plinth (round badge, BRP studio front view: centred at z 0.897)
    p, (u, v) = fascia_xyz(0.0, 0.897)
    badge = geo.lathe([(0.0, 0.0), (0.030, 0.0), (0.031, 0.003), (0.028, 0.008), (0.0, 0.009)], seg=32, axis='X')
    geo.xform(badge, Matrix.Translation(p + V((-0.002, 0, 0))))
    ring = geo.lathe([(0.020, 0.0), (0.024, 0.0), (0.024, 0.010), (0.020, 0.010), (0.020, 0.0)], seg=32, axis='X')
    geo.xform(ring, Matrix.Translation(p + V((0.002, 0, 0))))
    geo.obj('front_emblem', badge, M['plastic_black_gloss'], k, sharp=40, uv=0.03)
    geo.obj('front_emblem_ring', ring, M['steel_chrome'], k, sharp=40, uv=0.03)
    return k


def lower_fascia(ctx):
    """Front lower panel with the winch opening (BRP front view)."""
    M = ctx['M']
    k = geo.component(ctx, 'lower_fascia', 'BODY', V((1.00, 0, 0.58)), label='Lower front panel',
                      explode=(0.60, 0.0, -0.12), delay=0.04)
    n = 64
    top_hw, bot_hw, z0, z1 = 0.265, 0.150, 0.470, 0.700
    outline = []
    trap = [(-top_hw, z1), (-bot_hw, z0), (bot_hw, z0), (top_hw, z1)]
    outline = geo.resample_loop(geo.round_poly(trap, 0.04, 4), n)
    hole = geo.resample_loop(geo.round_poly([(-0.085, 0.585), (-0.085, 0.470), (0.085, 0.470), (0.085, 0.585)], 0.02, 3), n)
    # align loop starts by angle round the centre so the ring does not twist
    def angle_sort(loop, c):
        k0 = min(range(len(loop)), key=lambda i: math.atan2(loop[i][1] - c[1], loop[i][0] - c[0]) % TAU)
        return loop[k0:] + loop[:k0]
    c = (0.0, 0.56)
    outline = angle_sort(outline, c)
    hole = angle_sort(hole, c)
    if (outline[1][0] - outline[0][0]) * (hole[1][0] - hole[0][0]) + (outline[1][1] - outline[0][1]) * (hole[1][1] - hole[0][1]) < 0:
        hole = [hole[0]] + list(reversed(hole[1:]))
    bm = geo.ring_prism(outline, hole, 0.0, 0.010)
    # (a, b) → plane leaning back 12 deg, at x ≈ 1.0
    for v in bm.verts:
        a, b, t = v.co.x, v.co.y, v.co.z
        x = 1.012 - (0.700 - b) * math.tan(math.radians(12)) - t - 0.02 * (a / top_hw) ** 2
        v.co = V((x, a, b))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
    o = geo.obj('lower_fascia', bm, M['plastic_black'], k, sharp=40, uv=0.1)
    geo.bevel(o, 0.003, 2, 40, harden=False)
    geo.weighted_normals(o)
    return k


# ── side body: footwells, tunnel walls, side panels ──────────────────
FOOT_PROFILE = [(0.330, 0.640), (0.245, 0.470), (0.185, 0.357), (0.160, 0.337), (0.050, 0.337), (-0.080, 0.337),
                (-0.205, 0.337), (-0.232, 0.354), (-0.295, 0.490), (-0.340, 0.640)]
TUNNEL_Y = 0.258


def footwell(ctx, side):
    M = ctx['M']
    s = side
    tag = 'l' if s > 0 else 'r'
    k = geo.component(ctx, f'footwell_{tag}', 'BODY', V((-0.02, s * 0.40, 0.42)),
                      label=('Left' if s > 0 else 'Right') + ' footwell', explode=(0.0, s * 0.42, -0.10), delay=0.06)
    secs = []
    for y, lift in ((TUNNEL_Y, 0.0), (0.330, 0.0), (0.450, 0.0), (0.530, 0.004), (0.548, 0.030)):
        secs.append([V((x, s * y, z + lift)) for x, z in FOOT_PROFILE])
    bm = geo.skin(secs, su=3, sv=3)
    o = panel_obj(f'footwell_{tag}', bm, [M['plastic_black']], k, inside=V((0, s * 0.40, 0.80)), thickness=0.006)
    geo.weighted_normals(o)
    # tunnel / under-seat wall (covers CVT side and airbox)
    outline = [(0.330, 0.640), (0.245, 0.470), (0.170, 0.352), (-0.215, 0.352), (-0.295, 0.490), (-0.340, 0.640),
               (-0.345, 0.900), (-0.150, 0.912), (0.000, 0.905), (0.120, 0.840), (0.260, 0.700)]
    outline = geo.resample_loop(geo.round_poly(outline, 0.03, 3), 64)

    def to3d(a, b):
        return V((a, s * (TUNNEL_Y - 0.004 - 0.010 * smoothstep(0.80, 0.90, b)), b))
    wall = geo.patch(outline, to3d, rings=5)
    o = panel_obj(f'tunnel_wall_{tag}', wall, [M['plastic_black']], k, inside=V((0, 0, 0.6)), thickness=0.004)
    # footrest grip pads (raised cleats, positions after the BRP top view)
    cleats = []
    for (x, y) in ((0.10, 0.33), (0.10, 0.39), (0.10, 0.45), (0.02, 0.36), (0.02, 0.42), (0.02, 0.48),
                   (-0.08, 0.33), (-0.08, 0.39), (-0.08, 0.45), (-0.16, 0.36), (-0.16, 0.42)):
        cleats.append(geo.box((0.050, 0.020, 0.010), center=(x, s * y, 0.347)))
    o = geo.obj(f'footwell_{tag}_cleats', geo.join(*cleats), M['plastic_dark_grey'], k, sharp=40, uv=0.05)
    geo.bevel(o, 0.002, 1, 40)
    return k


def side_panel(ctx, side):
    """Painted XT-P knee panel below the console (BRP side view)."""
    M = ctx['M']
    s = side
    tag = 'l' if s > 0 else 'r'
    k = geo.component(ctx, f'side_panel_{tag}', 'BODY', V((0.13, s * 0.29, 0.86)),
                      label=('Left' if s > 0 else 'Right') + ' side panel', explode=(0.0, s * 0.50, 0.10), delay=0.04)
    outline = [(-0.050, 1.032), (0.100, 1.048), (0.220, 1.046), (0.318, 1.000), (0.326, 0.800), (0.315, 0.665),
               (0.220, 0.640), (0.100, 0.700), (0.000, 0.800), (-0.055, 0.930)]
    outline = geo.resample_loop(geo.round_poly(outline, 0.035, 4), 72)

    def to3d(a, b):
        dome = max(0.0, 1 - ((a - 0.13) / 0.24) ** 2 - ((b - 0.85) / 0.25) ** 2)
        y = 0.268 + 0.040 * smoothstep(1.06, 0.66, b) + 0.020 * dome
        return V((a, s * y, b))
    bm = geo.patch(outline, to3d, rings=8)
    o = panel_obj(f'side_panel_{tag}', bm, [M['paint_mineral_grey']], k, inside=V((0.13, 0, 0.86)))
    geo.weighted_normals(o)
    # orange accent stripe along the lower edge (decal area, no logo)
    stripe = geo.tube([to3d(0.02, 0.79) + V((0, s * 0.004, 0)), to3d(0.12, 0.712) + V((0, s * 0.004, 0)),
                       to3d(0.24, 0.668) + V((0, s * 0.004, 0))], 0.0035, 8)
    geo.obj(f'side_panel_{tag}_accent', stripe, M['paint_orange'], k, sharp=60, uv=0.05)
    return k


# ── console, pod, seat ────────────────────────────────────────────────
def console(ctx):
    M = ctx['M']
    k = geo.component(ctx, 'console', 'BODY', V((0.18, 0, 1.02)), label='Console & fuel-tank cover',
                      explode=(0.0, 0.0, 0.46), delay=0.03)
    zt = [(0.06, 1.040), (0.14, 1.062), (0.22, 1.092), (0.31, 1.128)]
    secs = []
    for x in (0.060, 0.120, 0.180, 0.240, 0.310):
        z = interp(zt, x)
        prof = [(-0.250, 0.935), (-0.240, z - 0.060), (-0.205, z - 0.014), (-0.110, z), (0.0, z + 0.004),
                (0.110, z), (0.205, z - 0.014), (0.240, z - 0.060), (0.250, 0.935)]
        secs.append([V((x, y, zz)) for y, zz in prof])
    bm = geo.skin(secs, su=3, sv=3, mat_fn=lambda u, v: 0 if 0.2 < v < 0.8 else 1)
    o = panel_obj('console', bm, [M['plastic_black'], M['paint_mineral_grey']], k, inside=V((0.18, 0, 0.9)))
    geo.weighted_normals(o)
    # fuel cap and phone-storage lid (BRP: phone storage & USB)
    cap = geo.lathe([(0.0, 0.0), (0.040, 0.0), (0.042, 0.008), (0.036, 0.016), (0.0, 0.018)], seg=32)
    geo.xform(cap, Matrix.Translation((0.11, 0.0, interp(zt, 0.11) + 0.002)))
    lid = geo.box((0.080, 0.150, 0.010), center=(0.185, 0.0, interp(zt, 0.185) + 0.004))
    o = geo.obj('console_lids', geo.join(cap, lid), M['plastic_dark_grey'], k, sharp=40, uv=0.05)
    geo.bevel(o, 0.003, 2, 40, harden=False)
    return k


POD_Z = [(0.290, 1.150), (0.340, 1.205), (0.400, 1.236), (0.470, 1.222), (0.540, 1.170), (0.585, 1.118)]
POD_W = [(0.290, 0.168), (0.340, 0.188), (0.400, 0.196), (0.470, 0.190), (0.540, 0.170), (0.585, 0.150)]


def pod(ctx):
    M = ctx['M']
    k = geo.component(ctx, 'pod', 'BODY', V((0.43, 0, 1.15)), label='Instrument pod',
                      explode=(0.04, 0.0, 0.52), delay=0.0)
    secs = []
    xs = [0.288, 0.300, 0.340, 0.400, 0.470, 0.540, 0.585, 0.596]
    for i, x in enumerate(xs):
        zt, w = interp(POD_Z, x), interp(POD_W, x)
        sc = 0.2 if i in (0, len(xs) - 1) else 1.0
        zb = 1.072
        prof = [(-w, zb), (-w, zt - 0.050), (-w + 0.030, zt - 0.006), (0.0, zt + 0.004), (w - 0.030, zt - 0.006), (w, zt - 0.050),
                (w, zb), (0.0, zb - 0.004)]
        cz = (zt + zb) / 2
        secs.append([V((x, y * sc, cz + (z - cz) * sc)) for y, z in prof])
    bm = geo.skin(secs, su=3, sv=3, closed_v=True)
    o = geo.obj('pod', bm, M['plastic_black'], k, sharp=40, uv=0.12)
    geo.weighted_normals(o)
    ctx['pod_mesh'] = o
    # visor: a lip rising from the pod top and overhanging the display
    tree = geo.bvh_of(o)
    secs = []
    n = 17
    for i in range(n):
        y = -0.140 + 0.280 * i / (n - 1)
        f = 1.0 - abs(y / 0.140) ** 6
        zb = geo.drop(tree, 0.350, y, default=V((0.35, y, 1.21))).z
        prof = [(0.354, zb - 0.006), (0.341, zb + 0.020 * f), (0.318, zb + 0.023 * f), (0.311, zb + 0.019 * f),
                (0.334, zb + 0.015 * f), (0.345, zb - 0.006)]
        secs.append([V((x, y, z)) for x, z in prof])
    o = geo.obj('pod_visor', geo.loft(secs, closed=True, cap_start=True, cap_end=True), M['plastic_black_gloss'], k,
                sharp=50, uv=0.05)
    geo.weighted_normals(o)
    return k


SEAT_X = [-0.656, -0.640, -0.600, -0.500, -0.300, -0.120, 0.000, 0.060, 0.086]
SEAT_W = [(-0.656, 0.120), (-0.640, 0.165), (-0.600, 0.192), (-0.500, 0.203), (-0.300, 0.200), (-0.120, 0.176),
          (0.000, 0.140), (0.060, 0.112), (0.086, 0.070)]
SEAT_Z = [(-0.656, 0.962), (-0.640, 0.978), (-0.600, 0.986), (-0.500, 0.990), (-0.300, 0.978), (-0.120, 0.975),
          (0.000, 0.990), (0.060, 1.010), (0.086, 1.012)]


def seat(ctx):
    M = ctx['M']
    k = geo.component(ctx, 'seat', 'BODY', V((-0.28, 0, 0.95)), label='Seat · special edition',
                      explode=(-0.04, 0.0, 0.60), delay=0.0)
    secs = []
    for x in SEAT_X:
        w, zt = interp(SEAT_W, x), interp(SEAT_Z, x)
        zb = 0.905
        prof = [(0.0, zb), (w - 0.020, zb), (w, zb + 0.022), (w + 0.004, zt - 0.040), (w - 0.028, zt - 0.003),
                (w * 0.45, zt), (0.0, zt + 0.002), (-w * 0.45, zt), (-w + 0.028, zt - 0.003), (-w - 0.004, zt - 0.040),
                (-w, zb + 0.022), (-w + 0.020, zb)]
        secs.append([V((x, y, z)) for y, z in prof])
    # close the ends with shrunken sections
    first = [V((SEAT_X[0] - 0.008, p.y * 0.3, 0.93 + (p.z - 0.93) * 0.5)) for p in secs[0]]
    last = [V((SEAT_X[-1] + 0.010, p.y * 0.3, 0.96 + (p.z - 0.96) * 0.5)) for p in secs[-1]]
    bm = geo.skin([first] + secs + [last], su=3, sv=3, closed_v=True)
    o = geo.obj('seat', bm, M['seat_vinyl'], k, sharp=60, uv=0.08)
    geo.weighted_normals(o)
    # orange stitching along both top seams (BRP: special edition seat, colour stitching)
    st = []
    for s in (1, -1):
        pts = []
        for x in SEAT_X[2:-1]:
            w, zt = interp(SEAT_W, x), interp(SEAT_Z, x)
            pts.append(V((x, s * (w - 0.040), zt - 0.001)))
        st.append(geo.tube(geo.catmull(pts, 6), 0.0016, 6))
    geo.obj('seat_stitching', geo.join(*st), M['stitch_orange'], k, sharp=None, uv=0.02)
    base = geo.box((0.700, 0.300, 0.012), center=(-0.29, 0, 0.900))
    o = geo.obj('seat_base', base, M['plastic_black'], k, sharp=40, uv=0.1)
    geo.bevel(o, 0.004, 1, 40)
    return k


# ── rear fascia ───────────────────────────────────────────────────────
def rear_fascia_point(u, v):
    hw = 0.470
    z0, z1 = 0.760, 0.995
    x = -1.090 - 0.018 * (1 - u * u) + 0.055 * abs(u) ** 3 + 0.010 * math.sin(math.pi * v)
    return V((x, u * hw, z0 + (z1 - z0) * v))


def rear_fascia(ctx):
    M = ctx['M']
    k = geo.component(ctx, 'rear_fascia', 'BODY', V((-1.09, 0, 0.88)), label='Rear fascia',
                      explode=(-0.50, 0.0, 0.08), delay=0.02)
    bm = geo.grid_surface(lambda u, v: rear_fascia_point(-1 + 2 * u, v), 40, 12)
    o = panel_obj('rear_fascia', bm, [M['plastic_black']], k, inside=V((-0.9, 0, 0.88)))
    geo.weighted_normals(o)
    # centre badge plinth and number-plate recess
    p = rear_fascia_point(0, 0.55)
    badge = geo.lathe([(0.0, 0.0), (0.022, 0.0), (0.023, 0.003), (0.020, 0.007), (0.0, 0.008)], seg=28, axis='X')
    geo.xform(badge, Matrix.Translation(p) @ Matrix.Scale(-1, 4, (1, 0, 0)))
    geo.obj('rear_emblem', badge, M['plastic_black_gloss'], k, sharp=40, uv=0.03)
    return k


# ── bumpers ───────────────────────────────────────────────────────────
def front_bumper(ctx):
    """Orange tubular bumper (BRP front & side views)."""
    M = ctx['M']
    k = geo.component(ctx, 'front_bumper', 'BODY', V((1.06, 0, 0.82)), label='Front bumper',
                      explode=(0.72, 0.0, 0.04), delay=0.0)
    r = 0.0185
    half = [V((0.945, 0.480, 1.048)), V((1.015, 0.548, 1.018)), V((1.075, 0.548, 0.952)), V((1.108, 0.515, 0.880)),
            V((1.110, 0.430, 0.800)), V((1.090, 0.300, 0.718)), V((1.075, 0.200, 0.690)), V((1.075, 0.0, 0.690))]
    loop = half + mirror_pts(list(reversed(half[:-1])))
    # the photo landmarks are the tubes' outer surface: pull the nose in to
    # x = 1.1255 (overall length 2,250 mm vs BRP 2,246; any further and the
    # top tube meets the emblem); the legs and frame mounts stay put
    def fit(pts):
        return [V((p.x - 0.011 * geo.smoothstep(0.99, 1.10, p.x), p.y, p.z)) for p in pts]
    tubes = [geo.tube(fit(geo.fillet(loop, 0.06, 6)), r, 18)]
    top = [V((1.075, 0.548, 0.952)), V((1.104, 0.420, 0.902)), V((1.118, 0.205, 0.868)), V((1.118, 0.0, 0.868))]
    top_full = top + mirror_pts(list(reversed(top[:-1])))
    tubes.append(geo.tube(fit(geo.fillet(top_full, 0.06, 6)), r, 18))
    for s in (1, -1):
        leg = [V((1.118, s * 0.219, 0.868)), V((1.076, s * 0.219, 0.690)), V((1.030, s * 0.219, 0.600)), V((0.985, s * 0.219, 0.556))]
        tubes.append(geo.tube(fit(geo.fillet(leg, 0.05, 6)), r * 0.85, 16))
    o = geo.obj('front_bumper', geo.join(*tubes), M['paint_orange'], k, sharp=50, uv=0.08)
    # mounting plates to the frame
    plates = []
    for s in (1, -1):
        plates.append(geo.box((0.012, 0.050, 0.060), center=(0.978, s * 0.219, 0.556)))
    o = geo.obj('front_bumper_mounts', geo.join(*plates), M['powder_black'], k, sharp=40, uv=0.05)
    geo.bevel(o, 0.002, 1, 40)
    return k


def rear_bumper(ctx):
    """Orange rear bumper (BRP rear view): outer loop with a full-width lower
    bar, and short upper bars that frame the outer taillights."""
    M = ctx['M']
    k = geo.component(ctx, 'rear_bumper', 'BODY', V((-1.10, 0, 0.84)), label='Rear bumper',
                      explode=(-0.70, 0.0, 0.04), delay=0.0)
    r = 0.0185
    half = [V((-0.960, 0.500, 0.925)), V((-1.080, 0.505, 0.920)), V((-1.125, 0.500, 0.895)), V((-1.135, 0.508, 0.820)),
            V((-1.135, 0.470, 0.760)), V((-1.135, 0.300, 0.740)), V((-1.135, 0.0, 0.740))]
    loop = half + mirror_pts(list(reversed(half[:-1])))
    # the photo landmark is the tubes' outer surface: pull the loop in to
    # x = -1.130 (overall length 2,255 mm vs BRP 2,246; the upper bars cannot
    # come further forward without meeting the fascia at the taillights)
    def fit(pts):
        return [V((p.x + 0.0235 * geo.smoothstep(-1.04, -1.13, p.x), p.y, p.z)) for p in pts]
    tubes = [geo.tube(fit(geo.fillet(loop, 0.05, 6)), r, 18)]
    for s in (1, -1):
        # starts on the (fitted) outer loop, stops just short of the fascia
        upper = [fit([V((-1.125, s * 0.500, 0.895))])[0], V((-1.113, s * 0.420, 0.885)), V((-1.113, s * 0.305, 0.884)),
                 V((-1.090, s * 0.288, 0.884))]
        tubes.append(geo.tube(geo.fillet(upper, 0.03, 6), r * 0.9, 16))
        # mounting legs forward to the rear V-struts of the frame
        tubes.append(geo.tube(fit([V((-1.130, s * 0.163, 0.740)), V((-0.998, s * 0.163, 0.740))]), r * 0.85, 14))
    geo.obj('rear_bumper', geo.join(*tubes), M['paint_orange'], k, sharp=50, uv=0.08)
    plates = [geo.box((0.010, 0.044, 0.050), center=(-1.004, s * 0.163, 0.740)) for s in (1, -1)]
    o = geo.obj('rear_bumper_mounts', geo.join(*plates), M['powder_black'], k, sharp=40, uv=0.05)
    geo.bevel(o, 0.002, 1, 40)
    return k


def rear_mudguard(ctx, side):
    """Black mud guard behind each rear tyre carrying the round rear reflector
    (BRP rear view); bolted to the rear frame cross tube."""
    M = ctx['M']
    s = side
    tag = 'l' if s > 0 else 'r'
    k = geo.component(ctx, f'rear_mudguard_{tag}', 'BODY', V((-1.04, s * 0.39, 0.73)),
                      label=('Left' if s > 0 else 'Right') + ' rear mud guard', explode=(-0.30, s * 0.20, -0.04), delay=0.06)
    outline = geo.resample_loop(geo.round_poly([(0.255, 0.866), (0.505, 0.800), (0.520, 0.660), (0.470, 0.615),
                                                (0.262, 0.615)], 0.025, 3), 56)

    def surf(off):
        def f(a, b):
            return V((-1.025 - off - 0.012 * ((a - 0.39) / 0.13) ** 2, s * a, b))
        return f
    o = geo.obj(f'rear_mudguard_{tag}', geo.slab(outline, surf(0.0), surf(-0.004)), M['plastic_black'], k, sharp=40, uv=0.08)
    geo.bevel(o, 0.0015, 1, 40, harden=False)
    # mounting tab to the rear frame cross tube (x -1.020, z 0.875)
    tab = geo.box((0.012, 0.040, 0.020), center=(-1.034, s * 0.272, 0.868))
    o = geo.obj(f'rear_mudguard_{tag}_tab', tab, M['powder_black'], k, sharp=40, uv=0.03)
    geo.bevel(o, 0.002, 1, 40)
    # round red reflector (BRP rear view, y ≈ ±0.33, z ≈ 0.69)
    ref = geo.lathe([(0.0, 0.0), (0.034, 0.0), (0.036, 0.004), (0.034, 0.010), (0.0, 0.011)], seg=36, axis='X')
    geo.xform(ref, Matrix.Translation((-1.025 - 0.012 * ((0.33 - 0.39) / 0.13) ** 2 + 0.001, s * 0.330, 0.690))
              @ Matrix.Scale(-1, 4, (1, 0, 0)))
    geo.obj(f'rear_reflector_{tag}', ref, M['reflector_red'], k, sharp=40, uv=0.03)
    return k


# ── handlebar & controls ─────────────────────────────────────────────
HB = dict(clamp=V((0.262, 0.0, 1.132)))


def handlebar(ctx):
    M = ctx['M']
    c = HB['clamp']
    k = geo.component(ctx, 'handlebar', 'BODY', c + V((0, 0, 0.03)), label='Aluminium taper handlebar · handguards',
                      explode=(-0.02, 0.0, 0.72), delay=0.0)
    half = [c, c + V((0.0, 0.080, 0.006)), c + V((-0.012, 0.170, 0.030)), c + V((-0.030, 0.290, 0.048)),
            c + V((-0.042, 0.452, 0.052))]
    left = [V((p.x, p.y, p.z)) for p in half]
    right = [V((p.x, -p.y, p.z)) for p in half]
    path = list(reversed(right)) + left[1:]
    tube = geo.tube(geo.catmull(path, 6), 0.0143, 18)
    o = geo.obj('handlebar', tube, M['alu_black'], k, sharp=60, uv=0.06)
    clamp = geo.box((0.050, 0.090, 0.040), center=c + V((0.0, 0.0, -0.004)))
    riser = geo.cylinder(0.022, 0.06, seg=20, axis='Z', center=c + V((0.0, 0.0, -0.040)))
    o = geo.obj('handlebar_clamp', geo.join(clamp, riser), M['alu_black'], k, sharp=40, uv=0.05)
    geo.bevel(o, 0.004, 2, 40)
    grips, guards, ctrl = [], [], []
    for s in (1, -1):
        g0 = V((c.x - 0.036, s * 0.330, c.z + 0.050))
        g1 = V((c.x - 0.042, s * 0.452, c.z + 0.052))
        d = (g1 - g0).normalized()
        grip = geo.lathe([(0.0145, 0.0), (0.0175, 0.004), (0.0180, 0.020), (0.0172, 0.060), (0.0180, 0.100), (0.0185, 0.118),
                          (0.0150, 0.124), (0.0, 0.124)], seg=20)
        geo.orient(grip, g0, d)
        grips.append(grip)
        # sport handguard: C-section shell round the front of the hand (BRP front view: y 0.30-0.452, z 1.11-1.21)
        secs = []
        for y in (0.300, 0.340, 0.400, 0.440, 0.456):
            t = (y - 0.300) / 0.156
            sx = 1.0 - 0.25 * smoothstep(0.85, 1.0, t)
            cx, cz = c.x + 0.010, c.z + 0.058
            prof = [(-0.040, -0.040), (0.030, -0.046), (0.060, -0.020), (0.064, 0.012), (0.044, 0.046), (-0.020, 0.052),
                    (-0.050, 0.040)]
            secs.append([V((cx + px * sx, s * y, cz + pz * sx)) for px, pz in prof])
        g = geo.skin(secs, su=2, sv=2)
        geo.face_out(g, V((c.x + 0.01, s * 0.38, c.z + 0.058)))
        guards.append(g)
        # switch housing, brake lever, throttle lever
        sw = geo.box((0.050, 0.045, 0.050), center=V((c.x - 0.030, s * 0.290, c.z + 0.048)))
        lever = geo.tube([V((c.x - 0.010, s * 0.300, c.z + 0.060)), V((c.x + 0.030, s * 0.330, c.z + 0.062)),
                          V((c.x + 0.040, s * 0.430, c.z + 0.050))], 0.005, 8)
        mc = geo.box((0.040, 0.045, 0.035), center=V((c.x - 0.005, s * 0.255, c.z + 0.060)))
        ctrl += [sw, lever, mc]
    geo.obj('handlebar_grips', geo.join(*grips), M['rubber_hose'], k, sharp=50, uv=0.03)
    o = geo.obj('handguards', geo.join(*guards), M['plastic_black'], k, sharp=40, uv=0.06)
    geo.solidify(o, 0.004, offset=-1.0)
    geo.weighted_normals(o)
    o = geo.obj('handlebar_controls', geo.join(*ctrl), M['plastic_black'], k, sharp=40, uv=0.04)
    geo.bevel(o, 0.004, 2, 40, harden=False)
    return k


def build(ctx):
    M = ctx['M']
    front_rack(ctx)
    rear_rack(ctx)
    for side in (1, -1):
        tag = 'l' if side > 0 else 'r'
        where = 'Left' if side > 0 else 'Right'
        k = geo.component(ctx, f'front_fender_{tag}', 'BODY', V((0.64, side * 0.50, 0.95)), label=f'{where} front fender',
                          explode=(0.06, side * 0.46, 0.30), delay=0.02)
        fender(FF, f'front_fender_{tag}', k, M, side < 0)
        k = geo.component(ctx, f'rear_fender_{tag}', 'BODY', V((-0.70, side * 0.50, 0.95)), label=f'{where} rear fender',
                          explode=(-0.06, side * 0.46, 0.30), delay=0.02)
        fender(RF, f'rear_fender_{tag}', k, M, side < 0)
        footwell(ctx, side)
        side_panel(ctx, side)
        rear_mudguard(ctx, side)
    fascia(ctx)
    lower_fascia(ctx)
    console(ctx)
    pod(ctx)
    seat(ctx)
    rear_fascia(ctx)
    front_bumper(ctx)
    rear_bumper(ctx)
    handlebar(ctx)

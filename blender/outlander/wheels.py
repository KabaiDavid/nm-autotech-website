"""Wheels: 27 in lug tyres on 14 in beadlock rims.

Tyre sizes, rim diameter and wheel type are BRP data (27x8-14 front,
27x10-14 rear, 14 in aluminium beadlock). The tread is a representative
staggered-lug pattern in the spirit of the XPS Trail King 2; it is not a
scan of the real tyre. Rim widths (7 in / 8 in) and the spoke layout are
representative.

Every wheel is built in a local frame: origin at the wheel centre,
+Y = outboard, +X forward, +Z up. Right-hand wheels are mirrored.
"""
import math
import bmesh
from mathutils import Matrix, Vector
from . import geo, spec
from .geo import V, TAU

LUG_DEPTH = 0.016
PITCHES = 22


# ── tyre profile ──────────────────────────────────────────────────────
def _half_profile(W, rw, rt, rim_r):
    """Outboard half of the carcass outline, crown centre → bead, as (y, r)."""
    ctrl = [
        (0.0, rt),
        (W * 0.20, rt - 0.0012),
        (W * 0.36, rt - 0.0045),
        (W * 0.445, rt - 0.014),
        (W * 0.49, rt - 0.034),
        (W * 0.50, rim_r + 0.095),
        (W * 0.49, rim_r + 0.062),
        (W * 0.455, rim_r + 0.034),
        (rw / 2 + 0.012, rim_r + 0.013),
        (rw / 2 + 0.003, rim_r + 0.001),
    ]
    pts = geo.catmull([V((y, r, 0)) for y, r in ctrl], steps=5)
    out = [(p.x, p.y) for p in pts]
    # cumulative arc length from the crown centre
    s = [0.0]
    for a, b in zip(out, out[1:]):
        s.append(s[-1] + math.hypot(b[0] - a[0], b[1] - a[1]))
    return out, s


class Profile:
    def __init__(self, W, rw, rt, rim_r):
        self.pts, self.s = _half_profile(W, rw, rt, rim_r)
        self.length = self.s[-1]
        # where the crown turns into the sidewall (normal leaves the radial)
        self.shoulder = next(si for (si, i) in zip(self.s, range(len(self.s)))
                             if self._normal_at_index(i)[0] > 0.55)

    def _normal_at_index(self, i):
        a = self.pts[max(i - 1, 0)]
        b = self.pts[min(i + 1, len(self.pts) - 1)]
        ty, tr = b[0] - a[0], b[1] - a[1]
        l = math.hypot(ty, tr) or 1.0
        return (-tr / l, ty / l)  # (ny, nr), outward

    def at(self, u):
        """Point and outward normal at signed arc length u (u<0: inboard half)."""
        sgn = -1.0 if u < 0 else 1.0
        u = min(abs(u), self.length)
        i = 1
        while i < len(self.s) - 1 and self.s[i] < u:
            i += 1
        s0, s1 = self.s[i - 1], self.s[i]
        t = 0.0 if s1 == s0 else (u - s0) / (s1 - s0)
        (y0, r0), (y1, r1) = self.pts[i - 1], self.pts[i]
        y, r = y0 + (y1 - y0) * t, r0 + (r1 - r0) * t
        n0, n1 = self._normal_at_index(i - 1), self._normal_at_index(i)
        ny, nr = n0[0] + (n1[0] - n0[0]) * t, n0[1] + (n1[1] - n0[1]) * t
        l = math.hypot(ny, nr) or 1.0
        return sgn * y, r, sgn * ny / l, nr / l


def _surf(prof, theta, u, h):
    y, r, ny, nr = prof.at(u)
    rr = r + nr * h
    return V((rr * math.cos(theta), y + ny * h, rr * math.sin(theta)))


def _lug(prof, u_a, u_b, theta0, slant, width, depth, n_u=5, step=0.0, step_at=0.55, width_end=None):
    """One tread block following the carcass from u_a to u_b.

    step     tangential offset (m) introduced at `step_at` of the length,
             giving the stepped Z-shape of a trail tyre lug
    """
    width_end = width if width_end is None else width_end
    sgn = 1.0 if u_b > 0 else -1.0
    fr = [k / n_u for k in range(n_u + 1)]
    if step:
        fr = sorted(set(fr + [step_at - 0.04, step_at + 0.04]))
    secs = []
    for f in fr:
        u = u_a + (u_b - u_a) * f
        _, r, _, _ = prof.at(u)
        over = max(0.0, abs(u) - prof.shoulder)
        h = depth * max(0.5, 1.0 - over / 0.06)
        st = step if (step and f >= step_at + 0.04 - 1e-9) else 0.0
        th = theta0 + slant * (abs(u) / prof.length) + st / r
        w = width + (width_end - width) * f
        hw = w / 2 / r
        c = 0.003 / r
        dr = 0.0022 / r
        ring = [(-hw - dr, -0.003), (-hw, h - 0.0028), (-hw + c, h), (hw - c, h), (hw, h - 0.0028), (hw + dr, -0.003)]
        secs.append([_surf(prof, th + a, u, hh) for a, hh in ring])
    if sgn < 0:
        secs.reverse()
    return geo.loft(secs, closed=True, cap_start=True, cap_end=True)


def tyre(W, rw, rim_r=spec.RIM_R, rt=spec.TYRE_R - LUG_DEPTH):
    prof = Profile(W, rw, rt, rim_r)
    # carcass: full outline (inboard bead → outboard bead) closed along the rim
    half = prof.pts
    outline = [(-y, r) for y, r in reversed(half)] + [(y, r) for y, r in half[1:]]
    outline += [(rw / 2 + 0.002, rim_r - 0.004), (-rw / 2 - 0.002, rim_r - 0.004), outline[0]]
    carcass = geo.lathe([(r, y) for y, r in outline], seg=128, axis='Y')

    d = TAU / PITCHES
    end = prof.shoulder + 0.036
    lugs = []
    for i in range(PITCHES):
        t = i * d
        slant = 0.16 * d
        for sgn, ph in ((1, 0.0), (-1, 0.5)):
            # long stepped lug: crosses the centre line, wraps onto the sidewall
            lugs.append(_lug(prof, -sgn * 0.012, sgn * (end + 0.016), t + ph * d, slant, 0.030, LUG_DEPTH,
                             n_u=7, step=0.011, step_at=0.5, width_end=0.041))
            # short shoulder lug between two long ones
            lugs.append(_lug(prof, sgn * prof.shoulder * 0.48, sgn * (end - 0.012), t + (ph + 0.5) * d + 0.004, slant,
                             0.027, LUG_DEPTH, n_u=4, width_end=0.034))
    tread = geo.join(*lugs)

    # raised label band and rim guard on both sidewalls
    bands = []
    for sgn in (1, -1):
        for (r0, r1, hgt) in ((rim_r + 0.050, rim_r + 0.056, 0.0025), (rim_r + 0.016, rim_r + 0.024, 0.004)):
            prof_band = []
            for rr in (r0, (r0 + r1) / 2, r1):
                # find the outboard sidewall y at radius rr (scan bead → shoulder)
                y = next(p[0] for p in reversed(half) if p[1] >= rr)
                bump = hgt if rr == (r0 + r1) / 2 else 0.0
                prof_band.append((rr, sgn * (y + bump - 0.0005)))
            bands.append(geo.lathe(prof_band, seg=128, axis='Y'))
    return geo.join(carcass, tread, *bands)


# ── rim ───────────────────────────────────────────────────────────────
def rim_barrel(rw, rim_r=spec.RIM_R):
    p = [
        (rim_r + 0.012, -rw / 2 - 0.010),
        (rim_r + 0.014, -rw / 2 - 0.004),
        (rim_r + 0.006, -rw / 2 + 0.001),
        (rim_r - 0.001, -rw / 2 + 0.006),
        (rim_r - 0.004, -rw / 2 + 0.024),
        (rim_r - 0.024, -rw / 2 + 0.040),
        (rim_r - 0.024, rw / 2 - 0.046),
        (rim_r - 0.006, rw / 2 - 0.028),
        (rim_r - 0.001, rw / 2 - 0.004),
        (rim_r + 0.022, rw / 2 - 0.002),   # inner beadlock flange face
        (0.199, rw / 2 - 0.002),
        (0.199, rw / 2 - 0.010),
        (rim_r + 0.020, rw / 2 - 0.012),
        (rim_r - 0.008, rw / 2 - 0.018),
        (rim_r - 0.030, rw / 2 - 0.046),
        (rim_r - 0.030, -rw / 2 + 0.042),
        (rim_r - 0.010, -rw / 2 + 0.020),
        (rim_r + 0.006, -rw / 2 - 0.004),
        (rim_r + 0.006, -rw / 2 - 0.010),
        (rim_r + 0.012, -rw / 2 - 0.010),
    ]
    return geo.lathe(p, seg=96, axis='Y')


def _ring_solid(outer, inner, y0, y1):
    """Annulus between two equal-length planar loops (x, z), from y0 to y1."""
    bm = bmesh.new()
    n = len(outer)
    oa = [bm.verts.new((x, y0, z)) for x, z in outer]
    ob = [bm.verts.new((x, y1, z)) for x, z in outer]
    ia = [bm.verts.new((x, y0, z)) for x, z in inner]
    ib = [bm.verts.new((x, y1, z)) for x, z in inner]
    for i in range(n):
        j = (i + 1) % n
        bm.faces.new((ob[i], ob[j], ib[j], ib[i]))
        bm.faces.new((oa[j], oa[i], ia[i], ia[j]))
        bm.faces.new((oa[i], oa[j], ob[j], ob[i]))
        bm.faces.new((ia[j], ia[i], ib[i], ib[j]))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
    return bm


def beadlock_ring(rw, tabs=8, n=160):
    r_out, r_in, r_tab = 0.2005, 0.160, 0.136
    outer, inner = [], []
    for i in range(n):
        a = TAU * i / n
        outer.append((r_out * math.cos(a), r_out * math.sin(a)))
        # inward tabs between the spokes (flat-topped, filleted)
        ph = (a * tabs / TAU) % 1.0
        w = 0.40
        d = min(ph, 1.0 - ph)          # tabs centred on the spokes
        t = 1.0 if d < w / 2 else max(0.0, 1.0 - (d - w / 2) / 0.05)
        t = t * t * (3 - 2 * t)
        r = r_in + (r_tab - r_in) * t
        inner.append((r * math.cos(a), r * math.sin(a)))
    y0 = rw / 2 + 0.004
    return _ring_solid(outer, inner, y0, y0 + 0.013)


def beadlock_bolts(rw, count=16):
    y0 = rw / 2 + 0.017
    rr = 0.1835

    def one(i):
        b = geo.lathe([(0.0, 0.0), (0.0068, 0.0), (0.0068, 0.0018), (0.0058, 0.0042), (0.0032, 0.0052), (0.0, 0.0052)], seg=16, axis='Y')
        sock = geo.hexagon(0.0026, 0.002, axis='Y', center=(0, 0.0053, 0))
        b = geo.join(b, sock)
        geo.xform(b, Matrix.Translation((rr, y0, 0)))
        return b
    return geo.spin_copies(one, count, (0, 0, 0), 'Y', phase=TAU / count / 2)


def _sector_frame(a):
    rad = V((math.cos(a), 0, math.sin(a)))
    tan = V((-math.sin(a), 0, math.cos(a)))
    return rad, tan


def _bar(p0, p1, w0, w1, th, y0, y1, r=0.003):
    """Flat bar in the wheel face from p0 to p1 (x, z points), widths w0→w1."""
    a, b = V((p0[0], 0, p0[1])), V((p1[0], 0, p1[1]))
    d = (b - a).normalized()
    n = V((0, 1, 0)).cross(d).normalized()
    ax = V((0, 1, 0))
    secs = []
    for t, w, y in ((0.0, w0, y0), (1.0, w1, y1)):
        c = a.lerp(b, t) + ax * y
        secs.append([c + n * px + ax * py for px, py in geo.rounded_rect_profile(w, th, r, 2)])
    return geo.loft(secs, closed=True, cap_start=True, cap_end=True)


def wheel_centre(rw, spokes=8):
    """Hub pad, octagonal inner frame, spokes and outer ring (BRP beadlock style)."""
    hub_y = -0.012
    face = rw / 2 - 0.022
    pad = geo.lathe([(0.034, hub_y + 0.024), (0.040, hub_y + 0.034), (0.070, hub_y + 0.036), (0.078, hub_y + 0.030),
                     (0.078, hub_y), (0.042, hub_y), (0.034, hub_y + 0.008), (0.034, hub_y + 0.024)],
                    seg=64, axis='Y')
    parts = [pad]
    rim_r_in = spec.RIM_R - 0.024
    parts.append(geo.lathe([(0.146, face - 0.026), (0.146, face + 0.004), (0.152, face + 0.010), (rim_r_in, face + 0.012),
                            (rim_r_in, face - 0.040), (0.146, face - 0.026)], seg=96, axis='Y'))
    # octagonal inner frame
    oct_r = 0.100
    corners = [(oct_r * math.cos(TAU * (i + 0.5) / spokes), oct_r * math.sin(TAU * (i + 0.5) / spokes)) for i in range(spokes)]
    for i in range(spokes):
        p0, p1 = corners[i], corners[(i + 1) % spokes]
        parts.append(_bar(p0, p1, 0.016, 0.016, 0.020, face - 0.020, face - 0.020))
    for i in range(spokes):
        a = TAU * i / spokes
        rad, tan = _sector_frame(a)
        # spoke: hub pad → octagon → outer ring
        parts.append(_bar((0.070 * rad.x, 0.070 * rad.z), (0.096 * rad.x, 0.096 * rad.z), 0.030, 0.030, 0.020, hub_y + 0.026, face - 0.020))
        parts.append(_bar((0.104 * rad.x, 0.104 * rad.z), (0.150 * rad.x, 0.150 * rad.z), 0.032, 0.038, 0.022, face - 0.016, face - 0.008))
        # window divider between spokes (the inner frame of each pocket)
        a2 = a + TAU / spokes / 2
        rad2, _ = _sector_frame(a2)
        parts.append(_bar((0.106 * rad2.x, 0.106 * rad2.z), (0.124 * rad2.x, 0.124 * rad2.z), 0.016, 0.012, 0.014, face - 0.020, face - 0.018))
    return geo.join(*parts)


def lug_nuts(count=4, pcd=0.137):
    hub_y = -0.012 + 0.036

    def one(i):
        hexn = geo.hexagon(0.019, 0.014, axis='Y', center=(0, hub_y + 0.007, 0))
        cone = geo.lathe([(0.0105, 0.0), (0.0105, 0.004), (0.0075, 0.010), (0.0045, 0.0125), (0.0, 0.0125)], seg=20, axis='Y')
        geo.xform(cone, Matrix.Translation((0, hub_y + 0.014, 0)))
        stud = geo.cylinder(0.0055, 0.016, seg=12, axis='Y', center=(0, hub_y + 0.006, 0))
        b = geo.join(hexn, cone, stud)
        geo.xform(b, Matrix.Translation((pcd / 2, 0, 0)))
        return b
    return geo.spin_copies(one, count, (0, 0, 0), 'Y', phase=TAU / 8)


def centre_cap():
    y = -0.012 + 0.034
    return geo.lathe([(0.0, y + 0.022), (0.020, y + 0.020), (0.030, y + 0.012), (0.034, y + 0.002), (0.034, y), (0.0, y)],
                     seg=40, axis='Y')


def valve_stem(rw):
    a = math.radians(-60)
    base = V((math.cos(a), 0, math.sin(a))) * 0.150
    b = geo.lathe([(0.0, 0.0), (0.0045, 0.0), (0.0045, 0.018), (0.0032, 0.020), (0.0032, 0.030), (0.0, 0.030)], seg=12, axis='Z')
    geo.orient(b, base + V((0, rw / 2 - 0.038, 0)), V((0, 1, 0.35)))
    return b


# ── assembly ──────────────────────────────────────────────────────────
def build(ctx):
    """Four wheel components under the WHEELS group."""
    M = ctx['M']
    corners = {
        'fl': (spec.AXLE_F, +spec.TRACK_F / 2, spec.TYRE_W_F, 0.1778),
        'fr': (spec.AXLE_F, -spec.TRACK_F / 2, spec.TYRE_W_F, 0.1778),
        'rl': (spec.AXLE_R, +spec.TRACK_R / 2, spec.TYRE_W_R, 0.2032),
        'rr': (spec.AXLE_R, -spec.TRACK_R / 2, spec.TYRE_W_R, 0.2032),
    }
    cache = {}
    out = {}
    for key, (x, y, W, rw) in corners.items():
        right = y < 0
        front = key[0] == 'f'
        centre = V((x, y, spec.WHEEL_Z))
        side = -1 if right else 1
        label = ('Front' if front else 'Rear') + (' right' if right else ' left') + ' wheel'
        comp = geo.component(ctx, 'wheel_' + key, 'WHEELS', centre, label=label,
                             explode=(0.0, side * 0.62, 0.02), delay=0.05)
        out[key] = comp

        def make(name, fn, mat, **kw):
            ck = (name, front)
            if ck not in cache:
                cache[ck] = fn()
            bm = geo.copy(cache[ck])
            if right:
                geo.mirror_y(bm)
            geo.xform(bm, Matrix.Translation(centre))
            return geo.obj(f'wheel_{key}_{name}', bm, mat, comp, **kw)

        make('tyre', lambda: tyre(W, rw), M['rubber_tyre'], sharp=32, uv=0.12)
        b = make('rim', lambda: rim_barrel(rw), M['wheel_black'], sharp=40, uv=0.1)
        geo.weighted_normals(b)
        c = make('centre', lambda: wheel_centre(rw), M['wheel_black'], sharp=40, uv=0.1)
        geo.bevel(c, 0.0012, 2, 35)
        geo.weighted_normals(c)
        r = make('beadlock_ring', lambda: beadlock_ring(rw), M['paint_orange'], sharp=40, uv=0.1)
        geo.bevel(r, 0.0015, 2, 35)
        geo.weighted_normals(r)
        make('beadlock_bolts', lambda: beadlock_bolts(rw), M['steel_dark'], sharp=40, uv=0.05)
        make('lug_nuts', lug_nuts, M['steel_dark'], sharp=40, uv=0.05)
        make('centre_cap', centre_cap, M['wheel_black'], sharp=50, uv=0.05)
        make('valve', lambda: valve_stem(rw), M['rubber_hose'], sharp=50, uv=0.05)
    return out

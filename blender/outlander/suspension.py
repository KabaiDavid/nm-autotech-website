"""Front and rear suspension: arched double A-arms, FOX-style coil-overs,
knuckles, hubs, 214 mm brake discs, twin-piston calipers, front sway bar.

BRP data: arched double A-arm front (27.4 cm travel, sway bar) and rear
(30.5 cm travel); FOX 1.5 PODIUM QS3 shocks; dual 214 mm discs with
hydraulic twin-piston calipers front and rear.
Pivot points, arm shapes and shock mounts are representative: they are
laid out from the studio photographs (shock positions, wheel centres)
and kept mechanically coherent; they are NOT factory hard points.

Built for the left side (+Y) and mirrored for the right.
"""
import math
from mathutils import Matrix, Vector
from . import geo, spec
from .geo import V, TAU

# ── hard points (left side; REP unless noted) ─────────────────────────
FRONT = dict(
    wheel=V((spec.AXLE_F, spec.TRACK_F / 2, spec.WHEEL_Z)),     # REF
    ubj=V((0.665, 0.438, 0.462)), lbj=V((0.680, 0.446, 0.214)),
    up_f=V((0.800, 0.175, 0.505)), up_r=V((0.615, 0.175, 0.505)),
    lo_f=V((0.805, 0.150, 0.335)), lo_r=V((0.470, 0.150, 0.335)),
    shock_lo=V((0.575, 0.360, 0.290)), shock_up=V((0.480, 0.252, 0.765)),   # behind the axle (REF photo)
    steer=V((0.600, 0.405, 0.214)),            # tie-rod end on the knuckle arm (low, behind)
    caliper_angle=math.radians(35),            # front-upper quadrant (REF photo)
    arch_up=0.035, arch_lo=0.045,
)
REAR = dict(
    wheel=V((spec.AXLE_R, spec.TRACK_R / 2, spec.WHEEL_Z)),     # REF
    ubj=V((-0.655, 0.414, 0.462)), lbj=V((-0.680, 0.414, 0.218)),
    up_f=V((-0.560, 0.175, 0.505)), up_r=V((-0.720, 0.175, 0.505)),
    lo_f=V((-0.520, 0.150, 0.335)), lo_r=V((-0.860, 0.150, 0.335)),
    shock_lo=V((-0.765, 0.360, 0.290)), shock_up=V((-0.800, 0.250, 0.800)),
    steer=V((-0.585, 0.395, 0.270)),           # toe-link end
    caliper_angle=math.radians(145),           # rear-upper quadrant
    arch_up=0.030, arch_lo=0.045,
)
HUB_FACE = -0.012          # hub mounting face, wheel-local Y (matches wheels.py)


# ── small hardware ────────────────────────────────────────────────────
def bushing(center, axis, r=0.017, length=0.048, r_in=0.007):
    b = geo.lathe([(r_in, -length / 2), (r, -length / 2), (r, length / 2), (r_in, length / 2), (r_in, -length / 2)], seg=20)
    return geo.orient(b, center, axis)


def bolt_head(center, axis, size=0.013, length=0.008):
    b = geo.hexagon(size, length, axis='Z', center=(0, 0, length / 2))
    return geo.orient(b, center, axis)


def rod_end(center, axis, r=0.013):
    body = geo.lathe([(0.0, -0.009), (r, -0.009), (r, 0.009), (0.0, 0.009)], seg=18)
    return geo.orient(body, center, axis)


def ball_joint(center, axis):
    """Ball-joint housing with rubber boot and castle nut."""
    a = V(axis).normalized()
    housing = geo.orient(geo.lathe([(0.0, -0.016), (0.021, -0.016), (0.021, 0.010), (0.0, 0.010)], seg=20), center, a)
    boot = geo.orient(geo.lathe([(0.019, 0.010), (0.017, 0.018), (0.010, 0.026), (0.008, 0.032), (0.0, 0.032)], seg=16), center, a)
    return housing, boot


# ── A-arm ─────────────────────────────────────────────────────────────
def a_arm(pf, pr, ball, arch, r=0.0125, brace=0.62, shock_mount=None):
    """Tubular arched A-arm: two legs, a cross brace, pivot sleeves, ball cup."""
    up = V((0, 0, 1))

    def leg(p0, p1):
        mid = p0.lerp(p1, 0.5) + up * arch
        q = p0.lerp(p1, 0.18) + up * arch * 0.55
        s = p0.lerp(p1, 0.82) + up * arch * 0.55
        return geo.catmull([p0, q, mid, s, p1], steps=5)

    lf, lr = leg(pf, ball), leg(pr, ball)
    tubes = [geo.tube(lf, r, 14), geo.tube(lr, r, 14)]
    # cross brace (flattened tube)
    a = lf[int(len(lf) * brace)]
    b = lr[int(len(lr) * brace)]
    tubes.append(geo.tube([a, b], r * 0.8, 12))
    # gusset plate near the ball joint
    g0 = lf[int(len(lf) * 0.86)]
    g1 = lr[int(len(lr) * 0.86)]
    n = (g1 - g0).cross(ball - g0).normalized()
    if n.z < 0:
        n = -n
    plate = geo.loft([[g0 + n * 0.004, g1 + n * 0.004, ball + n * 0.004],
                      [g0 - n * 0.004, g1 - n * 0.004, ball - n * 0.004]], closed=True, cap_start=True, cap_end=True)
    tubes.append(plate)
    sleeves = [bushing(pf, (1, 0, 0), 0.019, 0.050), bushing(pr, (1, 0, 0), 0.019, 0.050)]
    cup = geo.orient(geo.lathe([(0.0, -0.014), (0.026, -0.014), (0.026, 0.014), (0.0, 0.014)], seg=20), ball, (0, 0, 1))
    tubes.append(cup)
    if shock_mount is not None:
        # outrigger from the nearest point of a leg to the shock eye, then clevis tabs
        near = min(lf + lr, key=lambda p: (p - shock_mount).length)
        tubes.append(geo.tube([near, shock_mount + V((0, 0, -0.010))], r * 0.9, 12))
        for s in (-1, 1):
            tab = geo.box((0.040, 0.005, 0.045), center=(0, 0, 0))
            geo.xform(tab, Matrix.Translation(shock_mount + V((0.016 * s, 0, -0.012))) @ Matrix.Rotation(math.pi / 2, 4, 'Z'))
            tubes.append(tab)
    return geo.join(*tubes), geo.join(*sleeves)


# ── coil-over shock ───────────────────────────────────────────────────
def coilover(lo, up, front=True):
    """FOX-style piggyback coil-over, eye to eye from lo (shaft) to up (body)."""
    d = up - lo
    L = d.length
    ax = d.normalized()
    side = V((1, 0, 0))

    def at(t):  # point along the axis, t in metres from the lower eye
        return lo + ax * t

    def cyl(t0, t1, r, seg=24, r1=None):
        b = geo.lathe([(0.0, 0.0), (r, 0.0), (r if r1 is None else r1, t1 - t0), (0.0, t1 - t0)], seg=seg)
        return geo.orient(b, at(t0), ax)

    body = geo.join(
        cyl(L - 0.300, L - 0.035, 0.0225, 32),
        cyl(L - 0.300, L - 0.292, 0.0255, 32),            # seal head
        cyl(L - 0.120, L - 0.090, 0.0300, 32),            # threaded collar
    )
    # piggyback reservoir with QS3 compression adjuster
    rdir = ax.cross(side).normalized()
    if rdir.dot(V((0, 1, 0))) < 0:
        rdir = -rdir
    rb = at(L - 0.045) + rdir * 0.046
    res = geo.lathe([(0.0, 0.0), (0.0205, 0.0), (0.0205, 0.115), (0.0, 0.115)], seg=28)
    geo.orient(res, rb, -ax)
    bridge = geo.box((0.030, 0.050, 0.026))
    bm = Matrix.Translation(at(L - 0.045) + rdir * 0.023)
    geo.xform(bridge, bm)
    top = geo.lathe([(0.0, -0.022), (0.026, -0.022), (0.026, 0.014), (0.0, 0.014)], seg=28)
    geo.orient(top, at(L - 0.030), ax)
    eye_up = geo.orient(geo.lathe([(0.008, -0.020), (0.020, -0.020), (0.020, 0.020), (0.008, 0.020), (0.008, -0.020)], seg=20), up, side)
    body = geo.join(body, res, bridge, top, eye_up)

    knob = geo.lathe([(0.0, 0.0), (0.014, 0.0), (0.014, 0.012), (0.0, 0.012)], seg=16)
    geo.orient(knob, rb - ax * 0.115, -ax)

    shaft = geo.join(cyl(0.022, L - 0.290, 0.0085, 16),
                     geo.orient(geo.lathe([(0.008, -0.019), (0.019, -0.019), (0.019, 0.019), (0.008, 0.019), (0.008, -0.019)], seg=20), lo, side),
                     cyl(0.012, 0.030, 0.012, 16))
    seats = geo.join(cyl(0.052, 0.062, 0.041, 32),       # lower spring seat
                     cyl(L - 0.098, L - 0.088, 0.043, 32),  # upper seat / crossover ring
                     cyl(L - 0.300 - 0.020, L - 0.300, 0.016, 20))  # bump stop
    spring = geo.helix(0.0360, 0, 8.0, 0.0110, seg=10, steps_per_turn=40,
                       axis_from=at(0.062), axis_to=at(L - 0.098), closed_ends=True)
    return body, knob, shaft, seats, spring


# ── knuckle, hub, brake ───────────────────────────────────────────────
def _taper_bar(p0, p1, w0, w1, t0, t1, normal):
    d = (p1 - p0).normalized()
    n = V(normal).normalized()
    b = d.cross(n).normalized()
    secs = []
    for p, w, t in ((p0, w0, t0), (p1, w1, t1)):
        secs.append([p + b * x + n * y for x, y in geo.rounded_rect_profile(w, t, min(w, t) * 0.3, 2)])
    return geo.loft(secs, closed=True, cap_start=True, cap_end=True)


def knuckle(hp, c):
    """Upright: spindle boss, arms to both ball joints, steering/toe arm, caliper ears."""
    y_axis = V((0, 1, 0))
    boss_c = V((c.x, hp['ubj'].y + 0.004, c.z))
    boss = geo.lathe([(0.047, -0.030), (0.055, -0.030), (0.058, -0.020), (0.058, 0.004), (0.052, 0.012), (0.047, 0.012),
                      (0.047, -0.030)], seg=32, axis='Y')
    geo.xform(boss, Matrix.Translation(boss_c))
    up = _taper_bar(boss_c + V((0, 0, 0.03)), hp['ubj'] + V((0, 0, -0.010)), 0.060, 0.034, 0.036, 0.030, y_axis)
    lo = _taper_bar(boss_c + V((0, 0, -0.03)), hp['lbj'] + V((0, 0, 0.010)), 0.064, 0.036, 0.038, 0.030, y_axis)
    arm = _taper_bar(boss_c + V((0, 0, -0.02)), hp['steer'], 0.040, 0.024, 0.030, 0.022, y_axis)
    eye = geo.orient(geo.lathe([(0.0, -0.012), (0.017, -0.012), (0.017, 0.012), (0.0, 0.012)], seg=16), hp['steer'], (0, 0, 1))
    # caliper mounting ears
    a = hp['caliper_angle']
    ears = []
    for da in (-0.42, 0.42):
        r = 0.082
        p = c + V((math.cos(a + da) * r, 0, math.sin(a + da) * r))
        p.y = boss_c.y + 0.010
        ears.append(_taper_bar(boss_c, p, 0.030, 0.024, 0.016, 0.014, y_axis))
    return geo.join(boss, up, lo, arm, eye, *ears)


def hub(c, face_y):
    """Wheel hub with flange and castle-nut boss (studs are on the wheel side)."""
    p = [(0.0, face_y - 0.004), (0.020, face_y - 0.004), (0.026, face_y + 0.002), (0.030, face_y + 0.002),
         (0.034, face_y), (0.080, face_y), (0.082, face_y - 0.004), (0.082, face_y - 0.012), (0.046, face_y - 0.016),
         (0.044, face_y - 0.050), (0.0, face_y - 0.050)]
    b = geo.lathe([(r, y) for r, y in p], seg=40, axis='Y')
    geo.xform(b, Matrix.Translation((c.x, 0, c.z)))
    return b


def brake_disc(c, y, hat, petals=14):
    """214 mm disc (BRP): wave-cut friction ring on a five-arm carrier."""
    r_out, r_in = spec.DISC_D / 2, 0.070
    n = petals * 12
    outer, inner = [], []
    for i in range(n):
        a = TAU * i / n
        ro = r_out - 0.0045 * (0.5 - 0.5 * math.cos(petals * a))
        outer.append((ro * math.cos(a), ro * math.sin(a)))
        inner.append((r_in * math.cos(a), r_in * math.sin(a)))
    from .wheels import _ring_solid
    ring = _ring_solid(outer, inner, -0.0022, 0.0022)
    # carrier 'hat' reaching out to the hub flange
    carrier = [geo.lathe([(0.048, -0.0035), (0.056, -0.0035), (0.056, hat - 0.003), (0.060, hat - 0.002), (0.060, hat),
                          (0.048, hat), (0.048, -0.0035)], seg=40, axis='Y')]
    for i in range(5):
        a = TAU * i / 5
        bar = geo.box((0.024, 0.006, 0.012))
        geo.xform(bar, Matrix.Rotation(-a, 4, 'Y') @ Matrix.Translation((0.063, 0, 0)))
        carrier.append(bar)
    m = Matrix.Translation((c.x, y, c.z))
    return geo.xform(ring, m), geo.xform(geo.join(*carrier), m)


def caliper(c, y_disc, angle):
    """Twin-piston floating caliper straddling the disc at `angle`."""
    parts = []
    r = 0.101
    # body (outboard half, clear of the hub flange) and piston housing (inboard)
    for (dy, w, depth, h) in ((0.010, 0.080, 0.012, 0.036), (-0.020, 0.090, 0.030, 0.040)):
        parts.append((geo.box((w, depth, h)), dy))
    out = []
    rot = Matrix.Rotation(-angle + math.pi / 2, 4, 'Y')   # local +Z → radial direction at `angle`
    for b, dy in parts:
        geo.xform(b, Matrix.Translation((c.x, y_disc + dy, c.z)) @ rot @ Matrix.Translation((0, 0, r)))
        out.append(b)
    # piston bores (two round bosses on the inboard face)
    for s in (-1, 1):
        p = geo.lathe([(0.0, 0.0), (0.017, 0.0), (0.017, 0.008), (0.0, 0.008)], seg=20, axis='Y')
        geo.xform(p, Matrix.Translation((0, -0.043, 0)))
        geo.xform(p, Matrix.Translation((c.x, y_disc, c.z)) @ rot @ Matrix.Translation((0.021 * s, 0, r)))
        out.append(p)
    # bridge over the disc edge
    br = geo.box((0.050, 0.058, 0.014))
    geo.xform(br, Matrix.Translation((c.x, y_disc - 0.002, c.z)) @ rot @ Matrix.Translation((0, 0, r + 0.030)))
    out.append(br)
    # banjo + bleed nipple
    bj = geo.lathe([(0.0, 0.0), (0.008, 0.0), (0.008, 0.016), (0.0, 0.016)], seg=12, axis='Z')
    geo.xform(bj, Matrix.Translation((c.x, y_disc - 0.026, c.z)) @ rot @ Matrix.Translation((-0.028, 0, r + 0.023)))
    out.append(bj)
    banjo = (Matrix.Translation((c.x, y_disc - 0.026, c.z)) @ rot) @ V((-0.028, 0, r + 0.040))
    pads = []
    for s in (-1, 1):
        pad = geo.box((0.062, 0.006, 0.034))
        geo.xform(pad, Matrix.Translation((c.x, y_disc + s * 0.0055, c.z)) @ rot @ Matrix.Translation((0, 0, r)))
        pads.append(pad)
    return geo.join(*out), geo.join(*pads), banjo


# ── corner assembly ───────────────────────────────────────────────────
def corner(ctx, hp, key, front):
    M = ctx['M']
    group = 'FRONT_SUSPENSION' if front else 'REAR_SUSPENSION'
    right = key[1] == 'r'
    s = -1 if right else 1
    where = ('Front' if front else 'Rear') + (' right' if right else ' left')
    c = hp['wheel']
    face_y = c.y + HUB_FACE

    def place(bm):
        return geo.mirror_y(bm) if right else bm

    def mirror_pt(p):
        return V((p.x, -p.y, p.z)) if right else V(p)

    # A-arms
    for name, pf, pr, ball, arch, mount in (
            ('upper', hp['up_f'], hp['up_r'], hp['ubj'], hp['arch_up'], None),
            ('lower', hp['lo_f'], hp['lo_r'], hp['lbj'], hp['arch_lo'], hp['shock_lo'])):
        cen = mirror_pt((pf + pr + ball) / 3)
        comp = geo.component(ctx, f'arm_{name}_{key}', group, cen,
                             label=f'{where} {name} A-arm', explode=(0, s * 0.16, 0.05 if name == 'upper' else -0.04),
                             delay=0.08, layer='approach')
        arm, sleeves = a_arm(pf, pr, ball, arch, shock_mount=mount)
        o = geo.obj(f'arm_{name}_{key}', place(arm), M['powder_black'], comp, sharp=40, uv=0.1)
        geo.weighted_normals(o)
        geo.obj(f'arm_{name}_{key}_bushings', place(sleeves), M['rubber_hose'], comp, sharp=40, uv=0.05)

    # knuckle + hub + ball joints
    comp = geo.component(ctx, f'knuckle_{key}', group, mirror_pt(V((c.x, hp['ubj'].y, c.z))),
                         label=f'{where} knuckle & hub', explode=(0, s * 0.34, 0.0), delay=0.1, layer='approach')
    o = geo.obj(f'knuckle_{key}', place(knuckle(hp, c)), M['alu_cast'], comp, sharp=38, uv=0.08)
    geo.bevel(o, 0.002, 1, 40)
    geo.weighted_normals(o)
    geo.obj(f'hub_{key}', place(hub(c, face_y)), M['steel_dark'], comp, sharp=40, uv=0.05)
    hs, bs = [], []
    for ball, ax in ((hp['ubj'], (0, 0, -1)), (hp['lbj'], (0, 0, 1))):
        h, b = ball_joint(ball, ax)
        hs.append(h)
        bs.append(b)
    geo.obj(f'ball_joints_{key}', place(geo.join(*hs)), M['steel_dark'], comp, sharp=40, uv=0.05)
    geo.obj(f'ball_joint_boots_{key}', place(geo.join(*bs)), M['rubber_hose'], comp, sharp=50, uv=0.05)

    # brake
    y_disc = face_y - 0.026
    comp = geo.component(ctx, f'brake_{key}', group, mirror_pt(V((c.x, y_disc, c.z))),
                         label=f'{where} brake · 214 mm disc', explode=(0, s * 0.47, 0.0), delay=0.12, layer='approach')
    ring, carrier = brake_disc(c, y_disc, (face_y - 0.012) - y_disc)
    geo.obj(f'brake_disc_{key}', place(ring), M['steel_brushed'], comp, sharp=40, uv=0.08)
    geo.obj(f'brake_disc_carrier_{key}', place(carrier), M['steel_dark'], comp, sharp=40, uv=0.05)
    body, pads, banjo = caliper(c, y_disc, hp['caliper_angle'])
    o = geo.obj(f'caliper_{key}', place(body), M['caliper'], comp, sharp=40, uv=0.05)
    geo.bevel(o, 0.003, 2, 40)
    geo.weighted_normals(o)
    geo.obj(f'brake_pads_{key}', place(pads), M['steel_dark'], comp, sharp=40, uv=0.05)
    # The hose leaves the banjo heading inboard below the rim barrel's inner
    # radius, opens out in the rim's inboard lip (front) or wraps forward round
    # the rear spring inside it (rear), then climbs inboard of the tyre to a
    # clip on the upper frame rail. Offsets are wheel-relative (dx, y, dz).
    wy = hp['wheel'].y

    def w(dx, y, dz):
        return V((c.x + dx, y, c.z + dz))
    if front:
        path = [banjo, V((banjo.x, wy - 0.082, banjo.z)), w(0.089, wy - 0.096, 0.117), w(0.074, wy - 0.119, 0.147),
                V((0.700, 0.320, 0.560)), V((0.620, 0.250, 0.700)), V((0.560, 0.224, 0.786))]
    else:
        path = [banjo, V((banjo.x, wy - 0.086, banjo.z)), w(-0.114, wy - 0.094, 0.097), w(-0.070, wy - 0.098, 0.142),
                w(-0.015, wy - 0.100, 0.157), w(0.051, wy - 0.128, 0.187), V((-0.600, 0.300, 0.600)),
                V((-0.640, 0.250, 0.720)), V((-0.620, 0.215, 0.842))]
    geo.obj(f'brake_hose_{key}', place(geo.tube(geo.catmull(path, 8), 0.0045, 10)), M['rubber_hose'], comp, sharp=60, uv=0.05)

    # shock
    lo, up = hp['shock_lo'], hp['shock_up']
    comp = geo.component(ctx, f'shock_{key}', group, mirror_pt(lo.lerp(up, 0.5)),
                         label=f'{where} FOX 1.5 PODIUM QS3 shock', explode=(0, s * 0.22, 0.20), delay=0.1,
                         layer='approach', focus=None)
    body, knob, shaft, seats, spring = coilover(lo, up, front)
    geo.obj(f'shock_{key}_body', place(body), M['fox_body'], comp, sharp=40, uv=0.05)
    geo.obj(f'shock_{key}_adjuster', place(knob), M['alu_black'], comp, sharp=40, uv=0.05)
    geo.obj(f'shock_{key}_shaft', place(shaft), M['steel_chrome'], comp, sharp=40, uv=0.05)
    geo.obj(f'shock_{key}_seats', place(seats), M['alu_black'], comp, sharp=40, uv=0.05)
    geo.obj(f'shock_{key}_spring', place(spring), M['fox_spring'], comp, sharp=None, uv=0.05)

    if not front:
        # toe link (rear): frame bracket → knuckle arm
        comp = geo.component(ctx, f'toe_link_{key}', group, mirror_pt(V((hp['steer'].x, 0.28, hp['steer'].z))),
                             label=f'{where} toe link', explode=(0, s * 0.14, -0.05), delay=0.08, layer='approach')
        inner = V((hp['steer'].x + 0.02, 0.165, 0.300))
        rod = geo.join(geo.tube([inner, hp['steer']], 0.0085, 12),
                       rod_end(inner, (0, 0, 1)), rod_end(hp['steer'] + V((0, -0.022, 0)), (0, 0, 1)),
                       geo.hexagon(0.019, 0.016, axis='Y', center=inner.lerp(hp['steer'], 0.3)))
        geo.obj(f'toe_link_{key}', place(rod), M['steel_dark'], comp, sharp=40, uv=0.05)


def sway_bar(ctx):
    M = ctx['M']
    comp = geo.component(ctx, 'sway_bar', 'FRONT_SUSPENSION', V((0.79, 0, 0.43)),
                         label='Front sway bar', explode=(0.20, 0, -0.08), delay=0.06, layer='approach')
    lo_f = FRONT['lo_f']
    lbj = FRONT['lbj']
    # link pick-up on the lower arm's front leg
    t = 0.55
    pick = lo_f.lerp(lbj, t) + V((0, 0, FRONT['arch_lo'] * 0.9))
    pts = [V((pick.x - 0.005, -pick.y, pick.z + 0.13)), V((0.866, -0.26, pick.z + 0.13)), V((0.866, 0.26, pick.z + 0.13)),
           V((pick.x - 0.005, pick.y, pick.z + 0.13))]
    bar = geo.tube(geo.fillet(pts, 0.05, 6), 0.0095, 14)
    hw = []
    for s in (1, -1):
        p = V((pick.x - 0.005, s * pick.y, pick.z))
        link = geo.tube([p, p + V((0, 0, 0.13))], 0.006, 10)
        hw += [link, rod_end(p, (0, 1, 0), 0.011), rod_end(p + V((0, 0, 0.13)), (0, 1, 0), 0.011)]
        hw.append(bushing(V((0.866, s * 0.125, pick.z + 0.13)), (0, 1, 0), 0.016, 0.030, 0.0095))
    geo.obj('sway_bar', bar, M['powder_black'], comp, sharp=50, uv=0.08)
    geo.obj('sway_bar_links', geo.join(*hw), M['steel_dark'], comp, sharp=40, uv=0.05)


def build(ctx):
    for key, hp, front in (('fl', FRONT, True), ('fr', FRONT, True), ('rl', REAR, False), ('rr', REAR, False)):
        corner(ctx, hp, key, front)
    sway_bar(ctx)

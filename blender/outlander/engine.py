"""Engine: representative Rotax 999 cc V-twin (DOHC, liquid-cooled).

BRP publishes the type (V-twin, DOHC, 999 cc, liquid-cooled, 101 hp) but
not bore, stroke, V-angle, rod length or the casting shapes. Everything
here is a mechanically coherent representation built around those
published facts: 2 x 499.5 cc (91.5 x 76 mm), 80 deg V, one shared crank
pin, fore/aft cylinders, DOHC heads with four valves per cylinder.
It is NOT factory geometry and must not be presented as such.

Local cylinder frame: origin at the crank centre, +Z along the bore axis,
+Y = vehicle Y. Front cylinder = rotation +40 deg about Y, rear = -40 deg.
"""
import math
from mathutils import Matrix, Vector
from . import geo, spec
from .geo import V, TAU

C0 = V(spec.CRANK)
R_THROW = spec.STROKE / 2
ROD = spec.CONROD
BORE_R = spec.BORE / 2
DECK = 0.204                 # crank centre → cylinder deck
HEAD_TOP = 0.262             # head casting top (cam saddles above)
CAM_Z = 0.288
INTAKE_UP = 0.022             # intake port centre above the deck
INTAKE_DZ = 0.25              # intake port axis: outward 1, up 0.25 (cylinder frame)
COVER_TOP = 0.330
HALF_V = math.radians(spec.V_ANGLE / 2)
PHI = math.radians(spec.CRANK_ANGLE)
CASE_W = 0.105               # crankcase half-width
CASE_DECK = 0.1010           # crank centre → cylinder base face (just above the crankcase deck)

CYL = {
    'front': dict(angle=+HALF_V, y=-spec.CYL_OFFSET, outer=+1, chain=-0.070, exh_dz=-0.25, exh_up=0.030),
    'rear': dict(angle=-HALF_V, y=+spec.CYL_OFFSET, outer=-1, chain=+0.070, exh_dz=+0.45, exh_up=0.024),
}


def cyl_matrix(name):
    c = CYL[name]
    return Matrix.Translation(C0) @ Matrix.Rotation(c['angle'], 4, 'Y')


def crank_pin():
    return C0 + V((R_THROW * math.sin(PHI), 0, R_THROW * math.cos(PHI)))


def pin_distance(name):
    """Crank centre → wrist pin along the bore axis for the current crank pose."""
    alpha = PHI - CYL[name]['angle']
    return R_THROW * math.cos(alpha) + math.sqrt(ROD ** 2 - (R_THROW * math.sin(alpha)) ** 2)


# ── crankcase ─────────────────────────────────────────────────────────
CASE_OUTLINE = [
    (0.110, 0.038), (0.128, 0.010), (0.130, -0.040), (0.105, -0.090), (0.040, -0.115),
    (-0.230, -0.115), (-0.315, -0.095), (-0.352, -0.050), (-0.352, 0.015), (-0.315, 0.060),
    (-0.240, 0.075), (-0.170, 0.058), (-0.128, 0.024), (-0.018, 0.116), (0.000, 0.098), (0.018, 0.116),
]


def _case_profile_bm(side):
    """Build the half directly: outline in XZ, extruded from y=0 to y=side*W."""
    import bmesh
    poly = geo.round_poly(CASE_OUTLINE, 0.018, 4)
    bm = bmesh.new()
    a = [bm.verts.new((C0.x + x, 0.0, C0.z + z)) for x, z in poly]
    b = [bm.verts.new((C0.x + x, side * CASE_W, C0.z + z)) for x, z in poly]
    n = len(poly)
    for i in range(n):
        j = (i + 1) % n
        bm.faces.new((a[i], a[j], b[j], b[i]))
    bm.faces.new(b)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
    return bm


def chain_slot(name, z0, z1, half_x=0.066, width=0.0172):
    """Cutter for the cam-chain tunnel of one cylinder (cylinder frame z0..z1)."""
    c = CYL[name]
    b = geo.box((2 * half_x, width, z1 - z0), center=(0, c['chain'], (z0 + z1) / 2))
    return geo.xform(b, cyl_matrix(name))


def case_openings(side):
    """Cutters for the holes in a crankcase half: main journal, gearbox input
    shaft (CVT side only) and the two cylinder mouths."""
    cut = [geo.cylinder(0.0225, 0.060, seg=40, axis='Y', center=(C0.x, side * CASE_W, C0.z))]
    if side > 0:
        g = spec.GEARBOX_IN
        cut.append(geo.cylinder(0.0168, 0.060, seg=28, axis='Y', center=(g[0], CASE_W, g[2])))
    for name in ('front', 'rear'):
        c = CYL[name]
        m = geo.cylinder(BORE_R + 0.0015, 0.110, seg=48, axis='Z', center=(0, c['y'], 0.105))
        cut.append(geo.xform(m, cyl_matrix(name)))
        cut.append(chain_slot(name, 0.060, 0.125, half_x=0.050))
    return geo.join(*cut)


def case_details(side):
    """Bolt bosses round the parting flange, ribs and main-bearing boss."""
    parts = []
    poly = geo.round_poly(CASE_OUTLINE, 0.018, 4)
    ring = geo.resample_loop(poly, 22)
    for (x, z) in ring:
        if z > 0.015 and -0.185 < x < 0.135:
            continue
        p = C0 + V((x, 0, z))
        q = p + (p - (C0 + V((-0.11, 0, -0.01)))).normalized() * 0.006
        boss = geo.cylinder(0.0075, 0.016, seg=12, axis='Y', center=(q.x, side * 0.012, q.z))
        parts.append(boss)
    # main-bearing boss on the outer face
    bt = 0.014 if side < 0 else 0.0065
    parts.append(geo.lathe([(0.0225, 0.0), (0.050, 0.0), (0.054, 0.004), (0.054, bt), (0.0225, bt), (0.0225, 0.0)], seg=40, axis='Y'))
    geo.xform(parts[-1], Matrix.Translation((C0.x, side * (CASE_W - 0.002), C0.z)) @ (Matrix.Scale(-1, 4, (0, 1, 0)) if side < 0 else Matrix()))
    return geo.join(*parts)


# ── cylinders, heads, valve train ────────────────────────────────────
def _rrect(w, d, r, n=48):
    return geo.resample_loop(geo.rounded_rect_profile(w, d, r, 4), n)


def cylinder_block(name):
    c = CYL[name]
    n = 64
    # outline widened 12 mm on the cam-chain side so the chain tunnel is enclosed
    ty = math.copysign(0.006, c['chain'] - c['y'])
    outer = [(x, y + c['y'] + ty) for x, y in _rrect(0.124, 0.130, 0.022, n)]
    inner = [(BORE_R * math.cos(TAU * i / n + math.pi / 4), c['y'] + BORE_R * math.sin(TAU * i / n + math.pi / 4)) for i in range(n)]
    # rotate inner start to align with the rounded-rect start (both CCW from +x)
    ang0 = math.atan2(outer[0][1] - c['y'], outer[0][0])
    inner = [(BORE_R * math.cos(ang0 + TAU * i / n), c['y'] + BORE_R * math.sin(ang0 + TAU * i / n)) for i in range(n)]
    inner_x = [(c['y'] * 0 + x * (BORE_R + 0.0006) / BORE_R, c['y'] + (y - c['y']) * (BORE_R + 0.0006) / BORE_R) for x, y in inner]
    body = geo.ring_prism(outer, inner, CASE_DECK + 0.002, DECK - 0.001)
    base = geo.ring_prism([(x * 1.12, (y - c['y']) * 1.12 + c['y']) for x, y in outer], inner_x, CASE_DECK, CASE_DECK + 0.012)
    # liner spigot into the crankcase mouth
    lo = [((BORE_R + 0.0010) * math.cos(ang0 + TAU * i / n), c['y'] + (BORE_R + 0.0010) * math.sin(ang0 + TAU * i / n)) for i in range(n)]
    li = [((BORE_R + 0.0002) * math.cos(ang0 + TAU * i / n), c['y'] + (BORE_R + 0.0002) * math.sin(ang0 + TAU * i / n)) for i in range(n)]
    liner = geo.ring_prism(lo, li, CASE_DECK - 0.014, CASE_DECK + 0.003)
    deck = geo.ring_prism([(x * 1.06, (y - c['y']) * 1.06 + c['y']) for x, y in outer], inner_x, DECK - 0.008, DECK)
    # coolant outlet boss on the outer face
    boss = geo.cylinder(0.014, 0.030, seg=16, axis='X', center=(c['outer'] * 0.070, c['y'] - 0.030, DECK - 0.040))
    bm = geo.join(body, base, deck, boss, liner)
    return geo.xform(bm, cyl_matrix(name))


def head(name):
    c = CYL[name]
    o = c['outer']
    body = geo.prism(_rrect(0.136, 0.150, 0.020), HEAD_TOP - DECK - 0.0017, Matrix.Translation((0, c['y'], DECK + 0.0017)))
    gasket = geo.prism(_rrect(0.128, 0.122, 0.020), 0.0020, Matrix.Translation((0, c['y'], DECK + 0.0002)))
    # exhaust port (outer side, angled down) and intake port (V side, angled up)
    ex = geo.lathe([(0.0, 0.0), (0.024, 0.0), (0.024, 0.040), (0.030, 0.040), (0.030, 0.050), (0.0, 0.050)], seg=24)
    geo.orient(ex, V((o * 0.050, c['y'], DECK + c['exh_up'])), V((o * 1.0, 0, c['exh_dz'])))
    it = geo.lathe([(0.0, 0.0), (0.022, 0.0), (0.022, 0.030), (0.029, 0.030), (0.029, 0.038), (0.0, 0.038)], seg=24)
    geo.orient(it, V((-o * 0.050, c['y'], DECK + INTAKE_UP)), V((-o * 1.0, 0, INTAKE_DZ)))
    # cam saddles (bearing towers) under each camshaft journal
    saddles = []
    for cx in (-0.024, 0.024):
        for cy in (-0.040, 0.0, 0.040):
            saddles.append(geo.box((0.026, 0.012, 0.014), center=(cx, c['y'] + cy, HEAD_TOP + 0.007)))
    # spark-plug tower
    tower = geo.cylinder(0.010, 0.018, seg=16, axis='Z', center=(0, c['y'], HEAD_TOP + 0.003))
    bm = geo.join(body, gasket, ex, it, *saddles, tower)
    return geo.xform(bm, cyl_matrix(name))


def cam_lobe(width, base_r=0.0165, lift=0.0085, n=40):
    pts = []
    for i in range(n):
        a = TAU * i / n
        d = math.cos(a)
        r = base_r + (lift * (d - 0.35) / 0.65 if d > 0.35 else 0.0)
        pts.append((r * math.cos(a), r * math.sin(a)))
    return pts


def camshafts(name):
    c = CYL[name]
    parts = []
    sprockets = []
    for k, cx in enumerate((-0.024, 0.024)):
        shaft = geo.cylinder(0.011, 0.132, seg=20, axis='Y', center=(cx, c['y'], CAM_Z))
        parts.append(shaft)
        for ly, ph in ((-0.020, 0.3), (0.020, 0.3)):
            lobe = geo.prism(cam_lobe(0.012), 0.013, center=True)
            geo.xform(lobe, Matrix.Translation((cx, c['y'] + ly, CAM_Z)) @ Matrix.Rotation(-math.pi / 2, 4, 'X') @ Matrix.Rotation(ph + k * 1.2, 4, 'Z'))
            parts.append(lobe)
        sprockets.append(geo.gear(0.026, 0.030, 28, 0.008, bore=0.008, axis='Y', center=(cx, c['chain'], CAM_Z)))
    m = cyl_matrix(name)
    return geo.xform(geo.join(*parts), m), geo.xform(geo.join(*sprockets), m)


def valve_cover(name):
    c = CYL[name]
    poly = _rrect(0.132, 0.150, 0.024, 48)
    shell = geo.open_prism(poly, COVER_TOP - HEAD_TOP, open_end='start')
    geo.xform(shell, Matrix.Translation((0, c['y'], HEAD_TOP + 0.0003)))
    m = cyl_matrix(name)
    return geo.xform(shell, m)


def valve_cover_details(name):
    c = CYL[name]
    parts = []
    for sx in (-1, 1):
        for sy in (-1, 1):
            parts.append(geo.cylinder(0.0065, 0.006, seg=12, axis='Z', center=(sx * 0.050, c['y'] + sy * 0.060, COVER_TOP + 0.002)))
    # ignition coil on the plug
    coil = geo.lathe([(0.0, 0.0), (0.017, 0.0), (0.017, 0.030), (0.022, 0.034), (0.022, 0.050), (0.0, 0.050)], seg=20)
    geo.xform(coil, Matrix.Translation((0, c['y'], COVER_TOP - 0.004)))
    parts.append(coil)
    for i in range(4):
        rib = geo.box((0.006, 0.120, 0.004), center=(-0.036 + i * 0.024, c['y'], COVER_TOP + 0.001))
        parts.append(rib)
    return geo.xform(geo.join(*parts), cyl_matrix(name))


# ── rotating assembly ─────────────────────────────────────────────────
def piston(name):
    c = CYL[name]
    s = pin_distance(name)
    crown = s + 0.030
    r = BORE_R - 0.0003
    prof = [(0.0, crown + 0.003), (0.030, crown + 0.002), (r - 0.002, crown), (r, crown - 0.002),
            (r, crown - 0.0060), (r - 0.0015, crown - 0.0060), (r - 0.0015, crown - 0.0080), (r, crown - 0.0080),
            (r, crown - 0.0110), (r - 0.0015, crown - 0.0110), (r - 0.0015, crown - 0.0130), (r, crown - 0.0130),
            (r, crown - 0.0160), (r - 0.0015, crown - 0.0160), (r - 0.0015, crown - 0.0185), (r, crown - 0.0185),
            (r, crown - 0.052), (r - 0.003, crown - 0.055), (r - 0.006, crown - 0.055), (r - 0.006, crown - 0.012),
            (0.0, crown - 0.012)]
    body = geo.lathe(prof, seg=48)
    geo.xform(body, Matrix.Translation((0, c['y'], 0)))
    pin = geo.cylinder(0.0105, 2 * r - 0.006, seg=20, axis='Y', center=(0, c['y'], s))
    return geo.xform(body, cyl_matrix(name)), geo.xform(pin, cyl_matrix(name))


def conrod(name):
    c = CYL[name]
    pin_w = C0 + cyl_matrix(name).to_3x3() @ V((0, 0, pin_distance(name)))
    pin_w.y = c['y']
    cp = crank_pin()
    cp.y = c['y']
    t = 0.019
    big = geo.lathe([(0.0195, -t / 2), (0.031, -t / 2), (0.031, t / 2), (0.0195, t / 2), (0.0195, -t / 2)], seg=32, axis='Y')
    geo.xform(big, Matrix.Translation(cp))
    small = geo.lathe([(0.0106, -t / 2 + 0.001), (0.0175, -t / 2 + 0.001), (0.0175, t / 2 - 0.001), (0.0106, t / 2 - 0.001),
                       (0.0106, -t / 2 + 0.001)], seg=24, axis='Y')
    geo.xform(small, Matrix.Translation(pin_w))
    d = (pin_w - cp).normalized()
    n = V((0, 1, 0))
    b = d.cross(n).normalized()
    secs = []
    for p, w in ((cp + d * 0.026, 0.030), (cp + d * 0.070, 0.022), (pin_w - d * 0.015, 0.018)):
        secs.append([p + b * x + n * y for x, y in geo.rounded_rect_profile(w, t * 0.8, 0.003, 2)])
    shank = geo.loft(secs, closed=True, cap_start=True, cap_end=True)
    bolts = []
    for sx in (-1, 1):
        q = cp + b * (sx * 0.026) - d * 0.012
        bolts.append(geo.cylinder(0.0045, 0.012, seg=10, axis='Z', center=(0, 0, 0)))
        geo.orient(bolts[-1], q, -d)
    return geo.join(big, small, shank), geo.join(*bolts)


def crankshaft():
    cp = crank_pin()
    parts = []
    # main journals and ends (magneto side −Y, CVT side +Y)
    parts.append(geo.lathe([(0.0, -0.150), (0.016, -0.150), (0.020, -0.120), (0.022, -0.118), (0.022, -0.048), (0.0, -0.048)], seg=32, axis='Y'))
    parts.append(geo.lathe([(0.0, 0.048), (0.022, 0.048), (0.022, 0.118), (0.019, 0.125), (0.017, 0.240), (0.0, 0.240)], seg=32, axis='Y'))
    for p in parts:
        geo.xform(p, Matrix.Translation((C0.x, 0, C0.z)))
    # webs with counterweights
    anti = PHI + math.pi
    pin_rel = (cp.x - C0.x, cp.z - C0.z)
    web_pts = []
    for i in range(41):
        a = anti - math.radians(78) + math.radians(156) * i / 40
        web_pts.append((0.074 * math.sin(a), 0.074 * math.cos(a)))
    for i in range(24):
        a = TAU * i / 24
        web_pts.append((pin_rel[0] + 0.031 * math.cos(a), pin_rel[1] + 0.031 * math.sin(a)))
    hull = geo.round_poly(geo.hull2d(web_pts), 0.006, 3)
    for y in (-0.040, 0.040):
        w = geo.prism([(x, z) for x, z in hull], 0.016, center=True)
        geo.xform(w, Matrix.Translation((C0.x, y, C0.z)) @ Matrix.Rotation(math.pi / 2, 4, 'X'))
        parts.append(w)
    parts.append(geo.cylinder(0.0193, 0.066, seg=28, axis='Y', center=(cp.x, 0, cp.z)))
    # timing sprockets (one per cam chain) and magneto rotor
    for name in ('front', 'rear'):
        parts.append(geo.gear(0.019, 0.023, 18, 0.008, axis='Y', center=(C0.x, CYL[name]['chain'], C0.z)))
    rotor = geo.lathe([(0.0205, -0.148), (0.070, -0.148), (0.075, -0.143), (0.075, -0.124), (0.060, -0.120), (0.0205, -0.120), (0.0205, -0.148)], seg=48, axis='Y')
    geo.xform(rotor, Matrix.Translation((C0.x, 0, C0.z)))
    return geo.join(*parts), rotor


def timing_chains():
    """Chain loops (crank sprocket → both cam sprockets of each head), right side."""
    out = []
    for name in ('front', 'rear'):
        m = cyl_matrix(name)
        cams = [m @ V((cx, 0, CAM_Z)) for cx in (-0.024, 0.024)]
        y = CYL[name]['chain']
        crank = V((C0.x, y, C0.z))
        mid = (cams[0] + cams[1]) / 2
        d = (mid - crank).normalized()
        side = V((0, 1, 0)).cross(d).normalized()
        pts = [crank + side * 0.024, cams[0] + side * 0.030 if (cams[0] - mid).dot(side) > 0 else cams[1] + side * 0.030,
               mid + d * 0.026, (cams[1] if (cams[0] - mid).dot(side) > 0 else cams[0]) - side * 0.030, crank - side * 0.024,
               crank - d * 0.024]
        pts = [V((p.x, y, p.z)) for p in pts]
        loop = geo.catmull(pts, 8, closed=True)
        prof = geo.rounded_rect_profile(0.004, 0.009, 0.0015, 1)
        out.append(geo.sweep(loop, prof, closed=True, up=(0, 1, 0)))
    return geo.join(*out)


def stator_cover():
    p = [(0.0, -0.162), (0.055, -0.162), (0.078, -0.156), (0.088, -0.142), (0.090, -0.120), (0.092, -0.108),
         (0.086, -0.108), (0.084, -0.125), (0.080, -0.145), (0.068, -0.154), (0.0, -0.156)]
    b = geo.lathe(p, seg=48, axis='Y')
    geo.xform(b, Matrix.Translation((C0.x, 0, C0.z)))
    bolts = []
    for i in range(8):
        a = TAU * i / 8
        bolts.append(geo.cylinder(0.006, 0.008, seg=10, axis='Y', center=(C0.x + 0.082 * math.cos(a), -0.164, C0.z + 0.082 * math.sin(a))))
    return b, geo.join(*bolts)


def intake():
    """Shared throttle body in the V feeding both intake ports, duct to airbox."""
    parts = []
    tb = C0 + V((-0.010, 0.0, 0.330))
    for name in ('front', 'rear'):
        c = CYL[name]
        m = cyl_matrix(name)
        port = m @ V((-c['outer'] * 0.050, c['y'], DECK + INTAKE_UP))
        port_dir = (m.to_3x3() @ V((-c['outer'] * 1.0, 0, INTAKE_DZ))).normalized()
        start = port + port_dir * 0.036
        pts = [start, start + port_dir * 0.03, tb + V((0, 0, -0.035))]
        parts.append(geo.tube(geo.catmull(pts, 8), 0.022, 20))
    plenum = geo.lathe([(0.0, -0.035), (0.034, -0.035), (0.036, 0.0), (0.030, 0.030), (0.0, 0.030)], seg=24)
    geo.xform(plenum, Matrix.Translation(tb))
    # throttle body points back toward the airbox under the seat (kept below the seat base)
    body = geo.lathe([(0.0, 0.0), (0.030, 0.0), (0.030, 0.070), (0.034, 0.070), (0.034, 0.080), (0.0, 0.080)], seg=24)
    geo.orient(body, tb + V((-0.030, 0, 0.010)), V((-1.0, 0, 0.12)))
    return geo.join(*parts, plenum), body, tb


AIRBOX = dict(x0=-0.675, x1=-0.445, hw=0.125, z0=0.700, z1=0.885)


def airbox():
    """Representative airbox under the seat with the boot to the throttle body."""
    a = AIRBOX
    secs = []
    n = 12
    for i in range(n + 1):
        x = a['x0'] + (a['x1'] - a['x0']) * i / n
        t = abs(2 * i / n - 1)
        sc = 1.0 - 0.35 * max(0.0, t - 0.86) / 0.14
        hw, z0, z1 = a['hw'] * sc, a['z0'] + (1 - sc) * 0.05, a['z1'] - (1 - sc) * 0.03
        prof = [(-hw, z0 + 0.02), (-hw + 0.02, z0), (hw - 0.02, z0), (hw, z0 + 0.02), (hw, z1 - 0.025), (hw - 0.025, z1),
                (-hw + 0.025, z1), (-hw, z1 - 0.025)]
        secs.append([V((x, y, z)) for y, z in prof])
    box = geo.loft(secs, closed=True, cap_start=True, cap_end=True)
    band = geo.box((a['x1'] - a['x0'] - 0.030, 2 * a['hw'] + 0.006, 0.010), center=((a['x0'] + a['x1']) / 2, 0, a['z1'] - 0.045))
    tb_in = C0 + V((-0.010, 0.0, 0.330)) + V((-0.030, 0, 0.010)) + V((-1.0, 0, 0.12)).normalized() * 0.072
    boot = geo.catmull([tb_in, tb_in + V((-0.06, 0, -0.002)), V((-0.300, 0.0, 0.840)), V((a['x1'] - 0.012, 0.0, 0.797))], 8)
    hose = geo.tube(boot, 0.036, 24)
    clamps = []
    for p, d in ((boot[2], (boot[3] - boot[1]).normalized()), (boot[-3], (boot[-1] - boot[-5]).normalized())):
        c = geo.lathe([(0.0365, -0.006), (0.0395, -0.006), (0.0395, 0.006), (0.0365, 0.006), (0.0365, -0.006)], seg=24)
        geo.orient(c, p, d)
        clamps.append(c)
    tabs = [geo.box((0.030, 0.034, 0.024), center=(-0.440, s * 0.139, 0.750)) for s in (1, -1)]
    return box, band, hose, geo.join(*clamps), geo.join(*tabs)


def oil_filter():
    b = geo.lathe([(0.0, 0.0), (0.034, 0.0), (0.038, 0.006), (0.038, 0.070), (0.033, 0.078), (0.0, 0.078)], seg=32)
    geo.orient(b, C0 + V((0.122, -0.062, -0.060)), V((1, 0, -0.3)))
    return b


def starter():
    # low on the front of the crankcase, left of the output shaft (representative position)
    b = geo.lathe([(0.0, -0.058), (0.026, -0.058), (0.030, -0.050), (0.030, 0.045), (0.024, 0.055), (0.0, 0.055)], seg=24, axis='Y')
    geo.xform(b, Matrix.Translation(C0 + V((0.100, 0.040, -0.080))))
    return b


def water_pump():
    """Pump spigot on the crankcase front and thermostat housing in the V."""
    sp = geo.lathe([(0.0, 0.0), (0.020, 0.0), (0.020, 0.010), (0.014, 0.012), (0.014, 0.040), (0.0, 0.040)], seg=20, axis='X')
    geo.xform(sp, Matrix.Translation(C0 + V((0.128, 0.060, -0.025))))
    th = geo.box((0.050, 0.040, 0.036), center=C0 + V((0.0, -0.075, 0.245)))
    nip = geo.lathe([(0.0, 0.0), (0.013, 0.0), (0.013, 0.030), (0.0, 0.030)], seg=16, axis='X')
    geo.xform(nip, Matrix.Translation(C0 + V((0.020, -0.080, 0.245))))
    return geo.join(sp, th, nip)


# ── assembly ──────────────────────────────────────────────────────────
def build(ctx):
    M = ctx['M']

    def comp(cid, loc, label, explode, delay=0.2, group='ENGINE'):
        return geo.component(ctx, cid, group, loc, label=label, explode=explode, delay=delay, layer='engine')

    # crankcase halves
    for side, cid, lab in ((1, 'crankcase_left', 'Crankcase · left half'), (-1, 'crankcase_right', 'Crankcase · right half')):
        k = comp(cid, C0 + V((0, side * CASE_W / 2, 0)), lab, (0, side * 0.30, 0), 0.32)
        o = geo.obj(cid, _case_profile_bm(side), M['alu_cast'], k, sharp=40, uv=0.08)
        geo.solidify(o, 0.006, offset=-1.0)
        geo.cut(o, case_openings(side))
        geo.bevel(o, 0.004, 2, 40, harden=False)
        geo.weighted_normals(o)
        d = geo.obj(cid + '_bosses', case_details(side), M['alu_cast'], k, sharp=40, uv=0.05)
        geo.bevel(d, 0.0015, 1, 40)

    k = comp('stator_cover', C0 + V((0, -0.135, 0)), 'Magneto cover', (0, -0.52, 0), 0.30)
    cov, bolts = stator_cover()
    o = geo.obj('stator_cover', cov, M['alu_black'], k, sharp=40, uv=0.06)
    geo.weighted_normals(o)
    geo.obj('stator_cover_bolts', bolts, M['steel_dark'], k, sharp=40, uv=0.05)

    k = comp('crankshaft', C0, 'Crankshaft · single shared pin', (0, 0, -0.10), 0.36)
    crank, rotor = crankshaft()
    o = geo.obj('crankshaft', crank, M['steel_brushed'], k, sharp=35, uv=0.05)
    geo.bevel(o, 0.0015, 1, 40)
    geo.weighted_normals(o)
    geo.obj('magneto_rotor', rotor, M['steel_dark'], k, sharp=40, uv=0.05)

    k = comp('timing_chains', C0 + V((0, 0, 0.15)), 'Cam timing chains', (0, 0, 0.30), 0.40)
    geo.obj('timing_chains', timing_chains(), M['steel_dark'], k, sharp=60, uv=0.03)

    for name in ('front', 'rear'):
        sgn = 1 if name == 'front' else -1
        m = cyl_matrix(name)
        axis = m.to_3x3() @ V((0, 0, 1))
        y = CYL[name]['y']
        lab = name.capitalize()

        k = comp(f'cylinder_{name}', m @ V((0, y, 0.15)), f'{lab} cylinder · Ø91.5 mm bore (representative)', axis * 0.22, 0.30)
        o = geo.obj(f'cylinder_{name}', cylinder_block(name), M['alu_cast'], k, sharp=40, uv=0.06)
        geo.cut(o, chain_slot(name, CASE_DECK - 0.02, DECK + 0.02))
        geo.bevel(o, 0.002, 1, 40)
        geo.weighted_normals(o)

        k = comp(f'head_{name}', m @ V((0, y, 0.235)), f'{lab} cylinder head · DOHC', axis * 0.36, 0.26)
        o = geo.obj(f'head_{name}', head(name), M['alu_cast'], k, sharp=40, uv=0.06)
        geo.cut(o, chain_slot(name, DECK - 0.0137, HEAD_TOP + 0.0313, half_x=0.0643))
        geo.bevel(o, 0.002, 1, 40)
        geo.weighted_normals(o)

        k = comp(f'camshafts_{name}', m @ V((0, y, CAM_Z)), f'{lab} camshafts · intake & exhaust', axis * 0.46 + V((0, 0.02, 0)), 0.22)
        cams, spr = camshafts(name)
        o = geo.obj(f'camshafts_{name}', cams, M['steel_brushed'], k, sharp=40, uv=0.03)
        geo.weighted_normals(o)
        geo.obj(f'cam_sprockets_{name}', spr, M['steel_dark'], k, sharp=40, uv=0.03)

        k = comp(f'valve_cover_{name}', m @ V((0, y, (HEAD_TOP + COVER_TOP) / 2)), f'{lab} valve cover', axis * 0.56, 0.18)
        o = geo.obj(f'valve_cover_{name}', valve_cover(name), M['alu_black'], k, sharp=40, uv=0.06)
        geo.solidify(o, 0.004, offset=-1.0)
        geo.bevel(o, 0.003, 2, 40, harden=False)
        geo.weighted_normals(o)
        geo.obj(f'valve_cover_{name}_hardware', valve_cover_details(name), M['plastic_black'], k, sharp=40, uv=0.03)

        k = comp(f'piston_{name}', m @ V((0, y, pin_distance(name) + 0.01)), f'{lab} piston', axis * 0.30 + V((0, sgn * 0.0, 0)), 0.34)
        body, pin = piston(name)
        o = geo.obj(f'piston_{name}', body, M['alu_machined'], k, sharp=40, uv=0.03)
        geo.weighted_normals(o)
        geo.obj(f'wrist_pin_{name}', pin, M['steel_chrome'], k, sharp=40, uv=0.03)

        k = comp(f'conrod_{name}', (crank_pin() + m @ V((0, y, pin_distance(name)))) / 2, f'{lab} connecting rod', axis * 0.18, 0.36)
        rod, bolts = conrod(name)
        o = geo.obj(f'conrod_{name}', rod, M['steel_brushed'], k, sharp=40, uv=0.03)
        geo.bevel(o, 0.001, 1, 40)
        geo.obj(f'conrod_{name}_bolts', bolts, M['steel_dark'], k, sharp=40, uv=0.03)

    tb_parts, tb_body, tb = intake()
    k = comp('intake', tb, 'Intake · iTC throttle body (EFI)', (0, 0, 0.42), 0.16)
    o = geo.obj('intake_runners', tb_parts, M['plastic_black'], k, sharp=45, uv=0.06)
    geo.obj('throttle_body', tb_body, M['alu_cast'], k, sharp=40, uv=0.05)

    box, band, hose, clamps, tabs = airbox()
    a = AIRBOX
    k = comp('airbox', V(((a['x0'] + a['x1']) / 2, 0, (a['z0'] + a['z1']) / 2)), 'Airbox & intake boot (representative)',
             (-0.06, 0, 0.46), 0.10)
    o = geo.obj('airbox', box, M['plastic_black'], k, sharp=40, uv=0.08)
    geo.bevel(o, 0.004, 2, 40, harden=False)
    geo.weighted_normals(o)
    geo.obj('airbox_lid_seam', band, M['plastic_dark_grey'], k, sharp=40, uv=0.05)
    geo.obj('intake_boot', hose, M['rubber_hose'], k, sharp=50, uv=0.05)
    geo.obj('intake_boot_clamps', clamps, M['steel_brushed'], k, sharp=40, uv=0.02)
    o = geo.obj('airbox_mounts', tabs, M['powder_black'], k, sharp=40, uv=0.03)
    geo.bevel(o, 0.0015, 1, 40)

    k = comp('oil_filter', C0 + V((0.15, -0.062, -0.07)), 'Oil filter', (0.18, -0.10, 0), 0.3)
    geo.obj('oil_filter', oil_filter(), M['plastic_black_gloss'], k, sharp=40, uv=0.05)

    k = comp('starter', C0 + V((0.100, 0.040, -0.080)), 'Starter motor', (0.18, 0.12, -0.14), 0.3)
    geo.obj('starter', starter(), M['steel_dark'], k, sharp=40, uv=0.05)

    k = comp('water_pump', C0 + V((0.06, 0.0, 0.10)), 'Water pump & thermostat', (0.10, 0, 0.30), 0.3)
    o = geo.obj('water_pump', water_pump(), M['alu_cast'], k, sharp=40, uv=0.05)
    geo.bevel(o, 0.002, 1, 40)

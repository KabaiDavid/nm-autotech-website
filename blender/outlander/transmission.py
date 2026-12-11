"""Transmission: pDrive CVT (primary clutch, secondary clutch, belt,
housing, cover with air ducts) and the gearbox (L/H/N/R/P) with its
output shaft.

BRP data: pDrive primary CVT; L/H/N/R/P. Layout, centre distance, pulley
diameters, gear count and shaft positions are representative.
"""
import math
from mathutils import Matrix, Vector
from . import geo, spec
from .geo import V, TAU

C0 = V(spec.CRANK)
G0 = V(spec.GEARBOX_IN)
G1 = V((-0.220, 0.0, 0.470))       # countershaft (REP), inside the gearbox lobe
Y_IN, Y_PART, Y_OUT = 0.112, 0.176, 0.246
BELT_Y = 0.150
R_DRIVE, R_DRIVEN = 0.058, 0.100   # belt pitch radii at idle (low ratio)
OUT_Z = spec.CRANK[2] - 0.115 - 0.026   # output shaft, tucked under the sump


def _outline(n=96, grow=0.0):
    pts = []
    for (c, r) in ((C0, 0.118 + grow), (G0, 0.132 + grow)):
        for i in range(48):
            a = TAU * i / 48
            pts.append((c.x + r * math.cos(a), c.z + r * math.sin(a)))
    hull = geo.hull2d(pts)
    return geo.resample_loop(hull, n)


def _shell_y(poly, y0, y1, closed_at):
    """Extrude an XZ outline between y0 and y1, capped at `closed_at` only."""
    import bmesh
    bm = bmesh.new()
    a = [bm.verts.new((x, y0, z)) for x, z in poly]
    b = [bm.verts.new((x, y1, z)) for x, z in poly]
    n = len(poly)
    for i in range(n):
        j = (i + 1) % n
        bm.faces.new((a[i], a[j], b[j], b[i]))
    bm.faces.new(b if closed_at == y1 else list(reversed(a)))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
    return bm


def sheave(r_out, r_hub, y_face, depth, facing):
    """Conical pulley half: belt face toward `facing` (+1 / -1 along Y)."""
    f = facing
    p = [(r_hub, y_face - f * depth), (r_out, y_face - f * depth), (r_out, y_face - f * 0.004),
         (r_out - 0.004, y_face), (r_hub + 0.012, y_face + f * 0.022), (r_hub, y_face + f * 0.022),
         (r_hub, y_face - f * depth)]
    return geo.lathe([(r, y) for r, y in p], seg=64, axis='Y')


def primary_clutch():
    parts = [
        sheave(0.098, 0.022, BELT_Y - 0.010, 0.010, +1),   # fixed sheave (inboard)
        sheave(0.098, 0.030, BELT_Y + 0.010, 0.012, -1),   # movable sheave
    ]
    spider = geo.lathe([(0.030, BELT_Y + 0.022), (0.072, BELT_Y + 0.024), (0.078, BELT_Y + 0.034), (0.078, BELT_Y + 0.060),
                        (0.064, BELT_Y + 0.072), (0.020, BELT_Y + 0.074), (0.020, BELT_Y + 0.022), (0.030, BELT_Y + 0.022)],
                       seg=48, axis='Y')
    parts.append(spider)
    # roller-weight towers on the spider
    for i in range(3):
        a = TAU * i / 3
        t = geo.box((0.024, 0.030, 0.020))
        geo.xform(t, Matrix.Rotation(-a, 4, 'Y') @ Matrix.Translation((0.064, BELT_Y + 0.046, 0)))
        parts.append(t)
    bm = geo.join(*parts)
    return geo.xform(bm, Matrix.Translation((C0.x, 0, C0.z)))


def secondary_clutch():
    parts = [
        sheave(0.122, 0.026, BELT_Y - 0.010, 0.010, +1),
        sheave(0.122, 0.034, BELT_Y + 0.010, 0.012, -1),
    ]
    cam = geo.lathe([(0.034, BELT_Y + 0.022), (0.060, BELT_Y + 0.026), (0.064, BELT_Y + 0.040), (0.050, BELT_Y + 0.064),
                     (0.022, BELT_Y + 0.070), (0.022, BELT_Y + 0.022), (0.034, BELT_Y + 0.022)], seg=48, axis='Y')
    parts.append(cam)
    bm = geo.join(*parts)
    geo.xform(bm, Matrix.Translation((G0.x, 0, G0.z)))
    spring = geo.helix(0.032, 0, 4.0, 0.006, seg=8, steps_per_turn=32,
                       axis_from=(G0.x, BELT_Y + 0.030, G0.z), axis_to=(G0.x, BELT_Y + 0.062, G0.z), closed_ends=True)
    return bm, spring


def belt_path(n_arc=40):
    d = G0 - C0
    D = math.hypot(d.x, d.z)
    th0 = math.atan2(d.z, d.x)
    beta = math.asin((R_DRIVEN - R_DRIVE) / D)
    pts = []
    a0, a1 = th0 + math.pi / 2 + beta, th0 + 3 * math.pi / 2 - beta
    for i in range(n_arc + 1):
        a = a0 + (a1 - a0) * i / n_arc
        pts.append(V((C0.x + R_DRIVE * math.cos(a), BELT_Y, C0.z + R_DRIVE * math.sin(a))))
    b0, b1 = th0 - math.pi / 2 - beta, th0 + math.pi / 2 + beta
    for i in range(n_arc + 1):
        a = b0 + (b1 - b0) * i / n_arc
        pts.append(V((G0.x + R_DRIVEN * math.cos(a), BELT_Y, G0.z + R_DRIVEN * math.sin(a))))
    return pts


def belt():
    pts = belt_path()
    # resample the straight spans so the sweep frames stay smooth
    dense = []
    for i in range(len(pts)):
        a, b = pts[i], pts[(i + 1) % len(pts)]
        k = max(1, int((b - a).length / 0.01))
        for j in range(k):
            dense.append(a.lerp(b, j / k))
    prof = [(-0.0175, 0.0), (0.0175, 0.0), (0.0125, -0.015), (-0.0125, -0.015)]
    # profile x → across the belt (Y), y → radial inward; frame normal must be Y
    bm = geo.sweep(dense, [(y, x) for x, y in prof], closed=True, up=(0, 1, 0))
    return bm


def gearbox():
    """Input shaft (to the secondary clutch), countershaft and gears."""
    parts = []
    parts.append(geo.cylinder(0.016, 0.300, seg=24, axis='Y', center=(G0.x, 0.06, G0.z)))
    parts.append(geo.cylinder(0.016, 0.186, seg=24, axis='Y', center=(G1.x, -0.003, G1.z)))
    D = (G1 - G0).length
    pairs = [(0.030, -0.072), (0.040, -0.040), (0.026, -0.010), (0.036, 0.022), (0.046, 0.056)]
    for r_in, y in pairs:
        r_ct = D - r_in - 0.002
        parts.append(geo.gear(r_in - 0.004, r_in, max(12, int(r_in * 520)), 0.013, bore=0.016, axis='Y', center=(G0.x, y, G0.z)))
        parts.append(geo.gear(r_ct - 0.004, r_ct, max(12, int(r_ct * 520)), 0.013, bore=0.016, axis='Y', center=(G1.x, y, G1.z)))
    # shift drum (simplified), below and ahead of the countershaft
    parts.append(geo.cylinder(0.020, 0.150, seg=20, axis='Y', center=(C0.x - 0.100, 0.0, C0.z - 0.080)))
    # drive bevel on the countershaft end (it turns the output shaft below the sump)
    parts.append(geo.lathe([(0.016, -0.008), (0.040, -0.008), (0.028, 0.008), (0.016, 0.008), (0.016, -0.008)], seg=32, axis='Y'))
    geo.xform(parts[-1], Matrix.Translation((G1.x, -0.088, G1.z)))
    return geo.join(*parts)


def output_shaft():
    y, z = spec.PROP_Y, OUT_Z
    housing = geo.lathe([(0.0, -0.170), (0.020, -0.170), (0.026, -0.155), (0.026, 0.155), (0.020, 0.170), (0.0, 0.170)], seg=28, axis='X')
    geo.xform(housing, Matrix.Translation((-0.090, y, z)))
    shaft = geo.cylinder(0.014, 0.400, seg=20, axis='X', center=(-0.090, y, z))
    flanges = [geo.cylinder(0.024, 0.010, seg=24, axis='X', center=(x, y, z)) for x in (0.090, -0.270)]
    return housing, geo.join(shaft, *flanges)


def ducts():
    """CVT air inlet (from the console) and outlet (under the seat)."""
    # inlet snorkel climbs inboard of the upper frame rail to the console; outlet vents under the seat
    inlet = geo.catmull([V((C0.x + 0.06, 0.205, C0.z + 0.095)), V((C0.x + 0.09, 0.205, C0.z + 0.195)),
                         V((0.100, 0.160, 0.800)), V((0.150, 0.120, 0.880))], 8)
    outlet = geo.catmull([V((G0.x - 0.07, 0.205, G0.z + 0.11)), V((G0.x - 0.09, 0.205, G0.z + 0.16)),
                          V((-0.420, 0.205, 0.700))], 8)
    prof = geo.rounded_rect_profile(0.070, 0.050, 0.020, 3)
    return geo.join(geo.sweep(inlet, prof, up=(0, 1, 0)), geo.sweep(outlet, prof, up=(0, 1, 0)))


def build(ctx):
    M = ctx['M']

    def comp(cid, loc, label, explode, delay):
        return geo.component(ctx, cid, 'TRANSMISSION', loc, label=label, explode=explode, delay=delay, layer='engine')

    mid = (C0 + G0) / 2
    poly = _outline()
    k = comp('cvt_cover', V((mid.x, (Y_PART + Y_OUT) / 2, mid.z)), 'CVT cover · pDrive', (0, 0.72, 0.04), 0.04)
    o = geo.obj('cvt_cover', _shell_y(poly, Y_PART, Y_OUT, Y_OUT), M['plastic_black'], k, sharp=40, uv=0.08)
    geo.solidify(o, 0.004, offset=-1.0)
    geo.bevel(o, 0.006, 3, 40, harden=False)
    geo.weighted_normals(o)
    bolts = []
    for (x, z) in geo.resample_loop(_outline(n=96, grow=0.006), 14):
        bolts.append(geo.cylinder(0.0065, 0.010, seg=12, axis='Y', center=(x, Y_OUT - 0.002, z)))
    geo.obj('cvt_cover_bolts', geo.join(*bolts), M['steel_dark'], k, sharp=40, uv=0.03)
    o = geo.obj('cvt_air_ducts', ducts(), M['plastic_black'], k, sharp=50, uv=0.08)

    k = comp('cvt_housing', V((mid.x, (Y_IN + Y_PART) / 2, mid.z)), 'CVT housing', (0, 0.36, 0.02), 0.12)
    o = geo.obj('cvt_housing', _shell_y(poly, Y_IN, Y_PART, Y_IN), M['alu_cast'], k, sharp=40, uv=0.08)
    geo.solidify(o, 0.004, offset=-1.0)
    geo.cut(o, geo.join(geo.cylinder(0.0225, 0.040, seg=40, axis='Y', center=(C0.x, Y_IN, C0.z)),
                        geo.cylinder(0.0168, 0.040, seg=28, axis='Y', center=(G0.x, Y_IN, G0.z))))
    geo.bevel(o, 0.004, 2, 40, harden=False)
    geo.weighted_normals(o)

    k = comp('primary_clutch', V((C0.x, BELT_Y + 0.02, C0.z)), 'Primary clutch · drive pulley', (0, 0.52, 0.06), 0.08)
    o = geo.obj('primary_clutch', primary_clutch(), M['alu_machined'], k, sharp=40, uv=0.06)
    geo.weighted_normals(o)

    k = comp('secondary_clutch', V((G0.x, BELT_Y + 0.02, G0.z)), 'Secondary clutch · driven pulley', (0, 0.52, 0.06), 0.08)
    body, spring = secondary_clutch()
    o = geo.obj('secondary_clutch', body, M['alu_machined'], k, sharp=40, uv=0.06)
    geo.weighted_normals(o)
    geo.obj('secondary_clutch_spring', spring, M['steel_dark'], k, sharp=None, uv=0.03)

    k = comp('cvt_belt', V((mid.x, BELT_Y, mid.z)), 'CVT drive belt', (0, 0.60, 0.16), 0.06)
    geo.obj('cvt_belt', belt(), M['belt'], k, sharp=50, uv=0.05)

    k = comp('gearbox', V(((G0.x + G1.x) / 2, 0, (G0.z + G1.z) / 2)),
             'Gearbox · L / H / N / R / P', (0, 0, 0.0), 0.3)
    o = geo.obj('gearbox_gears', gearbox(), M['steel_brushed'], k, sharp=35, uv=0.03)
    geo.weighted_normals(o)

    housing, shaft = output_shaft()
    k = comp('output_shaft', V((-0.090, spec.PROP_Y, OUT_Z)), 'Output shaft · 2WD / 4WD', (0, 0, -0.14), 0.3)
    o = geo.obj('output_housing', housing, M['alu_cast'], k, sharp=40, uv=0.06)
    geo.weighted_normals(o)
    geo.obj('output_shaft', shaft, M['steel_dark'], k, sharp=40, uv=0.03)

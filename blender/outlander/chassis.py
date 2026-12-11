"""Chassis: tubular steel frame, A-arm and shock brackets, steering with
Dynamic Power Steering unit, tie rods, full skid plate, front winch.

Frame tube routing is representative (laid out around the BRP hard
points used in suspension.py and the engine envelope); it is not the
factory frame drawing. BRP data: Tri-Mode DPS, full skid plate, 3,500 lb
winch.
"""
import math
from mathutils import Matrix, Vector
from . import geo, spec
from .geo import V
from .suspension import FRONT, REAR, bushing, rod_end

R_MAIN = 0.016      # 32 mm main tubes
R_SUB = 0.012       # 24 mm sub-frame tubes
R_BRACE = 0.0095

# steering geometry (REP)
COLUMN_TOP = V((0.262, 0.0, 1.085))       # handlebar clamp (REF: bar at x 0.262, z 1.15)
COLUMN_BOT = V((0.566, 0.015, 0.330))      # offset left of the front propshaft
DPS_AT = 0.36                             # DPS unit position along the column
PITMAN = V((0.566, 0.015, 0.300))
TIE_IN = 0.045


def mirror(points):
    return [V((p.x, -p.y, p.z)) for p in points]


def frame_paths():
    """Left-half tube paths (mirrored for the right) and centre cross tubes."""
    L = []
    # lower main rail with upturned front and rear ends
    L.append(([V((0.88, 0.110, 0.470)), V((0.86, 0.112, 0.335)), V((-0.90, 0.112, 0.335)), V((-0.95, 0.112, 0.43))], R_MAIN, 0.05))
    # front sub-frame: posts and the upper-arm pivot rail
    L.append(([V((0.830, 0.118, 0.335)), V((0.830, 0.130, 0.640))], R_SUB, 0))
    L.append(([V((0.525, 0.115, 0.335)), V((0.540, 0.135, 0.505)), V((0.528, 0.232, 0.790))], R_SUB, 0.04))
    L.append(([V((0.840, 0.130, 0.505)), V((0.560, 0.135, 0.505))], R_SUB, 0))
    # main upper (seat) rail: shock tower → under seat → rear rack
    L.append(([V((0.528, 0.232, 0.800)), V((0.300, 0.205, 0.870)), V((-0.300, 0.175, 0.865)), V((-0.780, 0.235, 0.860)),
               V((-1.020, 0.235, 0.875))], R_MAIN, 0.12))
    # front upper rail: shock tower → front rack support
    L.append(([V((0.528, 0.232, 0.800)), V((0.830, 0.150, 0.800)), V((0.960, 0.150, 0.760))], R_SUB, 0.06))
    L.append(([V((0.830, 0.130, 0.640)), V((0.830, 0.150, 0.800))], R_SUB, 0))
    # down tubes: upper rail → lower rail behind the front sub-frame and behind the engine
    L.append(([V((0.420, 0.220, 0.830)), V((0.470, 0.130, 0.560)), V((0.500, 0.114, 0.335))], R_SUB, 0.05))
    L.append(([V((-0.420, 0.190, 0.863)), V((-0.465, 0.135, 0.600)), V((-0.460, 0.114, 0.335))], R_MAIN, 0.06))
    # rear sub-frame
    L.append(([V((-0.500, 0.114, 0.335)), V((-0.500, 0.135, 0.505)), V((-0.600, 0.205, 0.862))], R_SUB, 0.04))
    L.append(([V((-0.800, 0.114, 0.335)), V((-0.800, 0.135, 0.505)), V((-0.780, 0.232, 0.860))], R_SUB, 0.04))
    L.append(([V((-0.480, 0.135, 0.505)), V((-0.800, 0.135, 0.505))], R_SUB, 0))
    # rear V-struts to the hitch (BRP rear photo)
    L.append(([V((-0.995, 0.215, 0.866)), V((-1.000, 0.035, 0.430))], R_SUB, 0))
    # footrest outriggers (support the footwells)
    for x in (0.140, -0.200):
        L.append(([V((x, 0.114, 0.335)), V((x, 0.300, 0.326)), V((x - 0.02, 0.520, 0.326))], R_BRACE, 0.04))
    L.append(([V((0.150, 0.520, 0.326)), V((-0.210, 0.520, 0.326))], R_BRACE, 0))
    # centre cross tubes (full width, built once)
    C = []
    for (x, y, z, r) in ((0.830, 0.130, 0.640, R_SUB), (0.840, 0.130, 0.505, R_SUB), (0.86, 0.112, 0.335, R_SUB),
                         (0.528, 0.230, 0.788, R_SUB), (-0.460, 0.114, 0.335, R_MAIN),
                         (-0.420, 0.190, 0.863, R_SUB), (-0.500, 0.114, 0.335, R_SUB), (-0.880, 0.114, 0.335, R_SUB),
                         (-0.780, 0.235, 0.860, R_SUB), (-1.020, 0.235, 0.875, R_SUB), (0.960, 0.150, 0.760, R_SUB)):
        C.append(([V((x, -y, z)), V((x, y, z))], r, 0))
    return L, C


def pivot_bracket(p, toward_y):
    """Double tab clevis holding an A-arm pivot, welded to the sub-frame."""
    tabs = []
    for dx in (-0.031, 0.031):
        t = geo.box((0.005, 0.050, 0.050))
        geo.xform(t, Matrix.Translation(p + V((dx, -0.018 * toward_y, 0))))
        tabs.append(t)
    return geo.join(*tabs)


def shock_tab(p):
    tabs = []
    for dx in (-0.026, 0.026):
        t = geo.box((0.005, 0.045, 0.055))
        geo.xform(t, Matrix.Translation(p + V((dx, -0.010, 0.010))))
        tabs.append(t)
    return geo.join(*tabs)


def frame(ctx):
    M = ctx['M']
    comp = geo.component(ctx, 'frame', 'CHASSIS', V((0, 0, 0.55)),
                         label='Tubular steel frame', explode=(0, 0, 0), delay=0.0, layer='engine')
    L, C = frame_paths()
    tubes = []
    for pts, r, bend in L:
        for side in (pts, mirror(pts)):
            tubes.append(geo.tube(geo.fillet(side, bend, 6) if bend else side, r, 16))
    for pts, r, _ in C:
        tubes.append(geo.tube(pts, r, 16))
    o = geo.obj('frame_tubes', geo.join(*tubes), M['powder_black'], comp, sharp=45, uv=0.1)

    # brackets: A-arm clevises, shock towers, engine mounts, hitch
    br = []
    for hp in (FRONT, REAR):
        for k in ('up_f', 'up_r', 'lo_f', 'lo_r'):
            p = hp[k]
            for s in (1, -1):
                br.append(pivot_bracket(V((p.x, s * p.y, p.z)), s))
        for s in (1, -1):
            q = hp['shock_up']
            br.append(shock_tab(V((q.x, s * q.y, q.z))))
    # engine mounts (rubber-isolated plates)
    for (x, z) in ((0.06, 0.358), (-0.30, 0.358)):
        for s in (1, -1):
            plate = geo.box((0.060, 0.034, 0.012))
            # right-hand mounts sit a little wider to clear the output-shaft flanges
            my = 0.094 if s > 0 else -0.100
            geo.xform(plate, Matrix.Translation((x, my, z)))
            br.append(plate)
            br.append(geo.box((0.012, 0.034, 0.030), center=(x, my, z + 0.020)))
    # 2 in hitch receiver
    rec = geo.box((0.16, 0.052, 0.052), center=(-1.010, 0, 0.410))
    br.append(rec)
    br.append(geo.tube([V((-0.88, 0.0, 0.335)), V((-0.95, 0.0, 0.410))], R_SUB, 12))
    gusset = []
    for (x, y, z) in ((0.84, 0.13, 0.505), (-0.50, 0.135, 0.505), (-0.80, 0.135, 0.505)):
        for s in (1, -1):
            g = geo.prism([(0, 0), (0.05, 0), (0, 0.05)], 0.004, Matrix.Translation((x, s * y, z)) @ Matrix.Rotation(math.pi / 2, 4, 'X'), center=True)
            gusset.append(g)
    b = geo.obj('frame_brackets', geo.join(*br, *gusset), M['powder_black'], comp, sharp=40, uv=0.05)
    geo.bevel(b, 0.0012, 1, 40)
    return comp


def skid_plate(ctx):
    M = ctx['M']
    comp = geo.component(ctx, 'skid_plate', 'CHASSIS', V((0, 0, 0.30)),
                         label='Engine skid plate', explode=(0, 0, -0.30), delay=0.04, layer='approach')
    # moulded HMWPE plate bolted under the lower rails, between the A-arm pivots
    x0, x1, hw = -0.42, 0.42, 0.175

    def f(u, v):
        x = x0 + (x1 - x0) * u
        y = -hw + 2 * hw * v
        z = 0.313
        z += 0.004 * max(0.0, abs(y) / hw - 0.8) / 0.2
        return V((x, y, z))
    bm = geo.grid_surface(f, 24, 10)
    o = geo.obj('skid_plate', bm, M['plastic_dark_grey'], comp, sharp=30, uv=0.2)
    geo.solidify(o, 0.006, offset=1.0)
    geo.bevel(o, 0.002, 1, 50, harden=False)
    # ribs
    ribs = []
    for i in range(7):
        x = -0.36 + i * 0.12
        r = geo.box((0.012, 0.30, 0.006), center=(x, 0, 0.310))
        ribs.append(r)
    geo.obj('skid_plate_ribs', geo.join(*ribs), M['plastic_dark_grey'], comp, sharp=40, uv=0.1)
    return comp


def steering(ctx):
    M = ctx['M']
    comp = geo.component(ctx, 'steering', 'CHASSIS', COLUMN_TOP.lerp(COLUMN_BOT, 0.5),
                         label='Steering column · Tri-Mode DPS', explode=(0.05, 0, 0.22), delay=0.1, layer='engine')
    ax = (COLUMN_BOT - COLUMN_TOP)
    col = geo.join(geo.tube([COLUMN_TOP + ax * 0.02, COLUMN_BOT], 0.0125, 16),
                   geo.orient(geo.lathe([(0.0, 0.0), (0.030, 0.0), (0.030, 0.050), (0.0, 0.050)], seg=24),
                              COLUMN_BOT - ax.normalized() * 0.08, ax))
    geo.obj('steering_column', col, M['steel_dark'], comp, sharp=40, uv=0.05)
    # DPS: gearbox housing around the column + motor can
    c = COLUMN_TOP.lerp(COLUMN_BOT, DPS_AT)
    housing = geo.box((0.11, 0.13, 0.09))
    rot = V((0, 0, 1)).rotation_difference(ax.normalized()).to_matrix().to_4x4()
    geo.xform(housing, Matrix.Translation(c) @ rot)
    motor = geo.lathe([(0.0, 0.0), (0.042, 0.0), (0.044, 0.010), (0.044, 0.105), (0.036, 0.115), (0.0, 0.115)], seg=28)
    geo.orient(motor, c + V((0, 0.055, 0)), (0, 1, 0))
    o = geo.obj('dps_unit', geo.join(housing, motor), M['alu_cast'], comp, sharp=40, uv=0.06)
    geo.bevel(o, 0.004, 2, 40)
    geo.weighted_normals(o)
    # pitman arm + tie rods
    arm = geo.box((0.050, 0.124, 0.016), center=PITMAN)
    hw = [arm]
    rods = []
    for s in (1, -1):
        inner = V((PITMAN.x, s * TIE_IN, PITMAN.z))
        outer = V((FRONT['steer'].x, s * FRONT['steer'].y, FRONT['steer'].z))
        d = (outer - inner).normalized()
        rods.append(geo.tube([inner + d * 0.02, outer - d * 0.02], 0.0085, 12))
        hw += [rod_end(inner, (0, 0, 1)), rod_end(outer, (0, 0, 1)),
               geo.orient(geo.hexagon(0.016, 0.018, axis='Z'), inner.lerp(outer, 0.20), d),
               geo.orient(geo.hexagon(0.016, 0.018, axis='Z'), inner.lerp(outer, 0.66), d)]
        boot = geo.lathe([(0.010, 0.0), (0.016, 0.010), (0.011, 0.020), (0.016, 0.030), (0.010, 0.040)], seg=16)
        rods.append(geo.orient(boot, outer - d * 0.06, d))
    geo.obj('tie_rods', geo.join(*rods[0::2]), M['steel_brushed'], comp, sharp=40, uv=0.05)
    geo.obj('tie_rod_boots', geo.join(*rods[1::2]), M['rubber_hose'], comp, sharp=50, uv=0.05)
    geo.obj('steering_linkage', geo.join(*hw), M['steel_dark'], comp, sharp=40, uv=0.05)
    return comp


def winch(ctx):
    M = ctx['M']
    c = V((0.985, 0.0, 0.415))
    comp = geo.component(ctx, 'winch', 'CHASSIS', c, label='3,500 lb winch', explode=(0.30, 0, -0.04),
                         delay=0.06, layer='approach')
    drum = geo.cylinder(0.030, 0.150, seg=28, axis='Y', center=c)
    rope = geo.cylinder(0.036, 0.130, seg=28, axis='Y', center=c)
    motor = geo.lathe([(0.0, 0.0), (0.040, 0.0), (0.042, 0.010), (0.042, 0.115), (0.030, 0.125), (0.0, 0.125)], seg=28, axis='Y')
    geo.xform(motor, Matrix.Translation(c + V((0, 0.085, 0))))
    gear = geo.box((0.090, 0.080, 0.090), center=c + V((0, -0.115, 0)))
    tie = [geo.tube([c + V((0.0, -0.08, 0.045)), c + V((0.0, 0.08, 0.045))], 0.006, 10),
           geo.tube([c + V((0.0, -0.08, -0.045)), c + V((0.0, 0.08, -0.045))], 0.006, 10)]
    fair = geo.box((0.012, 0.130, 0.060), center=c + V((0.058, 0, 0)))
    rollers = [geo.cylinder(0.008, 0.11, seg=12, axis='Y', center=c + V((0.064, 0, s * 0.020))) for s in (1, -1)]
    hook = geo.tube(geo.catmull([c + V((0.075, 0, 0)), c + V((0.11, 0, -0.01)), c + V((0.12, 0, -0.05)), c + V((0.10, 0, -0.07))], 6), 0.006, 10)
    o = geo.obj('winch_body', geo.join(gear, fair, *tie), M['powder_black'], comp, sharp=40, uv=0.05)
    geo.bevel(o, 0.003, 2, 40)
    geo.obj('winch_motor', motor, M['powder_black'], comp, sharp=40, uv=0.05)
    geo.obj('winch_drum', drum, M['steel_dark'], comp, sharp=40, uv=0.05)
    geo.obj('winch_rope', rope, M['rubber_hose'], comp, sharp=40, uv=0.03)
    geo.obj('winch_fairlead', geo.join(*rollers, hook), M['steel_chrome'], comp, sharp=40, uv=0.05)
    # mounting plate from the front frame horns under the winch
    plate = geo.box((0.135, 0.250, 0.006), center=(0.926, 0.0, c.z - 0.048))
    o = geo.obj('winch_mount', plate, M['powder_black'], comp, sharp=40, uv=0.05)
    geo.bevel(o, 0.0015, 1, 40)
    return comp


def build(ctx):
    frame(ctx)
    skid_plate(ctx)
    steering(ctx)
    winch(ctx)

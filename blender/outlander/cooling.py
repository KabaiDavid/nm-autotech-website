"""Cooling: front radiator with side tanks, electric fan and shroud,
upper and lower coolant hoses.

BRP data: liquid-cooled. Radiator size, position and hose routing are
representative.
"""
import math
from mathutils import Matrix, Vector
from . import geo, spec
from .geo import V, TAU

RAD = dict(x=0.905, y0=-0.175, y1=0.175, z0=0.505, z1=0.755, depth=0.032)
NECK_X = RAD['x'] - (RAD['depth'] + 0.012) / 2 - 0.018    # neck centre, behind the tank's rear face
NECK_UP_Z, NECK_LO_Z = RAD['z1'] - 0.030, RAD['z0'] + 0.070
C0 = V(spec.CRANK)


def radiator():
    r = RAD
    cy, cz = (r['y0'] + r['y1']) / 2, (r['z0'] + r['z1']) / 2
    core = geo.box((r['depth'], r['y1'] - r['y0'], r['z1'] - r['z0']), center=(r['x'], cy, cz))
    tanks = [geo.box((r['depth'] + 0.012, 0.030, r['z1'] - r['z0'] + 0.020), center=(r['x'], s, cz)) for s in (r['y0'] - 0.015, r['y1'] + 0.015)]
    # fin rows: thin horizontal plates on the core faces
    fins = []
    for i in range(1, 26):
        z = r['z0'] + (r['z1'] - r['z0']) * i / 26
        for dx in (-1, 1):
            fins.append(geo.box((0.002, r['y1'] - r['y0'] - 0.004, 0.0025), center=(r['x'] + dx * (r['depth'] / 2 + 0.001), cy, z)))
    # outlet necks leave the side tanks rearward (towards the engine)
    necks = [geo.cylinder(0.014, 0.040, seg=16, axis='X', center=(NECK_X, r['y0'] - 0.015, NECK_UP_Z)),
             geo.cylinder(0.014, 0.040, seg=16, axis='X', center=(NECK_X, r['y1'] + 0.015, NECK_LO_Z))]
    cap = geo.cylinder(0.022, 0.018, seg=20, axis='Z', center=(r['x'], r['y0'] - 0.015, r['z1'] + 0.019))
    return core, geo.join(*tanks, *necks, cap), geo.join(*fins)


def fan():
    r = RAD
    x = r['x'] - r['depth'] / 2 - 0.018
    cz = (r['z0'] + r['z1']) / 2
    shroud = geo.lathe([(0.104, -0.016), (0.112, -0.016), (0.112, 0.016), (0.104, 0.016), (0.104, -0.016)], seg=48, axis='X')
    geo.xform(shroud, Matrix.Translation((x, 0, cz)))
    plate = geo.box((0.006, r['y1'] - r['y0'], r['z1'] - r['z0']), center=(x + 0.014, 0, cz))
    struts = []
    for i in range(3):
        a = TAU * i / 3 + 0.5
        st = geo.box((0.006, 0.010, 0.11))
        geo.xform(st, Matrix.Translation((x - 0.012, 0, cz)) @ Matrix.Rotation(a, 4, 'X') @ Matrix.Translation((0, 0, 0.055)))
        struts.append(st)
    motor = geo.lathe([(0.0, 0.0), (0.036, 0.0), (0.036, 0.026), (0.0, 0.026)], seg=24, axis='X')
    geo.xform(motor, Matrix.Translation((x - 0.028, 0, cz)))
    blades = []
    for i in range(7):
        a = TAU * i / 7
        b = geo.box((0.004, 0.034, 0.080))
        geo.xform(b, Matrix.Translation((x - 0.002, 0, cz)) @ Matrix.Rotation(a, 4, 'X') @ Matrix.Translation((0, 0, 0.060)) @ Matrix.Rotation(0.45, 4, 'Z'))
        blades.append(b)
    hubc = geo.cylinder(0.026, 0.024, seg=20, axis='X', center=(x - 0.002, 0, cz))
    return geo.join(shroud, plate, *struts, motor), geo.join(*blades, hubc)


def hoses():
    r = RAD
    # both hoses run forward inside or above the front sub-frame and slip
    # onto the rearward-facing side-tank necks
    ny0, ny1 = r['y0'] - 0.015, r['y1'] + 0.015
    upper = [V((C0.x + 0.050, -0.080, C0.z + 0.245)), V((0.100, -0.105, 0.762)), V((0.300, -0.125, 0.755)), V((0.500, -0.130, 0.745)),
             V((0.680, -0.165, 0.738)), V((0.770, -0.188, NECK_UP_Z + 0.002)), V((0.830, ny0, NECK_UP_Z)), V((NECK_X + 0.008, ny0, NECK_UP_Z))]
    lower = [V((C0.x + 0.168, 0.060, C0.z - 0.025)), V((0.300, 0.080, 0.500)), V((0.450, 0.088, 0.552)), V((0.640, 0.100, 0.572)),
             V((0.740, 0.165, NECK_LO_Z + 0.002)), V((0.800, ny1, NECK_LO_Z)), V((0.835, ny1, NECK_LO_Z)), V((NECK_X + 0.008, ny1, NECK_LO_Z))]
    return geo.join(geo.tube(geo.catmull(upper, 8), 0.0155, 16), geo.tube(geo.catmull(lower, 8), 0.0155, 16))


def build(ctx):
    M = ctx['M']
    r = RAD
    k = geo.component(ctx, 'radiator', 'ENGINE', V((r['x'], 0, (r['z0'] + r['z1']) / 2)), label='Radiator',
                      explode=(0.42, 0, 0.10), delay=0.14, layer='approach')
    core, tanks, fins = radiator()
    geo.obj('radiator_core', core, M['alu_black'], k, sharp=40, uv=0.04)
    o = geo.obj('radiator_tanks', tanks, M['plastic_black'], k, sharp=40, uv=0.06)
    geo.bevel(o, 0.002, 1, 40)
    geo.obj('radiator_fins', fins, M['alu_cast'], k, sharp=40, uv=0.04)
    k = geo.component(ctx, 'cooling_fan', 'ENGINE', V((r['x'] - 0.05, 0, (r['z0'] + r['z1']) / 2)), label='Cooling fan',
                      explode=(0.28, 0, 0.10), delay=0.14, layer='approach')
    shroud, blades = fan()
    geo.obj('fan_shroud', shroud, M['plastic_black'], k, sharp=40, uv=0.06)
    geo.obj('fan_blades', blades, M['plastic_dark_grey'], k, sharp=40, uv=0.05)
    k = geo.component(ctx, 'coolant_hoses', 'ENGINE', V((0.45, 0, 0.62)), label='Coolant hoses',
                      explode=(0.10, 0, 0.26), delay=0.2, layer='engine')
    geo.obj('coolant_hoses', hoses(), M['rubber_hose'], k, sharp=60, uv=0.05)

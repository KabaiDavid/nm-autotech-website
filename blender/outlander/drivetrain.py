"""Drivetrain: front and rear propshafts with U-joints, Visco-4Lok front
differential, rear gearcase, four CV half-shafts with boots.

BRP data: selectable 2WD / 4WD / Lock 4WD with Visco-4Lok front
differential. Housing shapes and shaft positions are representative.
"""
import math
from mathutils import Matrix, Vector
from . import geo, spec
from .geo import V, TAU
from .suspension import FRONT, REAR, HUB_FACE
from .transmission import OUT_Z

DIFF_Z = 0.400


def u_joint(c, axis):
    a = V(axis).normalized()
    yoke = []
    for s in (-1, 1):
        y = geo.lathe([(0.0, 0.0), (0.024, 0.0), (0.024, 0.012), (0.0, 0.012)], seg=20)
        geo.orient(y, c + a * (s * 0.012), a * s)
        yoke.append(y)
    cross = geo.join(geo.cylinder(0.0065, 0.042, seg=12, axis='Y', center=c), geo.cylinder(0.0065, 0.042, seg=12, axis='Z', center=c))
    return geo.join(*yoke, cross)


def propshaft(p0, p1):
    d = (p1 - p0)
    a = d.normalized()
    shaft = geo.tube([p0 + a * 0.03, p1 - a * 0.03], 0.0155, 20)
    joints = geo.join(u_joint(p0 + a * 0.012, a), u_joint(p1 - a * 0.012, a))
    boot = geo.lathe([(0.016, 0.0), (0.026, 0.012), (0.018, 0.024), (0.026, 0.036), (0.018, 0.048), (0.016, 0.060)], seg=20)
    geo.orient(boot, p1 - a * 0.10, a)
    return shaft, joints, boot


def diff_housing(x, sign):
    """Differential / gearcase: ring-gear drum, pinion snout toward the propshaft, mounting ears."""
    c = V((x, -0.010, DIFF_Z))
    drum = geo.lathe([(0.0, -0.085), (0.050, -0.085), (0.070, -0.070), (0.080, -0.040), (0.080, 0.030), (0.068, 0.058),
                      (0.045, 0.072), (0.0, 0.072)], seg=48, axis='Y')
    geo.xform(drum, Matrix.Translation(c))
    snout_c = V((x - sign * 0.070, spec.PROP_Y, spec.PROP_Z))
    snout = geo.lathe([(0.0, 0.0), (0.048, 0.0), (0.040, 0.040), (0.032, 0.060), (0.032, 0.080), (0.0, 0.080)], seg=32)
    geo.orient(snout, snout_c + V((sign * 0.03, 0, 0)), V((-sign, 0, 0)))
    ears = []
    for (dx, dz) in ((0.0, 0.085), (-sign * 0.02, -0.080)):
        e = geo.box((0.040, 0.050, 0.020), center=(x + dx, -0.010, DIFF_Z + dz))
        ears.append(e)
    outputs = [geo.cylinder(0.034, 0.030, seg=28, axis='Y', center=(x, s * 0.092, DIFF_Z)) for s in (1, -1)]
    return geo.join(drum, snout, *ears, *outputs)


def cv_axle(inner, outer):
    d = outer - inner
    a = d.normalized()
    L = d.length
    housing_in = geo.lathe([(0.0, 0.0), (0.040, 0.0), (0.042, 0.020), (0.036, 0.055), (0.0, 0.055)], seg=28)
    geo.orient(housing_in, inner, a)
    housing_out = geo.lathe([(0.0, 0.0), (0.020, 0.0), (0.036, 0.015), (0.040, 0.035), (0.034, 0.050), (0.0, 0.050)], seg=28)
    geo.orient(housing_out, outer - a * 0.050, a)
    shaft = geo.tube([inner + a * 0.05, outer - a * 0.05], 0.0115, 16)

    def bellows(at, length, r0, r1, n=5, flip=False):
        p = []
        for i in range(n * 2 + 1):
            t = i / (n * 2)
            r = r0 + (r1 - r0) * t + (0.006 if i % 2 else 0.0)
            p.append((r, length * t))
        b = geo.lathe(p, seg=24)
        return geo.orient(b, at, -a if flip else a)
    boots = geo.join(bellows(inner + a * 0.052, 0.085, 0.034, 0.014), bellows(outer - a * 0.052, 0.080, 0.032, 0.014, flip=True))
    return geo.join(housing_in, housing_out), shaft, boots


def build(ctx):
    M = ctx['M']

    def comp(cid, loc, label, explode, delay=0.2, layer='engine'):
        return geo.component(ctx, cid, 'DRIVETRAIN', loc, label=label, explode=explode, delay=delay, layer=layer)

    for (name, p0, p1, ex, lab) in (
            ('propshaft_front', V((0.095, spec.PROP_Y, OUT_Z)), V((spec.AXLE_F - 0.105, spec.PROP_Y, spec.PROP_Z)), (0.10, 0, -0.18),
             'Front propshaft'),
            ('propshaft_rear', V((-0.275, spec.PROP_Y, OUT_Z)), V((spec.AXLE_R + 0.105, spec.PROP_Y, spec.PROP_Z)), (-0.10, 0, -0.18),
             'Rear propshaft')):
        k = comp(name, (p0 + p1) / 2, lab, ex, 0.24)
        shaft, joints, boot = propshaft(p0, p1)
        geo.obj(name, shaft, M['steel_dark'], k, sharp=40, uv=0.06)
        geo.obj(name + '_ujoints', joints, M['steel_brushed'], k, sharp=40, uv=0.03)
        geo.obj(name + '_boot', boot, M['rubber_hose'], k, sharp=50, uv=0.03)

    k = comp('front_diff', V((spec.AXLE_F, -0.01, DIFF_Z)), 'Visco-4Lok front differential', (0.24, 0, -0.10), 0.22, 'approach')
    o = geo.obj('front_diff', diff_housing(spec.AXLE_F, +1), M['alu_cast'], k, sharp=40, uv=0.06)
    geo.bevel(o, 0.003, 2, 40)
    geo.weighted_normals(o)
    k = comp('rear_gearcase', V((spec.AXLE_R, -0.01, DIFF_Z)), 'Rear gearcase', (-0.24, 0, -0.10), 0.22, 'approach')
    o = geo.obj('rear_gearcase', diff_housing(spec.AXLE_R, -1), M['alu_cast'], k, sharp=40, uv=0.06)
    geo.bevel(o, 0.003, 2, 40)
    geo.weighted_normals(o)

    for key, hp in (('fl', FRONT), ('fr', FRONT), ('rl', REAR), ('rr', REAR)):
        s = -1 if key[1] == 'r' else 1
        c = hp['wheel']
        knuckle_in = hp['ubj'].y + 0.004 - 0.030          # knuckle boss inboard face (suspension.py)
        inner = V((c.x, s * 0.107, DIFF_Z))
        outer = V((c.x, s * (knuckle_in - 0.002), c.z))
        where = ('Front' if key[0] == 'f' else 'Rear') + (' right' if s < 0 else ' left')
        k = comp(f'cv_axle_{key}', (inner + outer) / 2, f'{where} CV axle', (0, s * 0.10, -0.06), 0.16, 'approach')
        joints, shaft, boots = cv_axle(inner, outer)
        geo.obj(f'cv_axle_{key}_joints', joints, M['steel_dark'], k, sharp=40, uv=0.03)
        geo.obj(f'cv_axle_{key}_shaft', shaft, M['steel_brushed'], k, sharp=40, uv=0.03)
        geo.obj(f'cv_axle_{key}_boots', boots, M['rubber_hose'], k, sharp=60, uv=0.03)

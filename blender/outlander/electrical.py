"""Lighting and electrical: LED headlights with signature light guides,
rear LED taillights, front amber reflectors, 7.6 in instrument display and
the battery.

Lamp layouts are traced from BRP's MY25 front and rear studio views and
mapped onto the reconstructed fascia surfaces, so they follow the panel
curvature. The battery size is a typical 12 V ATV unit; its position under
the rear rack is representative, not verified. The wiring harness and ECU
are not modelled.
"""
import math
import bmesh
from mathutils import Matrix, Vector
from . import geo
from .geo import V
from .body import fascia_x, fascia_uv, fascia_normal, rear_fascia_point


def on_front(s, off):
    """Fascia-conforming mapping for slab(): (a = |y|, b = z) → point, offset along +x."""
    def f(a, b):
        y = s * a
        return V((fascia_x(y, b) + off, y, b))
    return f


def rear_x(y, z):
    return rear_fascia_point(y / 0.470, (z - 0.760) / 0.235).x


def on_rear(s, off):
    def f(a, b):
        y = s * a
        return V((rear_x(y, b) - off, y, b))
    return f


def poly(points, r=0.010, n=56):
    return geo.resample_loop(geo.round_poly(points, r, 3), n)


def mirror_outline(loop, s):
    # slab() fills a's sign via s; keep winding consistent for both sides
    return loop if s > 0 else list(reversed(loop))


# ── headlights ────────────────────────────────────────────────────────
HOUSING = [(0.505, 0.905), (0.478, 0.920), (0.236, 0.830), (0.230, 0.800), (0.252, 0.786), (0.470, 0.786), (0.512, 0.818)]
STRIP = ((0.468, 0.897), (0.255, 0.806))     # white LED light guide, outer-top → inner-bottom
MODULES = [((0.442, 0.858), (0.036, 0.016)),  # upper-outer projector
           ((0.362, 0.817), (0.040, 0.015))]  # lower-inner projector


def strip_outline(p0, p1, half=0.0055):
    (a0, b0), (a1, b1) = p0, p1
    d = V((a1 - a0, b1 - b0, 0)).normalized()
    n = V((-d.y, d.x, 0))
    pts = [(a0 + n.x * half, b0 + n.y * half), (a1 + n.x * half, b1 + n.y * half),
           (a1 - n.x * half, b1 - n.y * half), (a0 - n.x * half, b0 - n.y * half)]
    return geo.resample_loop(geo.round_poly(pts, half * 0.9, 3), 40)


def headlight(ctx, side):
    M = ctx['M']
    s = side
    tag = 'l' if s > 0 else 'r'
    c = V((fascia_x(s * 0.37, 0.85), s * 0.37, 0.85))
    k = geo.component(ctx, f'headlight_{tag}', 'ELECTRICAL', c,
                      label=('Left' if s > 0 else 'Right') + ' LED headlight · twin projector + signature light',
                      explode=(0.42, s * 0.10, 0.06), delay=0.05)
    housing = mirror_outline(poly(HOUSING, 0.012, 72), s)
    o = geo.obj(f'headlight_{tag}_housing', geo.slab(housing, on_front(s, 0.006), on_front(s, -0.020)),
                M['plastic_black_gloss'], k, sharp=40, uv=0.05)
    geo.bevel(o, 0.0015, 1, 40, harden=False)
    strip = mirror_outline(strip_outline(*STRIP), s)
    geo.obj(f'headlight_{tag}_signature', geo.slab(strip, on_front(s, 0.011), on_front(s, 0.003)),
            M['led_white'], k, sharp=40, uv=0.03)
    frames, slats = [], []
    for (ca, cb), (hw, hh) in MODULES:
        fr = mirror_outline(geo.resample_loop(geo.rounded_rect(ca, cb, hw, hh, 0.006), 48), s)
        frames.append(geo.slab(fr, on_front(s, 0.013), on_front(s, 0.002)))
        for dz in (-0.0085, 0.0, 0.0085):
            sl = mirror_outline(geo.resample_loop(geo.rounded_rect(ca, cb + dz, hw - 0.007, 0.0026, 0.002), 24), s)
            slats.append(geo.slab(sl, on_front(s, 0.0145), on_front(s, 0.011)))
    geo.obj(f'headlight_{tag}_projectors', geo.join(*frames), M['headlight_inner'], k, sharp=40, uv=0.03)
    geo.obj(f'headlight_{tag}_leds', geo.join(*slats), M['led_white'], k, sharp=40, uv=0.02)
    # amber side reflector low on the fascia corner (BRP side view, z ≈ 0.72)
    ref = mirror_outline(geo.resample_loop(geo.rounded_rect(0.505, 0.722, 0.016, 0.010, 0.004), 32), s)
    geo.obj(f'front_reflector_{tag}', geo.slab(ref, on_front(s, 0.006), on_front(s, -0.004)),
            M['reflector_amber'], k, sharp=40, uv=0.02)
    return k


# ── taillights ────────────────────────────────────────────────────────
TAIL = [((0.423, 0.854), (0.040, 0.012)),  # outer pod
        ((0.290, 0.841), (0.046, 0.010))]  # inner pod


def taillights(ctx):
    M = ctx['M']
    k = geo.component(ctx, 'taillights', 'ELECTRICAL', V((-1.08, 0.0, 0.85)), label='LED taillights · 4 pods',
                      explode=(-0.40, 0.0, 0.10), delay=0.05)
    bezels, lenses = [], []
    for s in (1, -1):
        for (ca, cb), (hw, hh) in TAIL:
            b = mirror_outline(geo.resample_loop(geo.rounded_rect(ca, cb, hw, hh, 0.008), 40), s)
            bezels.append(geo.slab(b, on_rear(s, 0.006), on_rear(s, -0.010)))
            l = mirror_outline(geo.resample_loop(geo.rounded_rect(ca, cb, hw - 0.006, hh - 0.004, 0.004), 32), s)
            lenses.append(geo.slab(l, on_rear(s, 0.0085), on_rear(s, 0.004)))
    o = geo.obj('taillight_bezels', geo.join(*bezels), M['plastic_black_gloss'], k, sharp=40, uv=0.03)
    geo.bevel(o, 0.001, 1, 40, harden=False)
    geo.obj('taillight_leds', geo.join(*lenses), M['led_red'], k, sharp=40, uv=0.02)
    return k


# ── instrument display ────────────────────────────────────────────────
def display(ctx):
    """7.6 in wide display on the rider-facing slope of the pod, under the visor."""
    M = ctx['M']
    tree = geo.bvh_of(ctx['pod_mesh'])
    k = geo.component(ctx, 'display', 'ELECTRICAL', V((0.312, 0.0, 1.18)), label='7.6 in digital display',
                      explode=(-0.10, 0.0, 0.30), delay=0.0)
    n = V((-0.72, 0.0, 0.69)).normalized()

    def surf(off):
        def f(a, b):
            # a: across (y), b: 0..1 up the slope between x 0.292 and 0.336
            x = 0.292 + 0.044 * b
            return geo.drop(tree, x, a, default=V((x, a, 1.17))) + n * off
        return f
    bez = geo.resample_loop(geo.rounded_rect(0.0, 0.5, 0.090, 0.5, 0.06), 56)
    o = geo.obj('display_bezel', geo.slab(bez, surf(0.003), surf(-0.004)), M['plastic_black_gloss'], k, sharp=40, uv=0.03)
    geo.bevel(o, 0.001, 1, 40, harden=False)
    scr = geo.resample_loop(geo.rounded_rect(0.0, 0.5, 0.080, 0.36, 0.03), 48)
    geo.obj('display_screen', geo.slab(scr, surf(0.0036), surf(0.0020)), M['display'], k, sharp=40, uv=0.03)
    return k


# ── battery ───────────────────────────────────────────────────────────
def battery(ctx):
    M = ctx['M']
    c = V((-0.7475, 0.0, 0.7675))
    k = geo.component(ctx, 'battery', 'ELECTRICAL', c, label='12 V battery (representative position)',
                      explode=(-0.10, 0.0, 0.50), delay=0.10, layer='engine')
    case = geo.box((0.087, 0.175, 0.150), center=c + V((0, 0, -0.0025)))
    lid = geo.box((0.089, 0.177, 0.010), center=c + V((0, 0, 0.0725)))
    o = geo.obj('battery_case', geo.join(case, lid), M['plastic_black'], k, sharp=40, uv=0.06)
    geo.bevel(o, 0.003, 2, 40)
    terms = []
    for (dy, mat) in ((0.060, 'red'), (-0.060, 'black')):
        t = geo.lathe([(0.0, 0.0), (0.009, 0.0), (0.009, 0.010), (0.007, 0.016), (0.0, 0.016)], seg=16)
        geo.xform(t, Matrix.Translation(c + V((0.026, dy, 0.077))))
        terms.append(t)
    geo.obj('battery_terminals', geo.join(*terms), M['copper'], k, sharp=40, uv=0.02)
    # tray between the rear sub-frame posts and a hold-down strap
    tray = geo.box((0.096, 0.384, 0.006), center=(-0.7475, 0.0, 0.687))
    strap = geo.join(geo.box((0.020, 0.181, 0.004), center=c + V((-0.010, 0, 0.0795))),
                     *[geo.box((0.020, 0.004, 0.160), center=c + V((-0.010, s * 0.0905, 0.0))) for s in (1, -1)])
    o = geo.obj('battery_tray', geo.join(tray, strap), M['powder_black'], k, sharp=40, uv=0.04)
    geo.bevel(o, 0.0012, 1, 40)
    return k


def build(ctx):
    for side in (1, -1):
        headlight(ctx, side)
    taillights(ctx)
    display(ctx)
    battery(ctx)

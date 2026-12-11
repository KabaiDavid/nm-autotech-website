"""Exhaust: two headers (front cylinder routed round the right side), a
collector, link pipe, muffler with heat shield and spark-arrestor tip.

Routing is representative. The muffler is a transverse canister centred
between the rear shocks with a rear-facing spark-arrestor outlet in a black
end cap, as seen in BRP's MY25 rear studio view; its silver shell is also
visible from the side above the left rear tyre.
"""
import math
from mathutils import Matrix, Vector
from . import geo, spec
from .geo import V, TAU
from .engine import cyl_matrix, CYL, DECK

R_PIPE = 0.0225
# transverse canister between the rear shocks (BRP rear and side photos)
MUFFLER = dict(x=-0.915, z=0.625, y0=0.180, y1=-0.180, rx=0.064, rz=0.112)


def port_end(name):
    c = CYL[name]
    m = cyl_matrix(name)
    start = m @ V((c['outer'] * 0.050, c['y'], DECK + c['exh_up']))
    d = (m.to_3x3() @ V((c['outer'] * 1.0, 0, c['exh_dz']))).normalized()
    return start + d * 0.050, d


def headers():
    pf, df = port_end('front')
    pr, dr = port_end('rear')
    coll = V((-0.600, -0.205, 0.585))
    front = [pf, pf + df * 0.05, V((0.250, -0.030, 0.520)), V((0.250, -0.120, 0.470)), V((0.150, -0.200, 0.462)),
             V((-0.150, -0.208, 0.465)), V((-0.420, -0.208, 0.500)), coll + V((0.06, 0.0, -0.012))]
    # rear: back under the airbox, then square through the frame window between
    # the rear down tube and the sub-frame post, and down into the collector
    rear = [pr, pr + dr * 0.03, V((-0.345, -0.030, 0.622)), V((-0.410, -0.065, 0.650)), V((-0.470, -0.095, 0.662)),
            V((-0.498, -0.125, 0.662)), V((-0.501, -0.165, 0.661)), V((-0.503, -0.200, 0.652)), V((-0.515, -0.215, 0.628)),
            coll + V((0.06, 0.012, 0.012))]
    m = MUFFLER
    link = [coll, V((-0.680, -0.172, 0.595)), V((-0.760, -0.102, 0.612)), V((m['x'] + m['rx'] - 0.006, -0.070, 0.628))]
    pipes = [geo.tube(geo.catmull(front, 10), R_PIPE, 20), geo.tube(geo.catmull(rear, 10), R_PIPE, 20)]
    collector = geo.lathe([(0.0, 0.0), (0.034, 0.0), (0.030, 0.050), (0.026, 0.070), (0.0, 0.070)], seg=24)
    geo.orient(collector, coll + V((0.065, 0.0, 0.0)), V((-1, 0, 0)))
    flanges = []
    for p, d in ((pf, df), (pr, dr)):
        f = geo.lathe([(R_PIPE, 0.0), (0.034, 0.0), (0.034, 0.008), (R_PIPE, 0.008), (R_PIPE, 0.0)], seg=24)
        geo.orient(f, p, d)
        flanges.append(f)
    return geo.join(*pipes, collector), geo.tube(geo.catmull(link, 10), R_PIPE + 0.002, 20), geo.join(*flanges)


def _ring(y, s=1.0, n=48):
    m = MUFFLER
    return [V((m['x'] + m['rx'] * s * math.cos(TAU * i / n), y, m['z'] + m['rz'] * s * math.sin(TAU * i / n))) for i in range(n)]


def muffler():
    m = MUFFLER
    shell = geo.loft([_ring(m['y0'] - 0.018, 1.0), _ring((m['y0'] + m['y1']) / 2, 1.0), _ring(m['y1'] + 0.018, 1.0)],
                     closed=True, cap_start=False, cap_end=False)
    ends = []
    for y, d in ((m['y0'], -1), (m['y1'], 1)):
        ends.append(geo.loft([_ring(y + d * 0.018, 1.0), _ring(y + d * 0.008, 0.97), _ring(y, 0.80), _ring(y - d * 0.002, 0.45)],
                             closed=True, cap_start=False, cap_end=True))
    # black end cap on the rear face carrying the spark-arrestor outlet (BRP rear view)
    cap = geo.lathe([(0.0, 0.0), (0.050, 0.0), (0.054, 0.006), (0.052, 0.016), (0.0, 0.018)], seg=40, axis='X')
    geo.xform(cap, Matrix.Translation((m['x'] - m['rx'] + 0.008, 0.0, m['z'] + 0.030)) @ Matrix.Scale(-1, 4, (1, 0, 0))
              @ Matrix.Scale(1.9, 4, (0, 1, 0)))
    tip = geo.lathe([(0.0, 0.0), (0.021, 0.0), (0.021, 0.040), (0.025, 0.042), (0.025, 0.050), (0.017, 0.050),
                     (0.017, 0.044), (0.0, 0.044)], seg=24, axis='X')
    geo.xform(tip, Matrix.Translation((m['x'] - m['rx'] + 0.004, 0.0, m['z'] + 0.030)) @ Matrix.Scale(-1, 4, (1, 0, 0)))
    straps = []
    for y in (m['y0'] - 0.070, m['y1'] + 0.070):
        st = geo.lathe([(1.0, -0.010), (1.05, -0.010), (1.05, 0.010), (1.0, 0.010), (1.0, -0.010)], seg=48, axis='Y')
        geo.xform(st, Matrix.Translation((m['x'], y, m['z'])) @ Matrix.Scale(m['rx'] + 0.001, 4, (1, 0, 0))
                  @ Matrix.Scale(m['rz'] + 0.001, 4, (0, 0, 1)))
        straps.append(st)
    # hanger brackets up to the rear sub-frame posts
    hang = []
    for s in (1, -1):
        # from the shell's upper front to a welded tab low on the rear sub-frame post
        # (the battery tray sits on the same posts higher up)
        hang.append(geo.tube([V((-0.872, s * 0.150, 0.700)), V((-0.835, s * 0.160, 0.664)), V((-0.7935, s * 0.166, 0.620))], 0.006, 10))
    return shell, geo.join(*ends), cap, tip, geo.join(*straps), geo.join(*hang)


def build(ctx):
    M = ctx['M']
    m = MUFFLER
    k = geo.component(ctx, 'exhaust_headers', 'EXHAUST', V((-0.10, -0.15, 0.52)), label='Exhaust headers & collector',
                      explode=(0, -0.30, -0.06), delay=0.18, layer='engine')
    pipes, link, flanges = headers()
    o = geo.obj('exhaust_headers', pipes, M['steel_dark'], k, sharp=50, uv=0.08)
    geo.obj('exhaust_flanges', flanges, M['steel_brushed'], k, sharp=40, uv=0.03)
    k = geo.component(ctx, 'muffler', 'EXHAUST', V((m['x'], 0.0, m['z'])), label='Muffler · spark arrestor',
                      explode=(-0.34, 0.0, -0.04), delay=0.16, layer='approach')
    shell, ends, cap, tip, straps, hang = muffler()
    geo.obj('muffler_link_pipe', link, M['steel_dark'], k, sharp=50, uv=0.08)
    geo.obj('muffler_shell', shell, M['heat_shield'], k, sharp=40, uv=0.08)
    geo.obj('muffler_end_caps', ends, M['steel_dark'], k, sharp=40, uv=0.06)
    geo.obj('muffler_outlet_cap', cap, M['powder_black'], k, sharp=40, uv=0.04)
    geo.obj('muffler_tip', tip, M['steel_brushed'], k, sharp=40, uv=0.03)
    geo.obj('muffler_straps', straps, M['steel_dark'], k, sharp=40, uv=0.03)
    geo.obj('muffler_hangers', hang, M['powder_black'], k, sharp=40, uv=0.03)

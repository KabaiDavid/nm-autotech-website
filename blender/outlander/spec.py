"""Dimensions for the 2025 Can-Am Outlander XT-P 1000R.

Sources
  BRP  — BRP 2025 Outlander XT-P 1000R spec sheet
         (ORV-ATV-MY25-SPEC-OUT-XT-P-1000R-ENNA-HR.pdf)
  REF  — measured from BRP's MY25 studio images (side / front / top / back),
         calibrated on the published wheelbase; ±10 mm typical
  REP  — representative: not published by BRP; chosen to be mechanically
         coherent, NOT factory data

Blender axes: +X forward, +Y vehicle left, +Z up. Origin on the ground,
on the centreline, midway between the axles. Metres.
"""

# Overall (BRP)
LENGTH = 2.246
WIDTH = 1.231
HEIGHT = 1.245
WHEELBASE = 1.342
GROUND_CLEARANCE = 0.305
SEAT_HEIGHT = 0.960

AXLE_F = WHEELBASE / 2
AXLE_R = -WHEELBASE / 2

# Tyres: XPS Trail King 2, 27 x 8-14 front, 27 x 10-14 rear (BRP)
TYRE_D = 27 * 0.0254
TYRE_R = TYRE_D / 2                # 0.3429
TYRE_W_F = 8 * 0.0254              # 0.2032 nominal section width
TYRE_W_R = 10 * 0.0254             # 0.254
RIM_D = 14 * 0.0254                # 14 in aluminium beadlock (BRP)
RIM_R = RIM_D / 2
WHEEL_Z = TYRE_R                   # unladen, standing on its tread

# Track (REF): front tyre centres ±0.504, rear ±0.478
TRACK_F = 1.008
TRACK_R = 0.956

# Brakes (BRP): dual 214 mm discs front and rear, twin-piston calipers
DISC_D = 0.214

# Body landmarks (REF)
FRONT_BUMPER_X = 1.126
REAR_BUMPER_X = -1.130
FRONT_RACK = dict(x0=0.506, x1=1.036, half_w=0.504, z=1.03)
REAR_RACK = dict(x0=-1.061, x1=-0.555, half_w=0.504, z=1.05)
FENDER_HALF_W = 0.595
SEAT = dict(x0=-0.640, x1=0.060, half_w_rear=0.208, half_w_front=0.118, z=0.975)
FOOTWELL = dict(x0=-0.215, x1=0.165, y_in=0.232, y_out=0.540, z=0.345)
HANDLEBAR = dict(x=0.262, z=1.150, half_w=0.400)
HANDGUARD_HALF_W = 0.452
POD = dict(x0=0.300, x1=0.500, half_w=0.190, z=1.200)
FASCIA = dict(half_w=0.565, z0=0.740, z1=0.985)

# Engine (BRP: Rotax 999 cc V-twin, DOHC, liquid-cooled; CVT pDrive)
# Bore, stroke and V-angle are not published by BRP -> representative.
BORE = 0.0915                      # REP (2 x 499.5 cc with STROKE below)
STROKE = 0.0760                    # REP
V_ANGLE = 80.0                     # REP (degrees)
CONROD = 0.135                     # REP centre-to-centre
CRANK = (-0.035, 0.0, 0.505)       # REP crank centre (transverse axis)
CRANK_ANGLE = 110.0                # REP pose: crank pin 110 deg ahead of vertical (both pistons below TDC)
CYL_OFFSET = 0.018                 # REP: front rod at -Y, rear rod at +Y on one pin
GEARBOX_IN = (-0.300, 0.0, 0.490)  # REP: CVT driven pulley / gearbox input axis
CVT_SIDE = 1                       # REP: CVT on the vehicle's left (+Y)
PROP_Y = -0.050                    # REP: propshaft line
PROP_Z = 0.385

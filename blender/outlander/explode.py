"""Exploded view: per-component metadata, assembly relationships, posing.

Every component (an empty under its group) gets custom properties. The glTF
exporter writes them as node extras, which three.js exposes as `userData`:

  component   unique id (= node name)
  label       readable name
  group       BODY | CHASSIS | FRONT_SUSPENSION | ... (parent node)
  layer       outer | approach | engine: the stage of the site's sequence
              in which it separates
  delay       0..1 stagger inside that stage
  focus       inspection slot on the site ('' when none)
  origin      assembled position          glTF axes: +X forward, +Y up,
  exploded    exploded position           +Z vehicle right; metres
  explode     exploded - origin
  mounts_to   ids it is fastened to (comma separated; '' = reference part)
  joint       how it is attached
  source      provenance of its geometry: BRP (published data), REF
              (measured from BRP studio photographs), REP (representative,
              not factory data); combined as e.g. 'BRP+REP'

In Blender, the VEHICLE empty carries an `explode` property (0..1) that
drives every component's delta location, so the exploded view can be
scrubbed in the viewport without touching the rest positions.
"""
import re

import bpy
from mathutils import Vector

# ── assembly relationships ────────────────────────────────────────────
# (pattern on the component id, mounts_to, joint). `{s}` is the side or
# corner suffix of the id (l, r, fl, fr, rl, rr), `{c}` the cylinder.
MOUNTS = [
    (r'^frame$', '', 'reference structure: every assembly mounts to it'),
    (r'^skid_plate$', 'frame', 'bolted under the lower frame rails'),
    (r'^steering$', 'frame', 'column bearings in the frame; tie rods to both front knuckles'),
    (r'^winch$', 'frame', 'bolted to the winch plate in the front of the frame'),
    (r'^(front|rear)_rack$', 'frame', 'bolted to the rack mounts on the frame'),
    (r'^(front|rear|lower)_fascia$', 'frame', 'screwed and clipped to the frame brackets'),
    (r'^(front|rear)_bumper$', 'frame', 'bolted to the frame'),
    (r'^footwell_(?P<s>[lr])$', 'frame', 'bolted to the footrest tubes of the frame'),
    (r'^side_panel_(?P<s>[lr])$', 'frame,console', 'clipped to the frame and the console'),
    (r'^console$', 'frame', 'screwed to the frame over the fuel tank'),
    (r'^(front|rear)_fender_(?P<s>[lr])$', 'frame', 'bolted to the frame; overlaps the neighbouring panels'),
    (r'^rear_mudguard_(?P<s>[lr])$', 'rear_fender_{s}', 'screwed to the rear fender'),
    (r'^seat$', 'frame', 'latches onto the frame; removes without tools'),
    (r'^handlebar$', 'steering', 'clamped to the steering column'),
    (r'^pod$', 'steering', 'turns with the steering column'),
    (r'^display$', 'pod', 'set into the instrument pod'),
    (r'^headlight_(?P<s>[lr])$', 'front_fascia', 'set into the front fascia'),
    (r'^taillights$', 'rear_fascia', 'set into the rear fascia'),
    (r'^battery$', 'frame', 'strapped in its tray (representative position)'),
    # engine
    (r'^crankcase_left$', 'frame', 'rubber-isolated engine mounts on the frame'),
    (r'^crankcase_right$', 'crankcase_left', 'bolted at the crankcase parting plane'),
    (r'^crankshaft$', 'crankcase_left,crankcase_right', 'main bearings in both crankcase halves'),
    (r'^conrod_(?P<c>front|rear)$', 'crankshaft', 'big end on the shared crank pin'),
    (r'^piston_(?P<c>front|rear)$', 'conrod_{c}', 'gudgeon pin in the small end; runs in the cylinder bore'),
    (r'^cylinder_(?P<c>front|rear)$', 'crankcase_left,crankcase_right', 'liner spigot in the crankcase mouth, studs through the deck'),
    (r'^head_(?P<c>front|rear)$', 'cylinder_{c}', 'head gasket on the cylinder deck, studs to the crankcase'),
    (r'^camshafts_(?P<c>front|rear)$', 'head_{c}', 'journals in the cam saddles of the head'),
    (r'^valve_cover_(?P<c>front|rear)$', 'head_{c}', 'bolted on the head with a gasket'),
    (r'^timing_chains$', 'crankshaft,camshafts_front,camshafts_rear', 'crank sprockets drive the cam sprockets through the chain tunnels'),
    (r'^stator_cover$', 'crankcase_right', 'bolted over the magneto'),
    (r'^water_pump$', 'crankcase_left', 'mounted in the V between the cylinders'),
    (r'^oil_filter$', 'crankcase_right', 'screwed onto the crankcase'),
    (r'^starter$', 'crankcase_left', 'bolted to the crankcase, engages the starter gear'),
    (r'^intake$', 'head_front,head_rear', 'throttle body on runners to both intake ports'),
    (r'^airbox$', 'frame,intake', 'on the frame under the seat; boot clamped to the throttle body'),
    (r'^radiator$', 'frame', 'front frame mounts'),
    (r'^cooling_fan$', 'radiator', 'shroud bolted to the radiator'),
    (r'^coolant_hoses$', 'radiator,water_pump', 'clamped to the radiator necks and the engine spigots'),
    # transmission
    (r'^gearbox$', 'crankcase_left,crankcase_right', 'shafts in bearings in the crankcase'),
    (r'^output_shaft$', 'gearbox', 'bevel drive from the countershaft'),
    (r'^cvt_housing$', 'crankcase_left', 'bolted to the left side of the crankcase'),
    (r'^cvt_cover$', 'cvt_housing', 'bolted on the CVT housing'),
    (r'^primary_clutch$', 'crankshaft', 'on the left end of the crankshaft'),
    (r'^secondary_clutch$', 'gearbox', 'on the gearbox input shaft'),
    (r'^cvt_belt$', 'primary_clutch,secondary_clutch', 'runs between the pulley sheaves'),
    # driveline
    (r'^propshaft_front$', 'output_shaft,front_diff', 'universal joints on the output shaft and the diff pinion'),
    (r'^propshaft_rear$', 'output_shaft,rear_gearcase', 'universal joints on the output shaft and the gearcase pinion'),
    (r'^front_diff$', 'frame', 'bolted to the front of the frame'),
    (r'^rear_gearcase$', 'frame', 'bolted to the rear of the frame'),
    (r'^cv_axle_(?P<s>f[lr])$', 'front_diff,knuckle_{s}', 'inner CV joint in the diff, outer joint through the hub'),
    (r'^cv_axle_(?P<s>r[lr])$', 'rear_gearcase,knuckle_{s}', 'inner CV joint in the gearcase, outer joint through the hub'),
    # exhaust
    (r'^exhaust_headers$', 'head_front,head_rear', 'flanged to both exhaust ports'),
    (r'^muffler$', 'exhaust_headers,frame', 'link pipe in the collector; hangers on the rear sub-frame'),
    # suspension, brakes, wheels
    (r'^arm_(upper|lower)_(?P<s>\w\w)$', 'frame', 'pivot bushings on the frame'),
    (r'^knuckle_(?P<s>\w\w)$', 'arm_upper_{s},arm_lower_{s}', 'upper and lower ball joints'),
    (r'^brake_(?P<s>\w\w)$', 'knuckle_{s}', 'disc on the hub, caliper bolted to the knuckle'),
    (r'^shock_(?P<s>\w\w)$', 'frame,arm_lower_{s}', 'upper eye on the frame, lower eye on the lower A-arm'),
    (r'^toe_link_(?P<s>\w\w)$', 'frame,knuckle_{s}', 'rod ends on the frame and the knuckle'),
    (r'^sway_bar$', 'frame,arm_lower_fl,arm_lower_fr', 'bushings on the frame, drop links to both lower A-arms'),
    (r'^wheel_(?P<s>\w\w)$', 'knuckle_{s}', 'bolted to the hub (four studs)'),
]

# Provenance of the geometry (see spec.py for the codes).
SOURCES = [
    (r'^wheel_', 'BRP+REF', 'tyre and rim sizes from the BRP specification; tread, rim and beadlock design from photographs'),
    (r'^brake_', 'BRP+REP', 'disc diameter from BRP; caliper and carrier shapes representative'),
    (r'^shock_', 'BRP+REP', 'shock model from BRP; dimensions and mounting points representative'),
    (r'^(arm_|knuckle_|toe_link_|sway_bar)', 'REP', 'layout from photographs; pivot points are not factory hard points'),
    (r'^(front|rear)_rack$|^(front|rear)_bumper$|^(front|rear|lower)_fascia$|^(front|rear)_fender_|^side_panel_|^footwell_|^console$|^pod$|^seat$|^handlebar$|^rear_mudguard_',
     'REF', 'outline measured from BRP studio photographs, calibrated on the published dimensions (±10–20 mm)'),
    (r'^headlight_|^taillights$|^display$', 'REF', 'measured from BRP studio photographs'),
    (r'^winch$', 'BRP+REP', 'fitted winch per BRP; drum and motor dimensions representative'),
]
DEFAULT_SOURCE = ('REP', 'representative: mechanically coherent, not factory data')

# Inspection slots on the site (component highlighting). Only the parts
# named here belong to a slot; `True` = labelled while the slot is shown.
FOCUS = {
    'front-suspension': {'arm_upper_fr': True, 'arm_lower_fr': True, 'knuckle_fr': True, 'shock_fr': True,
                         'brake_fr': True},
    'engine': {'crankcase_right': True, 'crankcase_left': False, 'crankshaft': True, 'conrod_front': True,
               'conrod_rear': False, 'piston_front': True, 'piston_rear': False, 'cylinder_front': True,
               'cylinder_rear': False, 'head_front': True, 'head_rear': False, 'camshafts_front': True,
               'camshafts_rear': False, 'valve_cover_front': False, 'valve_cover_rear': False,
               'timing_chains': True, 'stator_cover': False, 'water_pump': False, 'oil_filter': False,
               'starter': False},
    'cvt': {'cvt_cover': True, 'cvt_housing': True, 'primary_clutch': True, 'secondary_clutch': True,
            'cvt_belt': True},
    'driveline': {'gearbox': True, 'output_shaft': True, 'propshaft_front': True, 'propshaft_rear': True,
                  'front_diff': True, 'rear_gearcase': True, 'cv_axle_fl': False, 'cv_axle_fr': True,
                  'cv_axle_rl': False, 'cv_axle_rr': True},
    'breathing': {'airbox': True, 'intake': True, 'exhaust_headers': True, 'muffler': True, 'radiator': True,
                  'cooling_fan': True, 'coolant_hoses': True},
}

GROUP_LABELS = {
    'BODY': 'Bodywork', 'CHASSIS': 'Frame & chassis', 'FRONT_SUSPENSION': 'Front suspension & brakes',
    'REAR_SUSPENSION': 'Rear suspension & brakes', 'WHEELS': 'Wheels & tyres', 'ENGINE': 'Rotax V-twin engine',
    'TRANSMISSION': 'CVT & gearbox', 'DRIVETRAIN': 'Driveline', 'EXHAUST': 'Exhaust', 'ELECTRICAL': 'Lighting & electrical',
}


def gl(v):
    """Blender axes -> glTF axes (x, z, -y)."""
    return [round(v[0], 5), round(v[2], 5), round(-v[1], 5)]


def _match(table, cid):
    for pat, *rest in table:
        m = re.search(pat, cid)
        if m:
            return m, rest
    return None, None


def relationship(cid):
    m, rest = _match(MOUNTS, cid)
    if m is None:
        raise KeyError(f'no assembly relationship for component {cid!r}')
    mounts, joint = rest
    g = {k: v for k, v in m.groupdict().items() if v}
    return mounts.format(**g), joint


def source(cid):
    m, rest = _match(SOURCES, cid)
    return tuple(rest) if m else DEFAULT_SOURCE


def finalize(ctx):
    parts = ctx['parts']
    focus_of = {cid: (slot, lab) for slot, members in FOCUS.items() for cid, lab in members.items()}
    unknown = [cid for cid in focus_of if cid not in parts]
    if unknown and len(parts) > 90:   # full build: every slot member must exist
        raise KeyError(f'focus slots name missing components: {unknown}')

    root = ctx['root']
    root['explode'] = 0.0
    root['model'] = 'Can-Am Outlander XT-P 1000R (2025) - visual reconstruction'
    root['units'] = 'metres; glTF +Y up, +X vehicle forward, +Z vehicle right; origin on the ground between the axles'
    root['accuracy'] = ('Visual reconstruction from BRP published dimensions and studio photographs. '
                        'Not factory CAD. Engine internals, frame and suspension hard points are representative.')
    for g, e in ctx['G'].items():
        e['group'] = g
        e['label'] = GROUP_LABELS[g]

    rows = []
    for cid, p in parts.items():
        e = p['obj']
        loc = e.matrix_world.translation.copy()
        ex = Vector(p['explode'])
        mounts, joint = relationship(cid)
        missing = [m for m in mounts.split(',') if m and m not in parts]
        if missing and len(parts) > 90:
            raise KeyError(f'{cid} mounts to unknown components {missing}')
        src, note = source(cid)
        slot, focus_label = focus_of.get(cid, ('', False))
        meta = dict(component=cid, label=p['label'], group=p['group'], layer=p['layer'], delay=round(p['delay'], 3),
                    focus=slot, focus_label=bool(focus_label), origin=gl(loc), exploded=gl(loc + ex), explode=gl(ex),
                    mounts_to=mounts, joint=joint, source=src, source_note=note)
        for k, v in meta.items():
            e[k] = v
        p['meta'] = meta
        rows.append(meta)
        _drive(e, root, ex)
    ctx['manifest'] = rows
    print(f'[explode] {len(rows)} components: metadata, relationships and explode drivers set')
    return rows


def _drive(e, root, offset):
    """delta_location[i] = VEHICLE['explode'] * offset[i] (simple expression: no Python needed)."""
    for i in range(3):
        if abs(offset[i]) < 1e-9:
            continue
        fc = e.driver_add('delta_location', i)
        d = fc.driver
        d.type = 'SCRIPTED'
        var = d.variables.new()
        var.name = 'explode'
        var.type = 'SINGLE_PROP'
        var.targets[0].id_type = 'OBJECT'
        var.targets[0].id = root
        var.targets[0].data_path = '["explode"]'
        d.expression = f'explode * {offset[i]:.5f}'
        for m in list(fc.modifiers):
            fc.modifiers.remove(m)


def pose(ctx, f):
    """Exploded pose f (0 = assembled, 1 = fully exploded)."""
    root = ctx['root']
    root['explode'] = float(f)
    # drivers are evaluated on the next depsgraph update; mirror the value on
    # the original data too so scripts that read matrix_world see the pose
    for p in ctx['parts'].values():
        p['obj'].delta_location = Vector(p['explode']) * float(f)
    root.update_tag()
    bpy.context.view_layer.update()


def write_manifest(ctx, path):
    import json
    import os
    rows = ctx.get('manifest') or []
    groups = {}
    for r in rows:
        groups.setdefault(r['group'], []).append(r['component'])
    doc = {
        'model': ctx['root']['model'],
        'units': ctx['root']['units'],
        'accuracy': ctx['root']['accuracy'],
        'hierarchy': {'VEHICLE': {g: groups.get(g, []) for g in ctx['G']}},
        'components': rows,
    }
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, 'w') as fh:
        json.dump(doc, fh, indent=1, ensure_ascii=False)
    print('[explode] manifest', path)

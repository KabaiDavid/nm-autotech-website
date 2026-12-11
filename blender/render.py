"""Studio preview renders (Cycles, CPU) for visual inspection.

Used by build.py (--render DIR). Views are named; orthographic views use
the same framing as BRP's studio reference images so they can be
overlaid on them.
"""
import math
import bpy
from mathutils import Vector

V = Vector

VIEWS = {
    # name: (location, target, lens_mm or ortho_scale, ortho?)
    'hero': ((3.15, 2.55, 1.30), (0.05, 0.0, 0.50), 50, False),
    'hero_rear': ((-3.0, -2.6, 1.55), (-0.05, 0.0, 0.52), 50, False),
    'low': ((2.2, 1.6, 0.35), (0.3, 0.1, 0.45), 32, False),
    'side': ((0.0, -8.0, 0.65), (0.0, 0.0, 0.65), 2.62, True),
    'front': ((8.0, 0.0, 0.65), (0.0, 0.0, 0.65), 1.62, True),
    'back': ((-8.0, 0.0, 0.65), (0.0, 0.0, 0.65), 1.62, True),
    'top': ((0.0, 0.0, 8.0), (0.0, 0.0, 0.0), 2.62, True),
    'wheel': ((1.35, 1.55, 0.55), (0.671, 0.504, 0.343), 50, False),
    'engine': ((0.75, 1.15, 0.95), (-0.06, 0.04, 0.58), 40, False),
    'engine_r': ((0.55, -1.2, 0.95), (-0.06, -0.02, 0.58), 40, False),
    'exploded': ((4.6, 3.9, 2.6), (0.0, 0.0, 0.7), 40, False),
}


def _look(obj, loc, target, up=(0, 0, 1)):
    d = (V(target) - V(loc)).normalized()
    if abs(d.dot(V(up))) > 0.999:
        up = (1, 0, 0)
    obj.location = loc
    obj.rotation_euler = d.to_track_quat('-Z', 'Y' if abs(d.z) < 0.999 else 'X').to_euler()


def setup(bg=(0.80, 0.80, 0.80), floor=True, samples=48, res=(1280, 800)):
    sc = bpy.context.scene
    sc.render.engine = 'CYCLES'
    sc.cycles.device = 'CPU'
    sc.cycles.samples = samples
    sc.cycles.use_adaptive_sampling = True
    sc.cycles.use_denoising = True
    try:
        sc.cycles.denoiser = 'OPENIMAGEDENOISE'
    except Exception:
        pass
    sc.cycles.max_bounces = 6
    sc.render.resolution_x, sc.render.resolution_y = res
    sc.render.resolution_percentage = 100
    sc.render.film_transparent = False
    # Khronos PBR Neutral keeps paint hues (the site uses three.js NeutralToneMapping)
    try:
        sc.view_settings.view_transform = 'Khronos PBR Neutral'
    except TypeError:
        sc.view_settings.view_transform = 'AgX'

    world = bpy.data.worlds.get('Studio') or bpy.data.worlds.new('Studio')
    world.use_nodes = True
    bgn = world.node_tree.nodes['Background']
    bgn.inputs['Color'].default_value = (*bg, 1)
    bgn.inputs['Strength'].default_value = 0.30
    sc.world = world

    def area(name, loc, target, power, size, color=(1, 1, 1)):
        if name in bpy.data.objects:
            return
        L = bpy.data.lights.new(name, 'AREA')
        L.energy = power
        L.size = size
        L.color = color
        o = bpy.data.objects.new(name, L)
        sc.collection.objects.link(o)
        _look(o, loc, target)
        o['preview_only'] = True

    area('_key', (3.0, 3.2, 4.2), (0, 0, 0.5), 900, 3.0)
    area('_fill', (-1.5, -4.0, 2.5), (0, 0, 0.6), 300, 4.0, (0.92, 0.96, 1.0))
    area('_rim', (-4.2, 1.8, 2.8), (0, 0, 0.8), 600, 2.5)
    area('_top', (0.0, 0.0, 5.0), (0, 0, 0), 250, 5.0)

    if floor and '_floor' not in bpy.data.objects:
        me = bpy.data.meshes.new('_floor')
        s = 30
        me.from_pydata([(-s, -s, 0), (s, -s, 0), (s, s, 0), (-s, s, 0)], [], [(0, 1, 2, 3)])
        o = bpy.data.objects.new('_floor', me)
        sc.collection.objects.link(o)
        m = bpy.data.materials.new('_floor')
        m.use_nodes = True
        b = m.node_tree.nodes['Principled BSDF']
        b.inputs['Base Color'].default_value = (*bg, 1)
        b.inputs['Roughness'].default_value = 0.6
        me.materials.append(m)
        o['preview_only'] = True
        o.is_shadow_catcher = False

    if '_cam' not in bpy.data.objects:
        cam = bpy.data.objects.new('_cam', bpy.data.cameras.new('_cam'))
        sc.collection.objects.link(cam)
        cam['preview_only'] = True
        sc.camera = cam
    return sc.camera


def render(views, out_dir, res=(1280, 800), samples=48):
    cam = setup(samples=samples, res=res)
    sc = bpy.context.scene
    paths = []
    for name in views:
        loc, target, lens, ortho = VIEWS[name]
        cd = cam.data
        if ortho:
            cd.type = 'ORTHO'
            cd.ortho_scale = lens
            if name == 'top':
                cam.location = loc
                cam.rotation_euler = (0, 0, -math.pi / 2)
            else:
                _look(cam, loc, target)
        else:
            cd.type = 'PERSP'
            cd.lens = lens
            _look(cam, loc, target)
        cd.clip_start = 0.05
        cd.clip_end = 100
        path = f'{out_dir}/{name}.png'
        sc.render.filepath = path
        bpy.ops.render.render(write_still=True)
        paths.append(path)
    return paths


def cleanup():
    for o in list(bpy.data.objects):
        if o.get('preview_only'):
            bpy.data.objects.remove(o, do_unlink=True)

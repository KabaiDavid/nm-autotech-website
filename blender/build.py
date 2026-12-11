"""Build the Can-Am Outlander XT-P 1000R model in Blender.

  blender -b --factory-startup --python blender/build.py -- [options]

Options
  --only a,b      build only these modules (fast iteration)
  --render DIR    write preview renders (Cycles) to DIR
  --views a,b     which preview views (see render.VIEWS)
  --samples N     render samples (default 48)
  --explode F     pose the exploded view (0..1) before rendering
  --save PATH     .blend output (default blender/canam-outlander-1000r.blend)
  --export PATH   GLB output (default build/canam-outlander-1000r.raw.glb)
  --no-save / --no-export
  --check PATH    geometry QA (interference, floating parts, mesh hygiene) → JSON
  --detail a:b    locate the contacts between mesh pairs (comma separated)
"""
import argparse
import importlib
import os
import sys
import time

import bpy

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
if HERE not in sys.path:
    sys.path.insert(0, HERE)

from outlander import geo, mats  # noqa: E402

GROUPS = ['BODY', 'CHASSIS', 'FRONT_SUSPENSION', 'REAR_SUSPENSION', 'WHEELS',
          'ENGINE', 'TRANSMISSION', 'DRIVETRAIN', 'EXHAUST', 'ELECTRICAL']
MODULES = ['wheels', 'suspension', 'chassis', 'engine', 'transmission', 'drivetrain',
           'exhaust', 'cooling', 'body', 'electrical']


def args():
    argv = sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else []
    p = argparse.ArgumentParser()
    p.add_argument('--only', default='')
    p.add_argument('--render', default='')
    p.add_argument('--views', default='hero,side')
    p.add_argument('--samples', type=int, default=48)
    p.add_argument('--res', default='1280x800')
    p.add_argument('--explode', type=float, default=0.0)
    p.add_argument('--save', default=os.path.join(HERE, 'canam-outlander-1000r.blend'))
    p.add_argument('--export', default=os.path.join(ROOT, 'build', 'canam-outlander-1000r.raw.glb'))
    p.add_argument('--no-save', action='store_true')
    p.add_argument('--no-export', action='store_true')
    p.add_argument('--check', default='')
    p.add_argument('--detail', default='', help="locate contacts of mesh pairs: 'a:b,c:d'")
    p.add_argument('--stats', default='', help='print vertex/face counts of objects whose name contains any of these (comma separated)')
    return p.parse_args(argv)


def reset():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    sc = bpy.context.scene
    sc.unit_settings.system = 'METRIC'
    sc.unit_settings.scale_length = 1.0
    sc.unit_settings.length_unit = 'METERS'


def build(only):
    t0 = time.time()
    M = mats.build()
    print(f'[build] materials + textures {time.time() - t0:.1f}s')
    root = geo.empty('VEHICLE')
    root.empty_display_size = 0.3
    G = {g: geo.empty(g, root) for g in GROUPS}
    ctx = {'M': M, 'G': G, 'root': root, 'parts': {}}
    for name in MODULES:
        if only and name not in only:
            continue
        path = os.path.join(HERE, 'outlander', name + '.py')
        if not os.path.exists(path):
            print(f'[build] (skip {name}: not written yet)')
            continue
        t = time.time()
        mod = importlib.import_module('outlander.' + name)
        mod.build(ctx)
        print(f'[build] {name:13s} {time.time() - t:5.1f}s')
    return ctx


def main():
    a = args()
    reset()
    only = [s for s in a.only.split(',') if s]
    ctx = build(only)
    from outlander import explode
    explode.finalize(ctx)
    if not only:
        explode.write_manifest(ctx, os.path.join(HERE, 'canam-outlander-1000r.hierarchy.json'))
    if a.explode:
        explode.pose(ctx, a.explode)
    bpy.context.view_layer.update()
    if a.check:
        import check
        check.run(a.check)
    if a.detail:
        import check
        check.detail(a.detail)
    if a.stats:
        keys = [k for k in a.stats.split(',') if k]
        for ob in sorted(bpy.data.objects, key=lambda o: o.name):
            if ob.type == 'MESH' and any(k in ob.name for k in keys):
                print(f'[stats] {ob.name:32s} verts {len(ob.data.vertices):7d} faces {len(ob.data.polygons):7d} mods {[m.type for m in ob.modifiers]}')
    if a.render:
        import render
        os.makedirs(a.render, exist_ok=True)
        w, h = (int(v) for v in a.res.split('x'))
        render.render([v for v in a.views.split(',') if v], a.render, res=(w, h), samples=a.samples)
        render.cleanup()
    if a.explode:
        explode.pose(ctx, 0.0)
    if not a.no_save and not only:
        # texture paths relative to the .blend so the file opens anywhere
        start = os.path.dirname(os.path.abspath(a.save))
        for img in bpy.data.images:
            if img.filepath_raw and os.path.isabs(img.filepath_raw):
                img.filepath_raw = bpy.path.relpath(img.filepath_raw, start=start)
        bpy.ops.wm.save_as_mainfile(filepath=a.save, compress=True, relative_remap=False)
        print('[build] saved', a.save, f'({os.path.getsize(a.save) / 2**20:.1f} MiB)')
    if not a.no_export and not only:
        from outlander import export
        export.glb(ctx, a.export)


if __name__ == '__main__':
    main()

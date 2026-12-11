"""glTF 2.0 (GLB) export of the assembled model.

The saved .blend keeps every modifier (bevels, solidify, subdivision,
weighted normals) live and editable. For the GLB the evaluated meshes are
baked, degenerate faces left by bevels and boolean cuts are dissolved, and
the scene is written with:

  * metres, +Y up, vehicle facing +X (glTF axes; three.js ready);
  * the VEHICLE / group / component / mesh node hierarchy, named;
  * component metadata as node extras (see explode.py);
  * Principled BSDF materials as glTF PBR (metallic-roughness, normal maps,
    clearcoat, emissive strength, KHR_texture_transform tiling);
  * no animation, cameras or lights; the model in its assembled pose.

Optimisation (geometry compression, WebP textures) happens afterwards in
scripts/model.mjs.
"""
import json
import os
import struct
import time

import bmesh
import bpy

from . import explode, geo

ZERO_AREA = 1e-10


def _bake_all():
    meshes = [o for o in bpy.data.objects if o.type == 'MESH']
    for o in meshes:
        if o.modifiers:
            geo.bake(o)
    return meshes


def _clean(meshes):
    """Remove degenerate geometry left by bevels and boolean cuts, and
    triangulate n-gons (MikkTSpace tangents need tris/quads; the .blend keeps
    its n-gons). Zero-area faces cover nothing, so nothing visible changes."""
    removed, left = 0, []
    for o in meshes:
        bm = bmesh.new()
        bm.from_mesh(o.data)
        n0 = len(bm.faces)
        bmesh.ops.dissolve_degenerate(bm, dist=1e-6, edges=bm.edges[:])
        removed += n0 - len(bm.faces)
        ngons = [f for f in bm.faces if len(f.verts) > 4]
        if ngons:
            bmesh.ops.triangulate(bm, faces=ngons, quad_method='BEAUTY', ngon_method='BEAUTY')
        slivers = [f for f in bm.faces if f.calc_area() < ZERO_AREA]
        if slivers:
            removed += len(slivers)
            bmesh.ops.delete(bm, geom=slivers, context='FACES_ONLY')
        loose = [e for e in bm.edges if not e.link_faces]
        if loose:
            bmesh.ops.delete(bm, geom=loose, context='EDGES')
        loose = [v for v in bm.verts if not v.link_faces]
        if loose:
            bmesh.ops.delete(bm, geom=loose, context='VERTS')
        bad = sum(1 for f in bm.faces if f.calc_area() < ZERO_AREA)
        if bad:
            left.append((o.name, bad))
        bm.to_mesh(o.data)
        bm.free()
        o.data.update()
    return removed, left


def _glb_summary(path):
    with open(path, 'rb') as fh:
        data = fh.read()
    n = struct.unpack_from('<I', data, 12)[0]
    doc = json.loads(data[20:20 + n])
    tris = 0
    for m in doc.get('meshes', []):
        for prim in m['primitives']:
            if 'indices' in prim:
                tris += doc['accessors'][prim['indices']]['count'] // 3
    return dict(bytes=len(data), nodes=len(doc.get('nodes', [])), meshes=len(doc.get('meshes', [])),
                materials=len(doc.get('materials', [])), textures=len(doc.get('textures', [])),
                images=len(doc.get('images', [])), triangles=tris, extensions=doc.get('extensionsUsed', []))


def glb(ctx, path):
    t0 = time.time()
    explode.pose(ctx, 0.0)
    meshes = _bake_all()
    removed, left = _clean(meshes)
    print(f'[export] baked {len(meshes)} meshes; dissolved {removed} degenerate faces'
          + (f'; still degenerate: {left}' if left else ''))
    # nothing but the model goes out
    for o in list(bpy.data.objects):
        if o.type in ('CAMERA', 'LIGHT') or o.name.startswith('_'):
            bpy.data.objects.remove(o)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    bpy.ops.export_scene.gltf(
        filepath=path,
        export_format='GLB',
        use_selection=False,
        export_yup=True,
        export_apply=False,          # already baked above
        export_extras=True,
        export_animations=False,
        export_cameras=False,
        export_lights=False,
        export_texcoords=True,
        export_normals=True,
        export_tangents=True,         # normal maps: ship MikkTSpace tangents (portable shading)
        export_materials='EXPORT',
        export_image_format='AUTO',
        export_vertex_color='NONE',
        export_attributes=False,
    )
    s = _glb_summary(path)
    print(f"[export] {path}: {s['bytes'] / 2**20:.1f} MiB, {s['nodes']} nodes, {s['meshes']} meshes, "
          f"{s['triangles']:,} triangles, {s['materials']} materials, {s['textures']} textures "
          f"({time.time() - t0:.1f}s); extensions {s['extensions']}")
    return s

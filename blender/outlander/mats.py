"""PBR materials with generated, tileable texture maps.

Every material is a Principled BSDF built so the glTF exporter maps it
1:1: base colour, an ORM image (G = roughness, B = metallic) through a
Separate Color node, a tangent-space normal map, optional clearcoat,
emission and alpha. Texture tiling uses a Mapping node, exported as
KHR_texture_transform.
"""
import os
import bpy
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
TEX_DIR = os.path.normpath(os.path.join(HERE, '..', 'textures'))
N = 512


def srgb(hex_or_rgb):
    if isinstance(hex_or_rgb, str):
        h = hex_or_rgb.lstrip('#')
        rgb = [int(h[i:i + 2], 16) / 255 for i in (0, 2, 4)]
    else:
        rgb = list(hex_or_rgb)
    lin = [c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4 for c in rgb]
    return (*lin, 1.0)


# ── procedural, periodic noise ────────────────────────────────────────
def _noise(seed, lo, hi, aniso=(1.0, 1.0), n=N):
    rng = np.random.default_rng(seed)
    white = rng.standard_normal((n, n))
    fy = np.fft.fftfreq(n)[:, None] * n
    fx = np.fft.fftfreq(n)[None, :] * n
    r = np.sqrt((fx / aniso[0]) ** 2 + (fy / aniso[1]) ** 2)
    mask = np.exp(-(r / hi) ** 2) * (1 - np.exp(-(r / max(lo, 1e-3)) ** 2))
    h = np.real(np.fft.ifft2(np.fft.fft2(white) * mask))
    h -= h.mean()
    return h / (np.abs(h).max() + 1e-9)


def _normal_from_height(h, strength):
    dx = (np.roll(h, -1, axis=1) - np.roll(h, 1, axis=1)) * 0.5 * strength
    dy = (np.roll(h, -1, axis=0) - np.roll(h, 1, axis=0)) * 0.5 * strength
    nz = np.ones_like(h)
    l = np.sqrt(dx * dx + dy * dy + nz * nz)
    return np.stack([-dx / l, -dy / l, nz / l], axis=-1) * 0.5 + 0.5


def _save(name, rgb):
    path = os.path.join(TEX_DIR, name + '.png')
    img = bpy.data.images.get(name) or bpy.data.images.new(name, N, N, alpha=False)
    rgba = np.concatenate([np.clip(rgb, 0, 1), np.ones(rgb.shape[:2] + (1,))], axis=-1).astype(np.float32)
    img.pixels.foreach_set(rgba.ravel())
    img.filepath_raw = path
    img.file_format = 'PNG'
    img.save()
    img.colorspace_settings.name = 'Non-Color'
    return img


HEIGHTS = {
    # name: (seed, lo, hi, aniso, normal strength)
    'plastic_grain': (11, 30, 120, (1, 1), 9.0),
    'brushed': (12, 0.5, 90, (0.03, 1.0), 6.0),
    'powdercoat': (13, 3, 22, (1, 1), 7.0),
    'rubber': (14, 40, 200, (1, 1), 4.0),
    'vinyl': (15, 14, 60, (1, 1), 10.0),
    'cast': (16, 20, 140, (1, 1), 8.0),
    'paint_flake': (17, 60, 240, (1, 1), 1.2),
    'tread': (18, 25, 160, (1, 1), 6.0),
}


def build_textures():
    os.makedirs(TEX_DIR, exist_ok=True)
    maps = {}
    for name, (seed, lo, hi, an, st) in HEIGHTS.items():
        h = _noise(seed, lo, hi, an)
        if name == 'vinyl':
            h = 1 - np.abs(h) * 2  # ridged → cell-like grain
        if name == 'powdercoat':
            h = np.tanh(h * 1.5)
        maps[name] = _save('N_' + name, _normal_from_height(h, st))
    smudge = _noise(21, 1, 6)
    speck = _noise(22, 60, 220)
    maps['smudge'] = smudge
    maps['speck'] = speck
    return maps


def _orm(name, rough, metal, var, maps):
    r = np.clip(rough + var * (0.75 * maps['smudge'] + 0.25 * maps['speck']), 0.03, 1.0)
    rgb = np.stack([np.ones_like(r), r, np.full_like(r, metal)], axis=-1)
    return _save('ORM_' + name, rgb)


# ── material factory ──────────────────────────────────────────────────
def material(name, maps, *, color, rough=0.5, metal=0.0, var=0.05, normal=None, nstrength=0.6, tile=0.12,
             coat=0.0, coat_rough=0.08, emission=None, emit=0.0, alpha=1.0, transmission=0.0, ior=1.5):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    nodes, links = nt.nodes, nt.links
    bsdf = nodes['Principled BSDF']
    bsdf.inputs['Base Color'].default_value = srgb(color)
    bsdf.inputs['Metallic'].default_value = metal
    bsdf.inputs['Roughness'].default_value = rough
    bsdf.inputs['IOR'].default_value = ior
    if coat > 0:
        bsdf.inputs['Coat Weight'].default_value = coat
        bsdf.inputs['Coat Roughness'].default_value = coat_rough
    if emission is not None:
        bsdf.inputs['Emission Color'].default_value = srgb(emission)
        bsdf.inputs['Emission Strength'].default_value = emit
    if transmission > 0:
        bsdf.inputs['Transmission Weight'].default_value = transmission
    if alpha < 1.0:
        bsdf.inputs['Alpha'].default_value = alpha
        m.surface_render_method = 'BLENDED'

    uv = nodes.new('ShaderNodeTexCoord')
    mp = nodes.new('ShaderNodeMapping')
    s = 1.0 / tile * 0.25  # box UVs are 0.25 m per unit
    mp.inputs['Scale'].default_value = (s, s, 1)
    links.new(uv.outputs['UV'], mp.inputs['Vector'])

    if var > 0 or True:
        orm = nodes.new('ShaderNodeTexImage')
        orm.image = _orm(name, rough, metal, var, maps)
        orm.image.colorspace_settings.name = 'Non-Color'
        sep = nodes.new('ShaderNodeSeparateColor')
        links.new(mp.outputs['Vector'], orm.inputs['Vector'])
        links.new(orm.outputs['Color'], sep.inputs['Color'])
        links.new(sep.outputs['Green'], bsdf.inputs['Roughness'])
        links.new(sep.outputs['Blue'], bsdf.inputs['Metallic'])
    if normal:
        tex = nodes.new('ShaderNodeTexImage')
        tex.image = maps[normal]
        tex.image.colorspace_settings.name = 'Non-Color'
        nm = nodes.new('ShaderNodeNormalMap')
        nm.inputs['Strength'].default_value = nstrength
        links.new(mp.outputs['Vector'], tex.inputs['Vector'])
        links.new(tex.outputs['Color'], nm.inputs['Color'])
        links.new(nm.outputs['Normal'], bsdf.inputs['Normal'])
    return m


def build():
    maps = build_textures()
    M = {}

    def add(key, **kw):
        M[key] = material('M_' + key, maps, **kw)

    # Bodywork
    add('paint_mineral_grey', color='#3a3d41', rough=0.42, metal=0.35, var=0.06, normal='paint_flake', nstrength=0.25, tile=0.05, coat=0.6, coat_rough=0.12)
    add('paint_orange', color='#f07f16', rough=0.32, metal=0.0, var=0.05, normal='powdercoat', nstrength=0.15, tile=0.08, coat=0.5, coat_rough=0.1)
    add('plastic_black', color='#141516', rough=0.62, var=0.08, normal='plastic_grain', nstrength=0.55, tile=0.06)
    add('plastic_black_gloss', color='#0b0c0d', rough=0.22, var=0.05, normal='paint_flake', nstrength=0.1, tile=0.08, coat=0.3)
    add('plastic_dark_grey', color='#26282b', rough=0.55, var=0.07, normal='plastic_grain', nstrength=0.5, tile=0.06)
    add('seat_vinyl', color='#121213', rough=0.5, var=0.1, normal='vinyl', nstrength=0.7, tile=0.05)
    add('stitch_orange', color='#e8791a', rough=0.6, normal='plastic_grain', nstrength=0.3, tile=0.02)
    # Chassis & running gear
    add('powder_black', color='#101112', rough=0.4, metal=0.15, var=0.08, normal='powdercoat', nstrength=0.35, tile=0.06, coat=0.15)
    add('rubber_tyre', color='#141414', rough=0.86, var=0.06, normal='rubber', nstrength=0.6, tile=0.05)
    add('rubber_tread', color='#111111', rough=0.9, var=0.08, normal='tread', nstrength=0.5, tile=0.05)
    add('rubber_hose', color='#101010', rough=0.62, var=0.06, normal='rubber', nstrength=0.4, tile=0.04)
    add('alu_machined', color='#c9ccd0', rough=0.22, metal=1.0, var=0.05, normal='brushed', nstrength=0.35, tile=0.08)
    add('alu_cast', color='#6e7276', rough=0.52, metal=1.0, var=0.08, normal='cast', nstrength=0.45, tile=0.06)
    add('alu_black', color='#1a1b1d', rough=0.35, metal=0.9, var=0.06, normal='brushed', nstrength=0.25, tile=0.08)
    add('wheel_black', color='#0f1011', rough=0.44, metal=0.0, var=0.06, normal='powdercoat', nstrength=0.2, tile=0.05, coat=0.25, coat_rough=0.2)
    add('steel_brushed', color='#b4b7ba', rough=0.3, metal=1.0, var=0.06, normal='brushed', nstrength=0.3, tile=0.06)
    add('steel_chrome', color='#e4e6e8', rough=0.06, metal=1.0, var=0.02)
    add('steel_dark', color='#3c3e41', rough=0.38, metal=1.0, var=0.08, normal='brushed', nstrength=0.25, tile=0.05)
    add('fox_body', color='#d8d4cc', rough=0.25, metal=1.0, var=0.05, normal='brushed', nstrength=0.25, tile=0.05)
    add('fox_spring', color='#f07f16', rough=0.3, metal=0.2, var=0.05, normal='powdercoat', nstrength=0.2, tile=0.05, coat=0.4)
    add('caliper', color='#1d1e20', rough=0.35, metal=0.6, var=0.06, normal='cast', nstrength=0.3, tile=0.05)
    add('heat_shield', color='#c4c6c8', rough=0.35, metal=1.0, var=0.08, normal='brushed', nstrength=0.4, tile=0.06)
    add('belt', color='#1b1b1b', rough=0.75, var=0.05, normal='rubber', nstrength=0.4, tile=0.03)
    # Lighting & electrical
    add('lens_clear', color='#d9dde2', rough=0.04, alpha=0.18)
    add('led_white', color='#ffffff', rough=0.3, emission='#ffffff', emit=6.0)
    add('led_amber', color='#ff9a1f', rough=0.3, emission='#ff8c00', emit=2.0)
    add('led_red', color='#a0000a', rough=0.25, emission='#ff1020', emit=3.0)
    add('reflector_red', color='#8a0008', rough=0.2, coat=0.6)
    add('reflector_amber', color='#d97a00', rough=0.2, coat=0.6)
    add('headlight_inner', color='#202326', rough=0.12, metal=1.0)
    add('display', color='#05070a', rough=0.08, emission='#1a2a33', emit=0.6, coat=1.0, coat_rough=0.02)
    add('copper', color='#b87333', rough=0.35, metal=1.0)
    return M

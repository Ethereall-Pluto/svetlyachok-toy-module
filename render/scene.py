"""Blender scene for «Світлячок» renders.

Usage: blender -b -P scene.py -- MODE OUT [W H SAMPLES]
MODE: board | hero | exploded | led0 | led1 | led2 | dark
  board     - bare PCB, 3/4 view, LEDs on
  hero      - closed firefly enclosure, studio light, LEDs on
  exploded  - enclosure split into layers, studio light, LEDs off
  dark      - closed enclosure, dim light, all LEDs off   (animation base, EXR)
  ledN      - closed enclosure, dim light, only LED N on  (animation pass, EXR)
Units: 1 Blender unit = 1 mm (lights tuned for that scale).
"""
import json
import math
import os
import sys

import bpy
import mathutils
from mathutils import Vector

WRL = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'build', 'board.wrl')
argv = sys.argv[sys.argv.index('--') + 1:]
MODE, OUT = argv[0], argv[1]
W, H, SAMPLES = (int(argv[2]), int(argv[3]), int(argv[4])) if len(argv) > 4 else (1600, 1000, 128)

LED_XY = [(-7.5, 11.5), (0.0, 11.5), (7.5, 11.5)]   # KiCad (x-15, 15-y)
BTN_XY = (9.5, -10.0)
LED_COLOR = (1.0, 0.72, 0.12)
SPLIT_Z = 0.9          # body splits right above the PCB top
FLOOR_Z = -12.0
EXPLODE = {'top': 30.0, 'board': 10.0, 'bottom': -10.0, 'battery': -30.0, 'lid': -46.0}

bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.preferences.addon_enable(module='io_scene_x3d')
scene = bpy.context.scene


# ---------- materials ----------

def principled(name, color, rough=0.5, metal=0.0, **extra):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    b = m.node_tree.nodes['Principled BSDF']
    b.inputs['Base Color'].default_value = (*color, 1)
    b.inputs['Roughness'].default_value = rough
    b.inputs['Metallic'].default_value = metal
    for k, v in extra.items():
        b.inputs[k].default_value = v
    return m


def wood(name, light, dark, scale=0.12, rough=0.42):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    n, ln = nt.nodes, nt.links
    b = n['Principled BSDF']
    tc = n.new('ShaderNodeTexCoord')
    mp = n.new('ShaderNodeMapping')
    mp.inputs['Scale'].default_value = (1.0, 0.18, 1.0)   # grain runs along Y (body length)
    wave = n.new('ShaderNodeTexWave')
    wave.wave_type = 'RINGS'
    wave.inputs['Scale'].default_value = scale
    wave.inputs['Distortion'].default_value = 4.0
    wave.inputs['Detail'].default_value = 3.0
    noise = n.new('ShaderNodeTexNoise')
    noise.inputs['Scale'].default_value = 2.5
    noise.inputs['Detail'].default_value = 8.0
    mix = n.new('ShaderNodeMix')
    mix.data_type = 'FLOAT'
    mix.inputs['Factor'].default_value = 0.25
    ramp = n.new('ShaderNodeValToRGB')
    ramp.color_ramp.elements[0].position = 0.15
    ramp.color_ramp.elements[0].color = (*dark, 1)
    ramp.color_ramp.elements[1].position = 0.85
    ramp.color_ramp.elements[1].color = (*light, 1)
    bump = n.new('ShaderNodeBump')
    bump.inputs['Strength'].default_value = 0.08
    ln.new(tc.outputs['Object'], mp.inputs['Vector'])
    ln.new(mp.outputs['Vector'], wave.inputs['Vector'])
    ln.new(mp.outputs['Vector'], noise.inputs['Vector'])
    ln.new(wave.outputs['Fac'], mix.inputs['A'])
    ln.new(noise.outputs['Fac'], mix.inputs['B'])
    ln.new(mix.outputs['Result'], ramp.inputs['Fac'])
    ln.new(ramp.outputs['Color'], b.inputs['Base Color'])
    ln.new(mix.outputs['Result'], bump.inputs['Height'])
    ln.new(bump.outputs['Normal'], b.inputs['Normal'])
    b.inputs['Roughness'].default_value = rough
    b.inputs['Coat Weight'].default_value = 0.25     # water-based lacquer
    b.inputs['Coat Roughness'].default_value = 0.35
    return m


M_BEECH = wood('beech', (0.72, 0.48, 0.27), (0.52, 0.31, 0.15), scale=0.25)
M_BIRCH = wood('birch', (0.86, 0.70, 0.48), (0.70, 0.52, 0.32), scale=0.3)
M_WALNUT = wood('walnut', (0.36, 0.22, 0.13), (0.20, 0.11, 0.06), scale=0.2)
def frosted(name):
    """Thin frosted acrylic, single surface: translucent so the LEDs inside light it up."""
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    n, ln = m.node_tree.nodes, m.node_tree.links
    n.remove(n['Principled BSDF'])
    tr = n.new('ShaderNodeBsdfTranslucent')
    tr.inputs['Color'].default_value = (1.0, 0.94, 0.80, 1)
    see = n.new('ShaderNodeBsdfTransparent')
    gl = n.new('ShaderNodeBsdfGlossy')
    gl.inputs['Roughness'].default_value = 0.18
    a = n.new('ShaderNodeMixShader')
    a.inputs['Fac'].default_value = 0.12
    b = n.new('ShaderNodeMixShader')
    b.inputs['Fac'].default_value = 0.08
    ln.new(tr.outputs[0], a.inputs[1])
    ln.new(see.outputs[0], a.inputs[2])
    ln.new(a.outputs[0], b.inputs[1])
    ln.new(gl.outputs[0], b.inputs[2])
    ln.new(b.outputs[0], n['Material Output'].inputs['Surface'])
    return m


M_LANTERN = frosted('lantern')
M_EYE = principled('eye', (0.02, 0.02, 0.025), rough=0.15, **{'Coat Weight': 0.6})
M_FLOOR = principled('floor', (0.74, 0.71, 0.67), rough=0.7)
M_STEEL = principled('steel', (0.75, 0.75, 0.76), rough=0.3, metal=1.0)
M_AAA = principled('aaa', (0.08, 0.25, 0.55), rough=0.35)
M_AAA_CAP = principled('aaa_cap', (0.8, 0.8, 0.8), rough=0.25, metal=1.0)


def led_material(on):
    m = principled('led_lens_on' if on else 'led_lens_off', (1.0, 0.93, 0.7), rough=0.3)
    if on:
        b = m.node_tree.nodes['Principled BSDF']
        b.inputs['Emission Color'].default_value = (*LED_COLOR, 1)
        b.inputs['Emission Strength'].default_value = 120.0
    return m


# ---------- PCB ----------

def import_board():
    before = set(bpy.data.objects)
    bpy.ops.import_scene.x3d(filepath=WRL, axis_forward='Y', axis_up='Z')
    objs = [o for o in bpy.data.objects if o not in before and o.type == 'MESH']
    for o in objs:          # VRML materials -> nicer Principled values
        for m in o.data.materials:
            if not m:
                continue
            b = m.node_tree.nodes.get('Principled BSDF') if m.use_nodes else None
            if b is None:
                continue
            if m.name.startswith(('PIN', 'MET')):
                b.inputs['Metallic'].default_value = 1.0
                b.inputs['Roughness'].default_value = 0.25
            elif m.name.startswith('Shape'):
                b.inputs['Roughness'].default_value = 0.35
    return objs


def led_lens_objects(objs):
    """White plastic meshes that sit on each LED pad pair (the lens/body of the 0805 model)."""
    lenses = [[], [], []]
    for o in objs:
        if not any(m and m.name.startswith('PLASTIC-WHITE') for m in o.data.materials):
            continue
        bb = [o.matrix_world @ Vector(c) for c in o.bound_box]
        c = sum(bb, Vector()) / 8
        for i, (x, y) in enumerate(LED_XY):
            if abs(c.x - x) < 1.3 and abs(c.y - y) < 1.3 and c.z > 0.8:
                lenses[i].append(o)
    assert all(lenses), 'LED lens meshes not found'
    return lenses


def jst_housing():
    """KiCad 7 ships no 3D model for JST PH S2B-PH-SM4-TB; a simple stand-in from the F.Fab outline."""
    m = principled('jst', (0.93, 0.91, 0.84), rough=0.45)
    h = box('jst_body', (11.0, 1.05, 0.8 + 2.3), (6.1, 7.9, 4.6))
    h.data.materials.append(m)
    hole = box('jst_mouth', (14.0, 1.05, 0.8 + 2.4), (0.3, 5.2, 2.6))
    hole.data.materials.append(principled('jst_mouth', (0.03, 0.03, 0.03), rough=0.8))
    for y in (-2.35, 4.35):
        t = box('jst_tab', (12.5, y, 0.9), (1.2, 2.6, 0.2))
        t.data.materials.append(M_STEEL)
    return [h, hole]


def set_led_states(lenses, states, lights):
    on, off = led_material(True), led_material(False)
    for i, objs in enumerate(lenses):
        for o in objs:
            o.data.materials.clear()
            o.data.materials.append(on if states[i] else off)
        lights[i].hide_render = not states[i]


def add_led_lights():
    lights = []
    for x, y in LED_XY:
        d = bpy.data.lights.new('led', 'POINT')
        d.energy = 12000.0
        d.color = LED_COLOR
        d.shadow_soft_size = 0.5
        o = bpy.data.objects.new('led_light', d)
        o.location = (x, y, 2.6)
        scene.collection.objects.link(o)
        lights.append(o)
    return lights


# ---------- enclosure ----------

def ellipsoid(name, center, radii, mat, segs=96):
    bpy.ops.mesh.primitive_uv_sphere_add(segments=segs, ring_count=segs // 2, location=center)
    o = bpy.context.object
    o.name = name
    o.scale = radii
    bpy.ops.object.transform_apply(scale=True)
    bpy.ops.object.shade_smooth()
    o.data.materials.append(mat)
    return o


def box(name, center, size):
    bpy.ops.mesh.primitive_cube_add(location=center)
    o = bpy.context.object
    o.name = name
    o.scale = [s / 2 for s in size]
    bpy.ops.object.transform_apply(scale=True)
    return o


def boolean(target, cutter, op):
    mod = target.modifiers.new('bool', 'BOOLEAN')
    mod.operation = op
    mod.object = cutter
    mod.solver = 'EXACT'
    bpy.context.view_layer.objects.active = target
    bpy.ops.object.modifier_apply(modifier=mod.name)


def remove(o):
    bpy.data.objects.remove(o, do_unlink=True)


def split(obj, z):
    """Return (top, bottom) halves of obj cut by the plane at height z."""
    bottom = obj.copy()
    bottom.data = obj.data.copy()
    scene.collection.objects.link(bottom)
    cut_lo = box('cut_lo', (0, 0, z - 100), (400, 400, 200))
    cut_hi = box('cut_hi', (0, 0, z + 100), (400, 400, 200))
    boolean(obj, cut_lo, 'DIFFERENCE')
    boolean(bottom, cut_hi, 'DIFFERENCE')
    remove(cut_lo)
    remove(cut_hi)
    return obj, bottom


def build_enclosure():
    """Concept enclosure: beech body, frosted abdomen 'lantern' over the LED row, walnut head."""
    floor_cut = box('floor_cut', (0, 0, FLOOR_Z - 50), (400, 400, 100))

    body = ellipsoid('body', (0, -10, 0), (26, 30, 16), M_BEECH)
    lantern_full = ellipsoid('lantern_full', (0, 17, 1), (19, 15, 12), M_LANTERN)
    boolean(body, lantern_full, 'DIFFERENCE')
    cavity = box('cavity', (0, 0, -4.0), (32, 32, 10.0))      # PCB pocket + battery bay below it
    boolean(body, cavity, 'DIFFERENCE')
    remove(cavity)
    btn_hole = bpy.ops.mesh.primitive_cylinder_add(radius=6.0, depth=30, location=(*BTN_XY, 12))
    btn_hole = bpy.context.object
    boolean(body, btn_hole, 'DIFFERENCE')
    remove(btn_hole)
    boolean(body, floor_cut, 'DIFFERENCE')

    lantern = lantern_full
    lantern.name = 'lantern'
    boolean(lantern, floor_cut, 'DIFFERENCE')

    head = ellipsoid('head', (0, -42, 3), (12.5, 12, 12), M_WALNUT)
    boolean(head, floor_cut, 'DIFFERENCE')
    remove(floor_cut)

    parts = {'head': [head]}
    for side in (-1, 1):
        eye = ellipsoid('eye', (side * 6.5, -51.5, 7), (3.2, 3.2, 3.2), M_EYE, segs=32)
        base, tip_at = Vector((side * 4.5, -44.0, 13.0)), Vector((side * 9.0, -52.0, 24.0))
        bpy.ops.mesh.primitive_cylinder_add(radius=1.6, depth=(tip_at - base).length,
                                            location=(base + tip_at) / 2)
        ant = bpy.context.object
        ant.rotation_euler = (tip_at - base).to_track_quat('Z', 'Y').to_euler()
        bpy.ops.object.shade_smooth()
        ant.data.materials.append(M_WALNUT)
        tip = ellipsoid('ant_tip', tuple(tip_at), (3, 3, 3), M_BIRCH, segs=32)
        parts['head'] += [eye, ant, tip]

    cap = bpy.ops.mesh.primitive_cylinder_add(radius=5.4, depth=5, location=(*BTN_XY, 14.0))
    cap = bpy.context.object
    bev = cap.modifiers.new('bevel', 'BEVEL')
    bev.width = 1.5
    bev.segments = 6
    bpy.ops.object.shade_smooth()
    cap.data.materials.append(M_WALNUT)

    return body, lantern, parts, cap


def battery_pack(z):
    objs = []
    for i in (-1, 0, 1):
        bpy.ops.mesh.primitive_cylinder_add(radius=5.25, depth=44.5, location=(i * 10.8, -6, z),
                                            rotation=(math.radians(90), 0, 0))
        c = bpy.context.object
        bpy.ops.object.shade_smooth()
        c.data.materials.append(M_AAA)
        bpy.ops.mesh.primitive_cylinder_add(radius=1.8, depth=1.2, location=(i * 10.8, -6 + 22.85, z),
                                            rotation=(math.radians(90), 0, 0))
        bpy.context.object.data.materials.append(M_AAA_CAP)
        objs += [c, bpy.context.object]
    return objs


def bottom_lid(z):
    lid = ellipsoid('lid', (0, -6, z), (20, 27, 1.5), M_BIRCH, segs=64)
    bpy.ops.mesh.primitive_cylinder_add(radius=2.6, depth=1.0, location=(0, -6, z + 1.6))
    screw = bpy.context.object
    screw.data.materials.append(M_STEEL)
    bpy.ops.mesh.primitive_cube_add(location=(0, -6, z + 2.1))
    slot = bpy.context.object
    slot.scale = (2.2, 0.35, 0.3)
    slot.data.materials.append(M_EYE)
    return [lid, screw, slot]


# ---------- stage ----------

def floor(z):
    bpy.ops.mesh.primitive_plane_add(size=3000, location=(0, 0, z))
    f = bpy.context.object
    f.data.materials.append(M_FLOOR)
    return f


def area(name, loc, target, size, energy, color=(1, 1, 1)):
    d = bpy.data.lights.new(name, 'AREA')
    d.size = size
    d.energy = energy
    d.color = color
    o = bpy.data.objects.new(name, d)
    o.location = loc
    scene.collection.objects.link(o)
    direction = Vector(target) - Vector(loc)
    o.rotation_euler = direction.to_track_quat('-Z', 'Y').to_euler()
    return o


def studio(scale=1.0):
    area('key', (-140, -120, 180), (0, 0, 0), 160, 6.0e6 * scale, (1.0, 0.96, 0.9))
    area('fill', (170, -40, 90), (0, 0, 0), 200, 2.0e6 * scale, (0.9, 0.95, 1.0))
    area('rim', (40, 200, 120), (0, 0, 0), 120, 3.0e6 * scale)
    w = bpy.data.worlds.new('w')
    w.use_nodes = True
    w.node_tree.nodes['Background'].inputs['Color'].default_value = (0.9, 0.9, 0.92, 1)
    w.node_tree.nodes['Background'].inputs['Strength'].default_value = 0.15 * scale
    scene.world = w


def camera(loc, target, lens=85):
    d = bpy.data.cameras.new('cam')
    d.lens = lens
    d.clip_start = 1
    d.clip_end = 5000
    o = bpy.data.objects.new('cam', d)
    o.location = loc
    o.rotation_euler = (Vector(target) - Vector(loc)).to_track_quat('-Z', 'Y').to_euler()
    scene.collection.objects.link(o)
    scene.camera = o
    return o


def render_settings(exr):
    scene.render.engine = 'CYCLES'
    scene.cycles.device = 'CPU'
    scene.cycles.samples = SAMPLES
    scene.cycles.use_denoising = False
    scene.cycles.max_bounces = 8
    scene.cycles.sample_clamp_indirect = 3.0
    scene.cycles.transmission_bounces = 8
    scene.render.resolution_x = W
    scene.render.resolution_y = H
    scene.render.film_transparent = False
    if exr:
        scene.view_settings.view_transform = 'Standard'
        scene.render.image_settings.file_format = 'OPEN_EXR'
        scene.render.image_settings.color_depth = '32'
    else:
        scene.view_settings.view_transform = 'AgX'
        scene.view_settings.look = 'AgX - Medium High Contrast'
        scene.render.image_settings.file_format = 'PNG'


# ---------- modes ----------

board = import_board()
board += jst_housing()
lenses = led_lens_objects(board)
lights = add_led_lights()

if MODE == 'board':
    set_led_states(lenses, (1, 1, 1), lights)
    floor(-0.9)
    studio(0.25)
    camera((-48, -78, 70), (0, 0, 0), lens=70)
    render_settings(False)
else:
    body, lantern, parts, cap = build_enclosure()
    floor(FLOOR_Z if MODE != 'exploded' else EXPLODE['lid'] - 2)
    if MODE == 'exploded':
        set_led_states(lenses, (0, 0, 0), lights)
        top, bottom = split(body, SPLIT_Z)
        ltop, lbottom = split(lantern, SPLIT_Z)
        for o in [top, ltop, cap] :
            o.location.z += EXPLODE['top']
        for o in [bottom, lbottom]:
            o.location.z += EXPLODE['bottom']
        roots = set()
        for o in board:
            while o.parent:
                o = o.parent
            roots.add(o)
        for o in roots:
            o.location.z += EXPLODE['board']
        for o in lights:
            o.location.z += EXPLODE['board']
        for o in parts['head']:
            o.location.z += EXPLODE['bottom']
        battery_pack(EXPLODE['battery'])
        bottom_lid(EXPLODE['lid'])
        studio(0.35)
        camera((190, -230, 150), (0, -8, -6), lens=80)
        render_settings(False)
    elif MODE == 'hero':
        set_led_states(lenses, (1, 1, 1), lights)
        studio(0.12)
        camera((150, -118, 100), (0, -12, 2), lens=60)
        render_settings(False)
    else:   # dark / ledN: animation passes
        states = {'dark': (0, 0, 0), 'led0': (1, 0, 0), 'led1': (0, 1, 0), 'led2': (0, 0, 1)}[MODE]
        set_led_states(lenses, states, lights)
        studio(0.035)
        cam = camera((150, -118, 100), (0, -12, -7), lens=60)
        render_settings(True)
        # where the button cap lands on screen, for the overlay
        from bpy_extras.object_utils import world_to_camera_view
        bpy.context.view_layer.update()
        p = world_to_camera_view(scene, cam, Vector((*BTN_XY, 16.5)))
        json.dump({'button_uv': [p.x, 1 - p.y]}, open(OUT + '.json', 'w'))

scene.render.filepath = OUT
bpy.ops.render.render(write_still=True)
print('WROTE', OUT)

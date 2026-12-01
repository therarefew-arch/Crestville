"""Renders every machine part in Tinker Row as a standalone sprite.

Each part is fully modelled (gear teeth, tube filament, resistor bands, chip legs...) and
rendered twice: clean (the new part from your tray) and burnt (the broken part you
pull out of a droid: charred, with glowing cracks). Curios are rare antiques you find
hidden inside droids. They're clues in the story.

Output: web/assets/parts/<name>.png, <name>_burnt.png, parts.json
"""
import json
import math
import os
import random
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bpy  # noqa: E402
import bmesh  # noqa: E402
from bpy_extras.object_utils import world_to_camera_view  # noqa: E402
from mathutils import Vector  # noqa: E402

from common import (OUT, area_light, assign, bevel, box, ceramic, cone, curve_tube, cyl,  # noqa: E402
                    emit, glass, group, metal, paint, plastic, reset, rounded_rect_mesh,
                    shadow_catcher, smooth, sphere, torus, worn_paint, render, boolean, _principled)

PX = 220                      # pixels per Blender unit
IMG_W, IMG_H = 240, 300
VIEW = Vector((-0.12, 0.2, -1.0)).normalized()
CAM_CENTER = Vector((0.02, -0.04, 0.0))

ONLY = [a for a in sys.argv if a.startswith("only=")]
ONLY = ONLY[0][5:].split(",") if ONLY else None

# ------------------------------------------------------------ materials
BRASS = lambda: metal("Brass", (0.78, 0.56, 0.24), 0.28)
OLDBRASS = lambda: metal("OldBrass", (0.62, 0.44, 0.2), 0.42, 0.18)
STEEL = lambda: metal("Steel", (0.62, 0.63, 0.65), 0.3)
CHROME = lambda: metal("Chrome", (0.86, 0.87, 0.9), 0.08, 0.05)
ZINC = lambda: metal("Zinc", (0.7, 0.72, 0.68), 0.35, 0.15)
COPPER = lambda: metal("Copper", (0.85, 0.42, 0.25), 0.25)
GOLD = lambda: metal("Gold", (0.95, 0.7, 0.3), 0.16, 0.06)
TIN = lambda: metal("Tin", (0.78, 0.78, 0.8), 0.22)
DARKSTEEL = lambda: metal("DarkSteel", (0.22, 0.22, 0.24), 0.38)


def band_mat(name, base, band, axis, lo, hi, rough=0.3, metal_band=False):
    """Painted surface with a stripe where object coordinate <axis> is in [lo, hi]."""
    m, nt, b = _principled(name)
    tc = nt.nodes.new("ShaderNodeTexCoord")
    sep = nt.nodes.new("ShaderNodeSeparateXYZ")
    nt.links.new(tc.outputs["Object"], sep.inputs[0])
    a = nt.nodes.new("ShaderNodeMath"); a.operation = "GREATER_THAN"; a.inputs[1].default_value = lo
    c = nt.nodes.new("ShaderNodeMath"); c.operation = "LESS_THAN"; c.inputs[1].default_value = hi
    idx = "XYZ".index(axis)
    nt.links.new(sep.outputs[idx], a.inputs[0])
    nt.links.new(sep.outputs[idx], c.inputs[0])
    mul = nt.nodes.new("ShaderNodeMath"); mul.operation = "MULTIPLY"
    nt.links.new(a.outputs[0], mul.inputs[0]); nt.links.new(c.outputs[0], mul.inputs[1])
    mix = nt.nodes.new("ShaderNodeMix"); mix.data_type = "RGBA"
    mix.inputs[6].default_value = (*base, 1)
    mix.inputs[7].default_value = (*band, 1)
    nt.links.new(mul.outputs[0], mix.inputs[0])
    nt.links.new(mix.outputs[2], b.inputs["Base Color"])
    b.inputs["Roughness"].default_value = rough
    b.inputs["Coat Weight"].default_value = 0.4
    if metal_band:
        nt.links.new(mul.outputs[0], b.inputs["Metallic"])
    return m


def flat(o):
    """Flat shading plus weighted normals: clean on n-gon caps (gears) where smooth shading goes lumpy."""
    for p in o.data.polygons:
        p.use_smooth = False
    o.modifiers.new("WN", "WEIGHTED_NORMAL").keep_sharp = True
    return o


# ------------------------------------------------------------ parts
# Every part is built lying in the XY plane, resting on z=0, roughly inside
# x in [-0.36, 0.36] and y in [-0.5, 0.5].

def gear_mesh(name, teeth, r_out, r_root, thick, hole=0.0):
    bm = bmesh.new()
    pts = []
    for i in range(teeth):
        a0 = 2 * math.pi * i / teeth
        step = 2 * math.pi / teeth
        for frac, r in ((0.0, r_root), (0.18, r_out), (0.45, r_out), (0.63, r_root)):
            a = a0 + step * frac
            pts.append((r * math.cos(a), r * math.sin(a)))
    vs = [bm.verts.new((x, y, 0)) for x, y in pts]
    f = bm.faces.new(vs)
    ext = bmesh.ops.extrude_face_region(bm, geom=[f])
    for v in ext["geom"]:
        if isinstance(v, bmesh.types.BMVert):
            v.co.z = thick
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    o = bpy.data.objects.new(name, me)
    bpy.context.collection.objects.link(o)
    if hole:
        bpy.ops.mesh.primitive_cylinder_add(radius=hole, depth=thick * 3, location=(0, 0, thick / 2), vertices=32)
        boolean(o, bpy.context.object)
    return o


def part_gear():
    objs = []
    g = gear_mesh("BigGear", 14, 0.33, 0.28, 0.075, hole=0.05)
    for i in range(5):
        a = 2 * math.pi * i / 5 + 0.3
        bpy.ops.mesh.primitive_cylinder_add(radius=0.065, depth=0.3, location=(0.165 * math.cos(a), 0.165 * math.sin(a), 0), vertices=32)
        boolean(g, bpy.context.object)
    bevel(g, 0.008, 2); flat(g); assign(g, BRASS())
    g.location = (-0.03, -0.17, 0)
    objs.append(g)
    hub = cyl(0.085, 0.05, (-0.03, -0.17, 0.095), mat=BRASS(), bev=0.012)
    objs.append(hub)
    objs.append(cyl(0.045, 0.16, (-0.03, -0.17, 0.08), mat=STEEL(), bev=0.008))
    g2 = gear_mesh("SmallGear", 10, 0.18, 0.145, 0.06, hole=0.035)
    bevel(g2, 0.006, 2); flat(g2); assign(g2, STEEL())
    g2.location = (0.14, 0.3, 0.0)
    g2.rotation_euler.z = 0.15
    objs.append(g2)
    objs.append(cyl(0.05, 0.04, (0.14, 0.3, 0.075), mat=STEEL(), bev=0.01))
    for a in range(3):  # set screws on the big hub
        ang = a * 2.1
        objs.append(cyl(0.012, 0.02, (-0.03 + 0.065 * math.cos(ang), -0.17 + 0.065 * math.sin(ang), 0.125), mat=DARKSTEEL(), bev=0.003))
    return objs


def part_tube():
    objs = []
    z = 0.16
    env = cyl(0.15, 0.5, (0, 0.06, z), rot=(math.pi / 2, 0, 0), mat=glass("TubeGlass", (0.95, 0.97, 1.0)), bev=0)
    objs.append(env)
    objs.append(sphere(0.15, (0, 0.31, z), glass("TubeGlass"), scale=(1, 0.7, 1)))
    objs.append(cone(0.03, 0.004, 0.06, (0, 0.43, z), rot=(-math.pi / 2, 0, 0), mat=glass("TubeGlass")))
    # mirrored getter coating at the dome
    getter = sphere(0.135, (0, 0.33, z), metal("Getter", (0.75, 0.75, 0.78), 0.05), scale=(1, 0.55, 1))
    bpy.ops.mesh.primitive_cube_add(size=0.4, location=(0, 0.2, z))
    boolean(getter, bpy.context.object)
    objs.append(getter)
    objs.append(box((0.17, 0.34, 0.1), (0, 0.05, z), metal("Plate", (0.2, 0.21, 0.23), 0.5), bev=0.01))
    objs.append(box((0.03, 0.34, 0.16), (0, 0.05, z), metal("Mica", (0.8, 0.8, 0.75), 0.4), bev=0.004))
    objs.append(cyl(0.012, 0.36, (0, 0.05, z + 0.055), rot=(math.pi / 2, 0, 0), mat=emit("Filament", (0.2, 0.9, 1.0), 40), bev=0))
    base = cyl(0.165, 0.17, (0, -0.27, z), rot=(math.pi / 2, 0, 0), mat=plastic("Bakelite", (0.06, 0.04, 0.03), 0.3), bev=0.02)
    objs.append(base)
    objs.append(torus(0.16, 0.012, (0, -0.19, z), rot=(math.pi / 2, 0, 0), mat=OLDBRASS()))
    objs.append(box((0.08, 0.05, 0.08), (0, -0.37, z), plastic("Bakelite"), bev=0.01))
    for i in range(4):
        a = i * math.pi / 2 + math.pi / 4
        objs.append(cyl(0.016, 0.1, (0.09 * math.cos(a), -0.39, z + 0.09 * math.sin(a)), rot=(math.pi / 2, 0, 0), mat=TIN(), bev=0.004))
    return objs


def part_spring():
    pts = []
    turns, n = 7.5, 300
    for i in range(n + 1):
        t = i / n
        a = t * turns * 2 * math.pi
        pts.append((0.15 * math.cos(a), -0.43 + 0.86 * t, 0.17 + 0.15 * math.sin(a)))
    sp = curve_tube("Spring", pts, 0.026, metal("SpringSteel", (0.55, 0.57, 0.62), 0.22))
    hook1 = curve_tube("Hook1", [(0.15, 0.43, 0.17), (0.05, 0.5, 0.25), (-0.06, 0.48, 0.17)], 0.024, metal("SpringSteel", (0.55, 0.57, 0.62), 0.22))
    return [sp, hook1]


def part_bolt():
    objs = []
    z = 0.11
    st = ZINC()
    head = cyl(0.125, 0.11, (0, 0.38, z), rot=(math.pi / 2, 0, 0), mat=st, verts=6, bev=0.012)
    head.rotation_euler.y = math.pi / 6
    objs.append(head)
    objs.append(cyl(0.11, 0.025, (0, 0.31, z), rot=(math.pi / 2, 0, 0), mat=st, bev=0.006))
    objs.append(cyl(0.065, 0.66, (0, 0.0, z), rot=(math.pi / 2, 0, 0), mat=st, bev=0.0))
    for i in range(17):
        y = -0.31 + i * 0.033
        t = torus(0.068, 0.013, (0, y, z), rot=(math.pi / 2 + 0.12, 0, 0), mat=st, maj=40, mino=10)
        objs.append(t)
    nut = cyl(0.12, 0.1, (0, -0.12, z), rot=(math.pi / 2, 0, 0), mat=metal("NutSteel", (0.5, 0.5, 0.52), 0.32), verts=6, bev=0.012)
    nut.rotation_euler.y = math.pi / 6 + 0.2
    objs.append(nut)
    objs.append(cyl(0.135, 0.02, (0, -0.045, z), rot=(math.pi / 2, 0, 0), mat=BRASS(), bev=0.004))
    return objs


def part_capacitor():
    objs = []
    z = 0.155
    sleeve = cyl(0.15, 0.56, (0, 0.04, z), rot=(math.pi / 2, 0, 0),
                 mat=band_mat("CapSleeve", (0.06, 0.16, 0.45), (0.75, 0.78, 0.82), "X", 0.065, 0.135, 0.28), bev=0.03, segs=4)
    objs.append(sleeve)
    top = cyl(0.13, 0.02, (0, 0.325, z), rot=(math.pi / 2, 0, 0), mat=metal("Alu", (0.8, 0.82, 0.84), 0.25), bev=0.004)
    objs.append(top)
    objs.append(box((0.006, 0.004, 0.2), (0, 0.336, z), DARKSTEEL(), bev=0))
    objs.append(box((0.2, 0.004, 0.006), (0, 0.336, z), DARKSTEEL(), bev=0))
    objs.append(torus(0.147, 0.012, (0, 0.27, z), rot=(math.pi / 2, 0, 0), mat=band_mat("CapSleeve2", (0.05, 0.14, 0.4), (0.05, 0.14, 0.4), "X", 9, 9)))
    objs.append(cyl(0.12, 0.03, (0, -0.245, z), rot=(math.pi / 2, 0, 0), mat=rubberm(), bev=0.005))
    for x in (-0.06, 0.06):
        objs.append(curve_tube("Lead", [(x, -0.25, z), (x, -0.38, z - 0.05), (x * 1.4, -0.5, 0.012)], 0.011, TIN()))
    return objs


def rubberm():
    return plastic("Rubber", (0.05, 0.05, 0.05), 0.75)


def part_resistor():
    objs = []
    z = 0.1
    body = plastic("ResBody", (0.82, 0.7, 0.5), 0.4)
    objs.append(cyl(0.075, 0.38, (0, 0, z), rot=(math.pi / 2, 0, 0), mat=body, bev=0.0))
    for y in (-0.19, 0.19):
        objs.append(sphere(0.095, (0, y, z), body, scale=(1, 0.9, 1)))
    cols = [(0.3, 0.14, 0.04), (0.02, 0.02, 0.02), (0.75, 0.06, 0.03), None]
    for y, c in zip((-0.2, -0.1, 0.0, 0.17), cols):
        m = plastic(f"Band{y}", c, 0.35) if c else GOLD()
        r = 0.098 if abs(y) > 0.15 else 0.078
        objs.append(cyl(r, 0.04, (0, y, z), rot=(math.pi / 2, 0, 0), mat=m, bev=0.003))
    for s in (-1, 1):
        objs.append(curve_tube("Lead", [(0, s * 0.27, z), (0, s * 0.4, z - 0.02), (0, s * 0.52, 0.012)], 0.012, TIN()))
    return objs


def part_chip():
    objs = []
    body = box((0.36, 0.78, 0.1), (0, 0, 0.08), plastic("ChipBlack", (0.025, 0.025, 0.03), 0.42), bev=0.012)
    bpy.ops.mesh.primitive_cylinder_add(radius=0.05, depth=0.2, location=(0, 0.39, 0.13), vertices=32)
    boolean(body, bpy.context.object)
    objs.append(body)
    dimple = sphere(0.03, (-0.1, 0.27, 0.135), plastic("ChipDimple", (0.05, 0.05, 0.055), 0.2), scale=(1, 1, 0.2))
    objs.append(dimple)
    lab = plastic("ChipInk", (0.75, 0.75, 0.72), 0.5)
    for i, (w, y) in enumerate(((0.24, 0.1), (0.18, 0.02), (0.22, -0.08), (0.12, -0.16))):
        objs.append(box((w, 0.035, 0.003), (0, y, 0.131), lab, bev=0))
    for i in range(8):
        y = -0.315 + i * 0.09
        for s in (-1, 1):
            objs.append(box((0.07, 0.04, 0.014), (s * 0.21, y, 0.1), TIN(), bev=0.003))
            objs.append(box((0.014, 0.03, 0.09), (s * 0.243, y, 0.055), TIN(), bev=0.003))
    return objs


def part_lens():
    objs = []
    rub = rubberm()
    objs.append(cyl(0.34, 0.09, (0, 0, 0.045), mat=rub, bev=0.02))
    for i in range(60):
        a = 2 * math.pi * i / 60
        objs.append(box((0.03, 0.012, 0.06), (0.345 * math.cos(a), 0.345 * math.sin(a), 0.05), rub, bev=0.004, rot=(0, 0, a + math.pi / 2)))
    objs.append(torus(0.27, 0.035, (0, 0, 0.1), mat=BRASS()))
    objs.append(cyl(0.25, 0.08, (0, 0, 0.09), mat=DARKSTEEL(), bev=0.01))
    objs.append(cyl(0.12, 0.02, (0, 0, 0.11), mat=emit("Iris", (0.1, 0.8, 1.0), 4), bev=0.0))
    objs.append(cyl(0.05, 0.03, (0, 0, 0.115), mat=plastic("Pupil", (0.0, 0.0, 0.0), 0.2), bev=0.0))
    for i in range(8):
        a = 2 * math.pi * i / 8
        objs.append(box((0.11, 0.035, 0.012), (0.17 * math.cos(a), 0.17 * math.sin(a), 0.125), metal("Blade", (0.15, 0.15, 0.17), 0.35), bev=0.002, rot=(0, 0, a + 0.6)))
    g = glass("LensGlass", (0.75, 0.88, 1.0), 0.0, 1.6)
    objs.append(sphere(0.24, (0, 0, 0.1), g, scale=(1, 1, 0.32)))
    for i in range(4):
        a = math.pi / 4 + i * math.pi / 2
        objs.append(cyl(0.018, 0.02, (0.3 * math.cos(a), 0.3 * math.sin(a), 0.1), mat=STEEL(), bev=0.004))
    return objs


def part_battery():
    objs = []
    z = 0.15
    objs.append(cyl(0.145, 0.58, (0, -0.02, z), rot=(math.pi / 2, 0, 0),
                    mat=band_mat("BattSleeve", (0.08, 0.32, 0.16), (0.85, 0.65, 0.2), "Z", 0.06, 0.13, 0.3), bev=0.02, segs=3))
    objs.append(cyl(0.14, 0.1, (0, 0.31, z), rot=(math.pi / 2, 0, 0), mat=COPPER(), bev=0.015))
    objs.append(cyl(0.055, 0.06, (0, 0.38, z), rot=(math.pi / 2, 0, 0), mat=COPPER(), bev=0.012))
    objs.append(cyl(0.13, 0.02, (0, -0.315, z), rot=(math.pi / 2, 0, 0), mat=STEEL(), bev=0.006))
    for i in range(4):
        objs.append(box((0.07, 0.05, 0.02), (0.0, -0.2 + i * 0.065, z + 0.142), emit("ChargeCell", (0.3, 1.0, 0.6), 6 if i < 3 else 0.6), bev=0.006))
    # + and lightning bolt printed on the sleeve top
    ink = plastic("BattInk", (0.95, 0.9, 0.75), 0.4)
    objs.append(box((0.07, 0.018, 0.004), (0, 0.17, z + 0.146), ink, bev=0))
    objs.append(box((0.018, 0.07, 0.004), (0, 0.17, z + 0.146), ink, bev=0))
    pts = [(-0.03, 0.02), (0.03, -0.02), (-0.01, -0.03), (0.04, -0.11), (-0.035, -0.035), (0.0, -0.025)]
    bm = bmesh.new()
    vs = [bm.verts.new((x, y + 0.0, 0)) for x, y in pts]
    bm.faces.new(vs)
    me = bpy.data.meshes.new("Bolt"); bm.to_mesh(me); bm.free()
    bolt = bpy.data.objects.new("BoltInk", me); bpy.context.collection.objects.link(bolt)
    bolt.location = (0, -0.05, z + 0.147); bolt.scale = (1.3, 1.3, 1)
    assign(bolt, plastic("BoltYellow", (1.0, 0.75, 0.1), 0.35))
    objs.append(bolt)
    return objs


def part_toroid():
    objs = []
    z = 0.09
    core = torus(0.22, 0.085, (0, 0.02, z), mat=plastic("Ferrite", (0.08, 0.08, 0.09), 0.5), maj=64, mino=24)
    objs.append(core)
    cop = metal("Winding", (0.88, 0.45, 0.25), 0.18)
    n = 30
    for i in range(n):
        a = 2 * math.pi * i / n
        x, y = 0.22 * math.cos(a), 0.02 + 0.22 * math.sin(a)
        t = torus(0.098, 0.013, (x, y, z), mat=cop, maj=32, mino=8)
        t.rotation_euler = (math.pi / 2, 0, a)
        objs.append(t)
    for s in (-1, 1):
        objs.append(curve_tube("Lead", [(s * 0.1, -0.18, z), (s * 0.12, -0.33, z - 0.04), (s * 0.15, -0.5, 0.012)], 0.013, cop))
    objs.append(cyl(0.11, 0.06, (0, 0.02, 0.03), mat=OLDBRASS(), bev=0.01))
    return objs


def part_fuse():
    objs = []
    z = 0.12
    objs.append(cyl(0.095, 0.5, (0, 0, z), rot=(math.pi / 2, 0, 0), mat=glass("FuseGlass", (0.92, 0.96, 1.0)), bev=0))
    nk = metal("Nickel", (0.78, 0.76, 0.72), 0.16)
    for s in (-1, 1):
        objs.append(cyl(0.105, 0.13, (0, s * 0.28, z), rot=(math.pi / 2, 0, 0), mat=nk, bev=0.02, segs=3))
        objs.append(cyl(0.04, 0.02, (0, s * 0.35, z), rot=(math.pi / 2, 0, 0), mat=nk, bev=0.006))
    pts = []
    for i in range(41):
        t = i / 40
        pts.append((0.02 * math.sin(t * 18), -0.22 + 0.44 * t, z + 0.01 * math.cos(t * 18)))
    objs.append(curve_tube("FuseWire", pts, 0.006, metal("FuseWire", (0.9, 0.75, 0.6), 0.2)))
    objs.append(sphere(0.022, (0, 0, z), TIN(), scale=(1, 1.5, 1)))
    # porcelain clip holder underneath
    objs.append(box((0.28, 0.72, 0.05), (0, 0, 0.025), ceramic("Porcelain", (0.97, 0.97, 0.95), 0.1), bev=0.02))
    for s in (-1, 1):
        objs.append(box((0.24, 0.05, 0.12), (0, s * 0.28, 0.08), metal("ClipBrass", (0.8, 0.6, 0.28), 0.25), bev=0.01))
    return objs


def part_servo():
    objs = []
    body = box((0.4, 0.58, 0.2), (0, -0.04, 0.12), plastic("ServoBlue", (0.07, 0.15, 0.4), 0.35), bev=0.02)
    objs.append(body)
    objs.append(box((0.4, 0.84, 0.03), (0, -0.04, 0.12), plastic("ServoBlue"), bev=0.012))
    for s in (-1, 1):
        for x in (-0.1, 0.1):
            objs.append(cyl(0.022, 0.05, (x, -0.04 + s * 0.375, 0.13), mat=DARKSTEEL(), bev=0.006))
    objs.append(box((0.3, 0.26, 0.004), (0, -0.14, 0.222), plastic("Sticker", (0.85, 0.82, 0.7), 0.5), bev=0))
    objs.append(box((0.22, 0.03, 0.002), (0, -0.09, 0.225), plastic("StickerInk", (0.7, 0.1, 0.05), 0.5), bev=0))
    objs.append(box((0.18, 0.02, 0.002), (0, -0.16, 0.225), plastic("StickerInk2", (0.2, 0.2, 0.2), 0.5), bev=0))
    objs.append(cyl(0.07, 0.05, (0, 0.13, 0.245), mat=plastic("ServoBlue"), bev=0.01))
    horn = plastic("Horn", (0.92, 0.92, 0.9), 0.3)
    objs.append(cyl(0.05, 0.06, (0, 0.13, 0.28), mat=horn, bev=0.01))
    arm = box((0.08, 0.4, 0.025), (0.0, 0.17, 0.3), horn, bev=0.012, rot=(0, 0, 0.5))
    objs.append(arm)
    for d in (-0.15, -0.07, 0.07, 0.15):
        ox, oy = -math.sin(0.5) * d, math.cos(0.5) * d
        objs.append(cyl(0.012, 0.03, (ox, 0.17 + oy, 0.31), mat=plastic("Hole", (0.1, 0.1, 0.1), 0.5), bev=0))
    objs.append(cyl(0.02, 0.02, (0, 0.13, 0.315), mat=STEEL(), bev=0.005))
    cols = [(0.5, 0.25, 0.1), (0.8, 0.1, 0.05), (0.9, 0.7, 0.1)]
    for i, c in enumerate(cols):
        x = -0.025 + 0.025 * i
        objs.append(curve_tube(f"Wire{i}", [(x, -0.33, 0.1), (x * 1.5, -0.42, 0.04), (x * 3 + 0.05, -0.52, 0.02)], 0.012, plastic(f"W{i}", c, 0.4)))
    return objs


def part_led():
    objs = []
    z = 0.13
    epoxy = glass("LEDRed", (1.0, 0.15, 0.1), 0.05, 1.5)
    objs.append(cyl(0.12, 0.26, (0, 0.13, z), rot=(math.pi / 2, 0, 0), mat=epoxy, bev=0))
    objs.append(sphere(0.12, (0, 0.26, z), epoxy, scale=(1, 1.0, 1)))
    objs.append(cyl(0.14, 0.04, (0, -0.01, z), rot=(math.pi / 2, 0, 0), mat=epoxy, bev=0.006))
    objs.append(sphere(0.05, (0, 0.18, z), emit("LEDCore", (1.0, 0.1, 0.05), 12), scale=(1, 1.4, 1)))
    objs.append(box((0.05, 0.12, 0.03), (0.035, 0.08, z), metal("Anvil", (0.6, 0.6, 0.62), 0.25), bev=0.005))
    objs.append(box((0.03, 0.1, 0.02), (-0.035, 0.07, z), metal("Anvil"), bev=0.005))
    objs.append(curve_tube("LegA", [(0.04, 0.0, z), (0.04, -0.2, z - 0.06), (0.04, -0.5, 0.012)], 0.012, TIN()))
    objs.append(curve_tube("LegB", [(-0.04, 0.0, z), (-0.04, -0.12, z - 0.05), (-0.14, -0.22, 0.02), (-0.14, -0.42, 0.012)], 0.012, TIN()))
    return objs


def part_crystal():
    objs = []
    z = 0.15
    cg = glass("Crystal", (0.55, 0.95, 1.0), 0.0, 1.55)
    prism = cyl(0.12, 0.5, (0, 0, z), rot=(math.pi / 2, 0, 0), mat=cg, verts=6, bev=0.006)
    prism.rotation_euler.y = math.pi / 6
    objs.append(prism)
    for s in (-1, 1):
        c = cone(0.12, 0.0, 0.18, (0, s * 0.34, z), rot=(-s * math.pi / 2, 0, 0), mat=cg, verts=6, bev=0.004)
        c.rotation_euler.y = math.pi / 6
        objs.append(c)
    objs.append(cyl(0.03, 0.56, (0, 0, z), rot=(math.pi / 2, 0, 0), mat=emit("CrystalCore", (0.2, 0.95, 1.0), 10), bev=0))
    small = cyl(0.05, 0.2, (0.16, -0.22, 0.08), rot=(math.pi / 2, 0.3, 0.6), mat=cg, verts=6, bev=0.003)
    objs.append(small)
    for y in (-0.16, 0.16):
        objs.append(torus(0.125, 0.025, (0, y, z), rot=(math.pi / 2, 0, 0), mat=BRASS(), maj=48, mino=12))
        objs.append(box((0.3, 0.06, 0.06), (0, y, 0.03), BRASS(), bev=0.012))
        objs.append(cyl(0.02, 0.03, (0.12, y, 0.07), mat=STEEL(), bev=0.005))
        objs.append(cyl(0.02, 0.03, (-0.12, y, 0.07), mat=STEEL(), bev=0.005))
    return objs


def part_piston():
    objs = []
    z = 0.17
    objs.append(cyl(0.165, 0.24, (0, 0.27, z), rot=(math.pi / 2, 0, 0), mat=CHROME(), bev=0.02))
    for y in (0.34, 0.3, 0.26):
        objs.append(torus(0.163, 0.007, (0, y, z), rot=(math.pi / 2, 0, 0), mat=DARKSTEEL(), maj=64, mino=8))
    objs.append(cyl(0.04, 0.36, (0, 0.21, z), rot=(0, math.pi / 2, 0), mat=STEEL(), bev=0.006))
    rod = box((0.075, 0.5, 0.05), (0, -0.07, z), metal("Forged", (0.45, 0.46, 0.48), 0.45), bev=0.015)
    objs.append(rod)
    objs.append(torus(0.1, 0.035, (0, -0.33, z), mat=metal("Forged"), maj=48, mino=16))
    objs.append(cyl(0.065, 0.06, (0, -0.33, z), mat=metal("Bearing", (0.75, 0.62, 0.35), 0.2), bev=0.005))
    for x in (-0.12, 0.12):
        objs.append(cyl(0.025, 0.08, (x, -0.33, z + 0.01), mat=DARKSTEEL(), verts=6, bev=0.005))
    return objs


def part_magnet():
    objs = []
    red = worn_paint("MagnetRed", (0.7, 0.05, 0.04), (0.6, 0.6, 0.62), wear=0.7)
    t = torus(0.2, 0.08, (0, 0.08, 0.08), mat=red, maj=64, mino=24)
    bpy.ops.mesh.primitive_cube_add(size=1, location=(0, -0.42, 0.08))
    bpy.context.object.scale = (1, 1, 1)
    boolean(t, bpy.context.object)
    objs.append(t)
    for s in (-1, 1):
        objs.append(cyl(0.08, 0.26, (s * 0.2, -0.05, 0.08), rot=(math.pi / 2, 0, 0), mat=red, bev=0))
        objs.append(cyl(0.081, 0.13, (s * 0.2, -0.24, 0.08), rot=(math.pi / 2, 0, 0), mat=CHROME(), bev=0.012))
    ink = plastic("MagInk", (0.95, 0.95, 0.9), 0.4)
    objs.append(box((0.06, 0.012, 0.004), (-0.2, -0.24, 0.162), ink, bev=0))
    objs.append(box((0.012, 0.06, 0.004), (0.2, -0.24, 0.162), ink, bev=0))
    objs.append(box((0.06, 0.012, 0.004), (0.2, -0.24, 0.162), ink, bev=0))
    # stray iron filings stuck to the poles
    random.seed(4)
    fil = DARKSTEEL()
    for i in range(14):
        s = random.choice((-1, 1))
        objs.append(box((0.008, 0.035, 0.008), (s * 0.2 + random.uniform(-0.08, 0.08), -0.33 - random.uniform(0, 0.08), 0.02),
                        fil, bev=0, rot=(0, 0, random.uniform(0, 3))))
    return objs


# ------------------------------------------------------------ curios
def curio_watch():
    objs = []
    g = GOLD()
    objs.append(cyl(0.28, 0.08, (0, -0.06, 0.05), mat=g, bev=0.03, segs=5))
    objs.append(torus(0.275, 0.022, (0, -0.06, 0.09), mat=g))
    objs.append(cyl(0.255, 0.01, (0, -0.06, 0.09), mat=ceramic("Enamel", (0.97, 0.95, 0.9), 0.1), bev=0))
    ink = plastic("WatchInk", (0.05, 0.05, 0.06), 0.3)
    for i in range(12):
        a = 2 * math.pi * i / 12
        L = 0.05 if i % 3 == 0 else 0.03
        objs.append(box((0.012, L, 0.004), (0.21 * math.sin(a), -0.06 + 0.21 * math.cos(a), 0.096), ink, bev=0, rot=(0, 0, -a)))
    objs.append(box((0.016, 0.14, 0.004), (0.035, -0.06 + 0.06, 0.1), metal("Blued", (0.1, 0.15, 0.45), 0.2), bev=0, rot=(0, 0, -0.5)))
    objs.append(box((0.012, 0.19, 0.004), (-0.07, -0.06 - 0.06, 0.104), metal("Blued"), bev=0, rot=(0, 0, 0.9)))
    objs.append(cyl(0.018, 0.012, (0, -0.06, 0.106), mat=metal("Blued"), bev=0))
    objs.append(sphere(0.255, (0, -0.06, 0.09), glass("WatchGlass"), scale=(1, 1, 0.12)))
    objs.append(cyl(0.035, 0.07, (0, 0.24, 0.05), rot=(math.pi / 2, 0, 0), mat=g, bev=0.008))
    for i in range(10):
        objs.append(cyl(0.037, 0.004, (0, 0.215 + i * 0.006, 0.05), rot=(math.pi / 2, 0, 0), mat=g, bev=0))
    objs.append(torus(0.07, 0.016, (0, 0.33, 0.04), mat=g))
    chain = []
    for i in range(9):
        y = 0.4 + i * 0.03
        x = 0.05 * math.sin(i * 0.7)
        chain.append(torus(0.018, 0.006, (x, y, 0.012), rot=(0, (math.pi / 2) * (i % 2), 0), mat=g, maj=16, mino=6))
    objs += chain
    return objs


def curio_key():
    objs = []
    b = OLDBRASS()
    objs.append(torus(0.12, 0.03, (0, 0.3, 0.035), mat=b))
    for i in range(4):
        a = i * math.pi / 2 + math.pi / 4
        objs.append(torus(0.05, 0.018, (0.11 * math.cos(a), 0.3 + 0.11 * math.sin(a), 0.03), mat=b, maj=32, mino=10))
    objs.append(sphere(0.04, (0, 0.3, 0.04), GOLD()))
    objs.append(cyl(0.032, 0.62, (0, -0.07, 0.035), rot=(math.pi / 2, 0, 0), mat=b, bev=0.004))
    for y in (0.15, 0.11):
        objs.append(torus(0.04, 0.012, (0, y, 0.035), rot=(math.pi / 2, 0, 0), mat=b, maj=24, mino=8))
    for dx, dy, w, h in ((0.07, -0.3, 0.09, 0.03), (0.06, -0.35, 0.07, 0.03), (0.08, -0.4, 0.11, 0.035)):
        objs.append(box((w, h, 0.05), (dx, dy, 0.03), b, bev=0.006))
    return objs


def curio_compass():
    objs = []
    b = BRASS()
    objs.append(cyl(0.29, 0.1, (0, -0.04, 0.05), mat=b, bev=0.03, segs=4))
    objs.append(cyl(0.255, 0.01, (0, -0.04, 0.095), mat=ceramic("Card", (0.92, 0.86, 0.7), 0.3), bev=0))
    ink = plastic("CompInk", (0.15, 0.08, 0.05), 0.35)
    for i in range(16):
        a = 2 * math.pi * i / 16
        L = 0.06 if i % 4 == 0 else 0.03
        objs.append(box((0.01, L, 0.003), (0.21 * math.sin(a), -0.04 + 0.21 * math.cos(a), 0.101), ink, bev=0, rot=(0, 0, -a)))
    star = []
    for i in range(4):
        a = i * math.pi / 2
        c = cone(0.03, 0.0, 0.16, (0.08 * math.sin(a), -0.04 + 0.08 * math.cos(a), 0.102), rot=(0, 0, 0), mat=ink, verts=4)
        c.rotation_euler = (-math.pi / 2, 0, -a)
        c.scale = (1, 0.25, 1)
        star.append(c)
    objs += star
    nd_r = plastic("NeedleRed", (0.8, 0.06, 0.04), 0.3)
    nd_w = plastic("NeedleWhite", (0.95, 0.95, 0.92), 0.3)
    for col, s in ((nd_r, 1), (nd_w, -1)):
        c = cone(0.035, 0.0, 0.2, (0.0, -0.04 + s * 0.1, 0.112), mat=col, verts=4)
        c.rotation_euler = (-s * math.pi / 2, 0, 0.35 * -s * 0 + 0.0)
        c.scale = (1, 0.35, 1)
        objs.append(c)
    for o in objs[-2:]:
        o.rotation_euler.z = 0.35
    objs.append(cyl(0.02, 0.02, (0, -0.04, 0.12), mat=b, bev=0.004))
    objs.append(sphere(0.255, (0, -0.04, 0.1), glass("CompGlass"), scale=(1, 1, 0.13)))
    objs.append(cyl(0.05, 0.06, (0, 0.27, 0.05), mat=b, bev=0.01))
    objs.append(torus(0.06, 0.016, (0, 0.33, 0.06), rot=(math.pi / 2, 0, 0), mat=b))
    return objs


def curio_medal():
    objs = []
    rib = band_mat("Ribbon", (0.55, 0.05, 0.08), (0.95, 0.85, 0.55), "X", -0.025, 0.025, 0.55)
    r = box((0.22, 0.42, 0.02), (0, 0.18, 0.02), rib, bev=0.005)
    objs.append(r)
    for s in (-1, 1):
        objs.append(box((0.1, 0.06, 0.02), (s * 0.06, 0.4, 0.02), rib, bev=0.005, rot=(0, 0, s * 0.6)))
    objs.append(box((0.24, 0.05, 0.03), (0, -0.04, 0.04), GOLD(), bev=0.01))
    bronze = metal("Bronze", (0.7, 0.42, 0.22), 0.3)
    star = gear_mesh("Star", 8, 0.22, 0.14, 0.04)
    bevel(star, 0.012, 2); flat(star); assign(star, bronze)
    star.location = (0, -0.28, 0.03)
    objs.append(star)
    objs.append(cyl(0.11, 0.04, (0, -0.28, 0.08), mat=GOLD(), bev=0.012))
    objs.append(cyl(0.07, 0.01, (0, -0.28, 0.1), mat=paint("MedalEnamel", (0.05, 0.2, 0.55), 0.2), bev=0))
    objs.append(sphere(0.025, (0, -0.28, 0.105), GOLD()))
    return objs


# ------------------------------------------------------------ fault
def fault_core():
    objs = []
    random.seed(7)
    bpy.ops.mesh.primitive_ico_sphere_add(radius=0.22, subdivisions=5, location=(0, 0.0, 0.2))
    core = bpy.context.object
    tex = bpy.data.textures.new("Char", "VORONOI")
    tex.noise_scale = 0.12
    d = core.modifiers.new("Disp", "DISPLACE")
    d.texture = tex
    d.strength = 0.04
    for p in core.data.polygons:
        p.use_smooth = True
    m, nt, b = _principled("Charred")
    tc = nt.nodes.new("ShaderNodeTexCoord")
    vor = nt.nodes.new("ShaderNodeTexVoronoi")
    vor.feature = "DISTANCE_TO_EDGE"
    vor.inputs["Scale"].default_value = 9
    nt.links.new(tc.outputs["Object"], vor.inputs["Vector"])
    ramp = nt.nodes.new("ShaderNodeValToRGB")
    ramp.color_ramp.elements[0].position = 0.0
    ramp.color_ramp.elements[0].color = (1, 1, 1, 1)
    ramp.color_ramp.elements[1].position = 0.06
    ramp.color_ramp.elements[1].color = (0, 0, 0, 1)
    nt.links.new(vor.outputs["Distance"], ramp.inputs["Fac"])
    b.inputs["Base Color"].default_value = (0.03, 0.025, 0.02, 1)
    b.inputs["Roughness"].default_value = 0.8
    b.inputs["Emission Color"].default_value = (1.0, 0.25, 0.04, 1)
    em = nt.nodes.new("ShaderNodeMath"); em.operation = "MULTIPLY"; em.inputs[1].default_value = 14
    nt.links.new(ramp.outputs["Color"], em.inputs[0])
    nt.links.new(em.outputs[0], b.inputs["Emission Strength"])
    assign(core, m)
    objs.append(core)
    sock = cyl(0.26, 0.09, (0, 0, 0.045), mat=worn_paint("Scorched", (0.08, 0.07, 0.06), (0.62, 0.44, 0.2), wear=0.55), bev=0.02)
    objs.append(sock)
    for i in range(6):
        a = 2 * math.pi * i / 6
        p = box((0.05, 0.16, 0.05), (0.2 * math.cos(a), 0.2 * math.sin(a), 0.12), OLDBRASS(), bev=0.01, rot=(0, 0, a + math.pi / 2))
        p.rotation_euler.x = 0.0
        objs.append(p)
    # snapped wires
    objs.append(curve_tube("W1", [(0.2, 0.28, 0.06), (0.25, 0.42, 0.04), (0.34, 0.5, 0.012)], 0.016, plastic("WireRed", (0.6, 0.05, 0.03), 0.4)))
    objs.append(curve_tube("W2", [(-0.2, 0.25, 0.06), (-0.27, 0.38, 0.03), (-0.2, 0.46, 0.012)], 0.016, plastic("WireYel", (0.8, 0.6, 0.05), 0.4)))
    objs.append(sphere(0.02, (-0.2, 0.46, 0.015), COPPER()))
    return objs


PARTS = {
    "gear": part_gear, "tube": part_tube, "spring": part_spring, "bolt": part_bolt,
    "capacitor": part_capacitor, "resistor": part_resistor, "chip": part_chip, "lens": part_lens,
    "battery": part_battery, "toroid": part_toroid, "fuse": part_fuse, "servo": part_servo,
    "led": part_led, "crystal": part_crystal, "piston": part_piston, "magnet": part_magnet,
}
CURIOS = {"watch": curio_watch, "key": curio_key, "compass": curio_compass, "medal": curio_medal}
NAMES = {
    "gear": "Drive Gear", "tube": "Plasma Valve", "spring": "Shock Spring", "bolt": "Anchor Bolt",
    "capacitor": "Charge Cap", "resistor": "Resistor", "chip": "Logic Core", "lens": "Optic Sensor",
    "battery": "Power Cell", "toroid": "Flux Coil", "fuse": "Fuse", "servo": "Servo",
    "led": "Signal Diode", "crystal": "Power Crystal", "piston": "Piston", "magnet": "Grav Magnet",
    "watch": "Pocket Watch", "key": "Old Key", "compass": "Compass", "medal": "Medal",
}


def setup_scene():
    s = reset(128)
    from common import world_color, ortho_camera
    from mathutils import Matrix
    world_color((0.55, 0.6, 0.7), 0.35)
    area_light((-2.5, 3.0, 5.0), (0, 0, 0), 900, 3.5, (1.0, 0.93, 0.82))
    area_light((3.0, -2.5, 3.0), (0, 0, 0), 160, 4.0, (0.75, 0.85, 1.0))
    area_light((0.0, 4.0, 1.4), (0, 0, 0.3), 120, 2.0, (1.0, 0.9, 0.8), shape="RECTANGLE")
    shadow_catcher(12)
    cam = ortho_camera(tuple(CAM_CENTER - VIEW * 10), (0, 0, 0), IMG_W / PX)
    zc = -VIEW
    yc = (Vector((0, 1, 0)) - zc * Vector((0, 1, 0)).dot(zc)).normalized()
    cam.rotation_euler = Matrix((yc.cross(zc), yc, zc)).transposed().to_euler()
    return s


def char_everything():
    """Turn every material in the scene burnt: soot-blackened, rougher, with glowing cracks."""
    for m in list(bpy.data.materials):
        if not m.use_nodes or "Principled BSDF" not in m.node_tree.nodes:
            continue
        nt = m.node_tree
        b = nt.nodes["Principled BSDF"]
        tc = nt.nodes.new("ShaderNodeTexCoord")
        nz = nt.nodes.new("ShaderNodeTexNoise")
        nz.inputs["Scale"].default_value = 6
        nz.inputs["Detail"].default_value = 8
        nt.links.new(tc.outputs["Object"], nz.inputs["Vector"])
        ramp = nt.nodes.new("ShaderNodeValToRGB")
        ramp.color_ramp.elements[0].position = 0.35
        ramp.color_ramp.elements[1].position = 0.6
        ramp.color_ramp.elements[0].color = (0.55, 0.55, 0.55, 1)
        ramp.color_ramp.elements[1].color = (0.95, 0.95, 0.95, 1)
        nt.links.new(nz.outputs["Fac"], ramp.inputs["Fac"])
        mix = nt.nodes.new("ShaderNodeMix"); mix.data_type = "RGBA"
        inp = b.inputs["Base Color"]
        if inp.links:
            nt.links.new(inp.links[0].from_socket, mix.inputs[6])
        else:
            mix.inputs[6].default_value = inp.default_value
        mix.inputs[7].default_value = (0.025, 0.02, 0.018, 1)
        nt.links.new(ramp.outputs["Color"], mix.inputs[0])
        nt.links.new(mix.outputs[2], inp)
        b.inputs["Transmission Weight"].default_value *= 0.25
        b.inputs["Coat Weight"].default_value = 0.0
        if b.inputs["Roughness"].links:
            nt.links.remove(b.inputs["Roughness"].links[0])
        b.inputs["Roughness"].default_value = 0.75
        vor = nt.nodes.new("ShaderNodeTexVoronoi")
        vor.feature = "DISTANCE_TO_EDGE"
        vor.inputs["Scale"].default_value = 14
        nt.links.new(tc.outputs["Object"], vor.inputs["Vector"])
        cr = nt.nodes.new("ShaderNodeMapRange")
        cr.inputs["From Min"].default_value = 0.0
        cr.inputs["From Max"].default_value = 0.04
        cr.inputs["To Min"].default_value = 1.0
        cr.inputs["To Max"].default_value = 0.0
        cr.clamp = True
        nt.links.new(vor.outputs["Distance"], cr.inputs["Value"])
        mask = nt.nodes.new("ShaderNodeMath"); mask.operation = "GREATER_THAN"; mask.inputs[1].default_value = 0.55
        nt.links.new(nz.outputs["Fac"], mask.inputs[0])
        mul = nt.nodes.new("ShaderNodeMath"); mul.operation = "MULTIPLY"
        nt.links.new(cr.outputs[0], mul.inputs[0]); nt.links.new(mask.outputs[0], mul.inputs[1])
        st = nt.nodes.new("ShaderNodeMath"); st.operation = "MULTIPLY"; st.inputs[1].default_value = 9.0
        nt.links.new(mul.outputs[0], st.inputs[0])
        b.inputs["Emission Color"].default_value = (1.0, 0.28, 0.05, 1)
        if b.inputs["Emission Strength"].links:
            nt.links.remove(b.inputs["Emission Strength"].links[0])
        nt.links.new(st.outputs[0], b.inputs["Emission Strength"])


def main():
    os.makedirs(os.path.join(OUT, "parts"), exist_ok=True)
    jobs = [(n, "part", f) for n, f in PARTS.items()] + [(n, "curio", f) for n, f in CURIOS.items()]
    for name, kind, fn in jobs:
        if ONLY and name not in ONLY:
            continue
        setup_scene()
        fn()
        render(f"parts/{name}.png", IMG_W, IMG_H)
        if kind == "part":
            char_everything()
            render(f"parts/{name}_burnt.png", IMG_W, IMG_H)
    if not ONLY:
        meta = {"image": [IMG_W, IMG_H], "parts": list(PARTS), "curios": list(CURIOS), "names": NAMES}
        with open(os.path.join(OUT, "parts", "parts.json"), "w") as f:
            json.dump(meta, f, indent=1)


if __name__ == "__main__":
    main()

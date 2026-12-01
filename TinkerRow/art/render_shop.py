"""Renders the shop: the shopfront (wall, rainy window, shelves, lamp), the counter
(a separate alpha layer so customers stand behind it) and the top-down workbench.

Output: web/assets/shop/front.jpg, counter.png, bench.jpg
"""
import math
import os
import random
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bpy  # noqa: E402
from mathutils import Vector  # noqa: E402

from common import (OUT, _principled, area_light, assign, bevel, box, ceramic, cone, curve_tube, cyl,  # noqa: E402
                    emit, glass, group, metal, paint, plastic, point_light, render, reset, smooth, sphere,
                    torus, wood, worn_paint, world_color, persp_camera, ortho_camera)

ONLY = [a for a in sys.argv if a.startswith("only=")]
ONLY = ONLY[0][5:].split(",") if ONLY else None

FRONT_W, FRONT_H = 1440, 960
BENCH_W, BENCH_H = 1440, 2600

BRASS = lambda: metal("Brass", (0.78, 0.56, 0.24), 0.28)
STEEL = lambda: metal("Steel", (0.62, 0.63, 0.65), 0.3)
DARK = lambda: metal("DarkSteel", (0.18, 0.18, 0.2), 0.4)
WALNUT = lambda: wood("Walnut", (0.32, 0.17, 0.08), (0.13, 0.06, 0.025), 2.4)
OAK = lambda: wood("Oak", (0.55, 0.33, 0.15), (0.3, 0.16, 0.07), 3.0)


def wallpaper():
    m, nt, b = _principled("Wallpaper")
    tc = nt.nodes.new("ShaderNodeTexCoord")
    wave = nt.nodes.new("ShaderNodeTexWave")
    wave.bands_direction = "X"
    wave.inputs["Scale"].default_value = 9
    wave.inputs["Distortion"].default_value = 0.0
    nt.links.new(tc.outputs["Object"], wave.inputs["Vector"])
    ramp = nt.nodes.new("ShaderNodeValToRGB")
    ramp.color_ramp.elements[0].color = (0.04, 0.12, 0.1, 1)
    ramp.color_ramp.elements[1].color = (0.07, 0.19, 0.15, 1)
    ramp.color_ramp.elements[0].position = 0.45
    ramp.color_ramp.elements[1].position = 0.55
    nt.links.new(wave.outputs["Fac"], ramp.inputs["Fac"])
    nz = nt.nodes.new("ShaderNodeTexNoise")
    nz.inputs["Scale"].default_value = 2
    nt.links.new(tc.outputs["Object"], nz.inputs["Vector"])
    mix = nt.nodes.new("ShaderNodeMix"); mix.data_type = "RGBA"; mix.blend_type = "MULTIPLY"
    mix.inputs[0].default_value = 0.5
    nt.links.new(ramp.outputs["Color"], mix.inputs[6])
    nt.links.new(nz.outputs["Color"], mix.inputs[7])
    nt.links.new(mix.outputs[2], b.inputs["Base Color"])
    b.inputs["Roughness"].default_value = 0.7
    return m


def rain_glass():
    """Window glass with droplets: voronoi-driven bump on a clear pane."""
    m, nt, b = _principled("RainGlass")
    b.inputs["Transmission Weight"].default_value = 1.0
    b.inputs["Roughness"].default_value = 0.03
    b.inputs["IOR"].default_value = 1.33
    tc = nt.nodes.new("ShaderNodeTexCoord")
    mp = nt.nodes.new("ShaderNodeMapping")
    mp.inputs["Scale"].default_value = (1, 1, 0.55)  # streaks: drops stretched downwards
    nt.links.new(tc.outputs["Object"], mp.inputs["Vector"])
    vor = nt.nodes.new("ShaderNodeTexVoronoi")
    vor.feature = "SMOOTH_F1"
    vor.inputs["Scale"].default_value = 40
    nt.links.new(mp.outputs["Vector"], vor.inputs["Vector"])
    ramp = nt.nodes.new("ShaderNodeValToRGB")
    ramp.color_ramp.elements[0].position = 0.0
    ramp.color_ramp.elements[1].position = 0.2
    ramp.color_ramp.elements[0].color = (1, 1, 1, 1)
    ramp.color_ramp.elements[1].color = (0, 0, 0, 1)
    nt.links.new(vor.outputs["Distance"], ramp.inputs["Fac"])
    bump = nt.nodes.new("ShaderNodeBump")
    bump.inputs["Strength"].default_value = 0.22
    bump.inputs["Distance"].default_value = 0.02
    nt.links.new(ramp.outputs["Color"], bump.inputs["Height"])
    nt.links.new(bump.outputs["Normal"], b.inputs["Normal"])
    return m


def neon_text(txt, loc, size, rgb, strength=14, rot=(math.pi / 2, 0, 0)):
    bpy.ops.object.text_add(location=loc, rotation=rot)
    t = bpy.context.object
    t.data.body = txt
    t.data.size = size
    t.data.align_x = "CENTER"
    t.data.bevel_depth = size * 0.035
    t.data.offset = -size * 0.03
    t.data.extrude = 0.0
    t.data.fill_mode = "NONE"
    t.data.materials.append(emit("Neon" + txt, rgb, strength))
    return t


# ------------------------------------------------------------------ shopfront
def build_front():
    reset(160)
    world_color((0.02, 0.025, 0.04), 1.0)
    objs = []
    wp = wallpaper()
    wain = OAK()
    # back wall with a window opening (x -2.1..0.5, z 1.05..2.75)
    Y = 3.0
    def wall(x0, x1, z0, z1):
        return box((x1 - x0, 0.12, z1 - z0), ((x0 + x1) / 2, Y, (z0 + z1) / 2), wp, bev=0)
    wall(-6, -2.1, 0, 5); wall(0.5, 6, 0, 5); wall(-2.1, 0.5, 2.75, 5); wall(-2.1, 0.5, 0, 1.05)
    box((12, 0.16, 1.0), (0, Y - 0.05, 0.5), wain, bev=0.01)
    box((12, 0.22, 0.06), (0, Y - 0.08, 1.02), wain, bev=0.015)
    for x in range(-6, 7):
        box((0.04, 0.03, 0.8), (x * 0.5, Y - 0.14, 0.5), wain, bev=0.008)
    box((12, 0.2, 0.12), (0, Y - 0.1, 4.0), wain, bev=0.02)
    # window frame + muntins
    frame = paint("FrameGreen", (0.04, 0.09, 0.07), 0.35, 0.5)
    for (sx, sz, x, z) in ((2.75, 0.12, -0.8, 1.05), (2.75, 0.12, -0.8, 2.75), (0.12, 1.82, -2.12, 1.9), (0.12, 1.82, 0.52, 1.9)):
        box((sx, 0.2, sz), (x, Y - 0.06, z), frame, bev=0.02)
    box((0.05, 0.12, 1.7), (-0.8, Y - 0.03, 1.9), frame, bev=0.01)
    box((2.6, 0.12, 0.05), (-0.8, Y - 0.03, 2.2), frame, bev=0.01)
    box((2.9, 0.4, 0.07), (-0.8, Y - 0.2, 1.0), OAK(), bev=0.02)  # sill
    pane = box((2.62, 0.02, 1.7), (-0.8, Y, 1.9), rain_glass(), bev=0)
    # a few plant pots and a cat-shaped... no. A sleeping lamp-droid on the sill.
    cyl(0.12, 0.2, (-1.7, Y - 0.22, 1.13), mat=paint("Terracotta", (0.55, 0.2, 0.1), 0.6), bev=0.02)
    for i in range(7):
        a = i * 0.9
        cone(0.05, 0.0, 0.35, (-1.7 + 0.05 * math.cos(a), Y - 0.22 + 0.05 * math.sin(a), 1.35), rot=(0.4 * math.cos(a), 0.4 * math.sin(a), 0),
             mat=plastic("Leaf", (0.08, 0.3, 0.1), 0.5), verts=6)
    # night street outside: blurred neon & lit windows
    random.seed(3)
    cols = [(1.0, 0.2, 0.55), (0.2, 0.8, 1.0), (1.0, 0.65, 0.2), (0.6, 0.3, 1.0), (1.0, 0.85, 0.55)]
    for i in range(70):
        x = random.uniform(-6, 4); y = random.uniform(8, 22); z = random.uniform(0.3, 6)
        sphere(random.uniform(0.06, 0.22), (x, y, z), emit(f"Bokeh{i%5}", cols[i % 5], random.uniform(6, 20)), segs=16)
    for i in range(10):
        x = -6 + i * 1.3; h = random.uniform(5, 11)
        box((1.2, 1.0, h), (x, 24, h / 2), plastic("Building", (0.015, 0.015, 0.025), 0.9), bev=0)
        for j in range(18):
            if random.random() < 0.35:
                box((0.18, 0.02, 0.25), (x + random.uniform(-0.45, 0.45), 23.45, random.uniform(0.5, h - 0.5)),
                    emit("Win", (1.0, 0.75, 0.4), random.uniform(1.5, 4)), bev=0)
    neon_text("NOODLES", (-2.6, 16, 4.2), 1.0, (1.0, 0.25, 0.55), 20)
    # ringed planet hanging over the city
    sphere(1.6, (-7.5, 40, 7.2), emit("Planet", (0.9, 0.55, 0.35), 0.5))
    ring = torus(2.7, 0.22, (-7.5, 40, 7.2), rot=(math.radians(75), math.radians(-18), 0), mat=emit("Ring", (0.95, 0.8, 0.6), 0.4))
    ring.scale = (1, 1, 0.08)
    # hover-car light trails
    for i in range(14):
        y = random.uniform(10, 20); z = random.uniform(2.5, 7.5); x = random.uniform(-5, 3)
        box((random.uniform(1.0, 3.0), 0.03, 0.03), (x, y, z), emit(f"Trail{i%3}", [(1.0, 0.3, 0.2), (1.0, 0.95, 0.85), (0.3, 0.9, 1.0)][i % 3], 25), bev=0, rot=(0, random.uniform(-0.08, 0.08), 0))
    box((30, 30, 0.1), (0, 15, -0.05), metal("WetStreet", (0.05, 0.05, 0.06), 0.08), bev=0)
    # shop sign on the back wall
    neon_text("TINKER ROW", (2.05, Y - 0.12, 3.35), 0.42, (0.3, 0.95, 1.0), 16)
    neon_text("repairs", (2.05, Y - 0.12, 3.0), 0.26, (1.0, 0.55, 0.15), 14)
    box((2.6, 0.04, 0.95), (2.05, Y - 0.05, 3.25), plastic("SignBoard", (0.02, 0.02, 0.03), 0.4), bev=0.02)
    # shelves on the right
    for z in (1.45, 2.2):
        box((2.2, 0.5, 0.06), (2.05, Y - 0.3, z), WALNUT(), bev=0.01)
        for x in (1.1, 3.0):
            box((0.05, 0.4, 0.2), (x, Y - 0.25, z - 0.13), BRASS(), bev=0.01)
    random.seed(11)
    jar_glass = glass("JarGlass", (0.9, 0.95, 0.92), 0.02)
    for z in (1.48, 2.23):
        x = 1.15
        while x < 2.95:
            kind = random.random()
            if kind < 0.45:
                r = random.uniform(0.1, 0.14); hgt = random.uniform(0.25, 0.4)
                cyl(r, hgt, (x + r, Y - 0.3, z + hgt / 2 + 0.03), mat=jar_glass, bev=0.01)
                cyl(r * 1.02, 0.05, (x + r, Y - 0.3, z + hgt + 0.05), mat=BRASS(), bev=0.01)
                c = random.choice([(0.8, 0.5, 0.2), (0.6, 0.6, 0.62), (0.85, 0.4, 0.25), (0.2, 0.3, 0.7)])
                for k in range(9):
                    sphere(0.03, (x + r + random.uniform(-r * 0.6, r * 0.6), Y - 0.3 + random.uniform(-r * 0.5, r * 0.5), z + 0.06 + k * 0.025),
                           metal(f"Bits{c}", c, 0.3), segs=10)
                x += 2 * r + 0.06
            elif kind < 0.75:
                w = random.uniform(0.22, 0.4); hgt = random.uniform(0.15, 0.3)
                box((w, 0.3, hgt), (x + w / 2, Y - 0.3, z + hgt / 2 + 0.03),
                    plastic(f"Box{int(w*100)}", random.choice([(0.45, 0.3, 0.15), (0.12, 0.2, 0.3), (0.5, 0.12, 0.08)]), 0.6), bev=0.01)
                x += w + 0.05
            else:  # a spare vacuum tube or a little radio
                cyl(0.06, 0.25, (x + 0.06, Y - 0.3, z + 0.15), mat=glass("Tube2"), bev=0)
                cyl(0.065, 0.06, (x + 0.06, Y - 0.3, z + 0.05), mat=plastic("Bak", (0.05, 0.03, 0.02), 0.3), bev=0.01)
                sphere(0.02, (x + 0.06, Y - 0.3, z + 0.17), emit("TubeGlow", (1.0, 0.45, 0.1), 15))
                x += 0.18
    # wall clock
    cyl(0.32, 0.08, (-2.9, Y - 0.1, 2.6), rot=(math.pi / 2, 0, 0), mat=BRASS(), bev=0.03)
    cyl(0.28, 0.02, (-2.9, Y - 0.15, 2.6), rot=(math.pi / 2, 0, 0), mat=ceramic("ClockFace", (0.95, 0.92, 0.85)), bev=0)
    for i in range(12):
        a = i * math.pi / 6
        box((0.015, 0.01, 0.05), (-2.9 + 0.23 * math.sin(a), Y - 0.165, 2.6 + 0.23 * math.cos(a)), DARK(), bev=0, rot=(0, -a, 0))
    box((0.02, 0.01, 0.16), (-2.9 + 0.04, Y - 0.17, 2.6 + 0.07), DARK(), bev=0, rot=(0, 0.5, 0))
    box((0.015, 0.01, 0.22), (-2.9 - 0.07, Y - 0.175, 2.6 - 0.07), DARK(), bev=0, rot=(0, 2.3, 0))
    # pegboard with hanging tools on the far left
    box((1.4, 0.04, 1.3), (-3.4, Y - 0.08, 1.75), plastic("Pegboard", (0.45, 0.33, 0.2), 0.7), bev=0.01)
    for i in range(6):
        for j in range(6):
            cyl(0.018, 0.05, (-3.95 + i * 0.22, Y - 0.1, 1.2 + j * 0.22), rot=(math.pi / 2, 0, 0), mat=plastic("Hole", (0.05, 0.03, 0.02)), bev=0)
    box((0.06, 0.04, 0.7), (-3.7, Y - 0.15, 1.75), STEEL(), bev=0.02, rot=(0, 0.15, 0))
    torus(0.1, 0.03, (-3.75, Y - 0.15, 2.15), rot=(math.pi / 2, 0, 0), mat=STEEL())
    cyl(0.04, 0.5, (-3.25, Y - 0.15, 1.85), mat=plastic("Handle", (0.7, 0.1, 0.05), 0.4), bev=0.01)
    cyl(0.01, 0.35, (-3.25, Y - 0.15, 1.45), mat=STEEL(), bev=0)
    # hanging lamp
    lamp_z = 3.4
    cyl(0.008, 1.0, (0.2, 1.2, lamp_z + 0.6), mat=DARK(), bev=0)
    shade = cone(0.45, 0.08, 0.35, (0.2, 1.2, lamp_z), mat=metal("LampShade", (0.12, 0.25, 0.2), 0.3), verts=64)
    torus(0.45, 0.015, (0.2, 1.2, lamp_z - 0.175), mat=BRASS())
    sphere(0.09, (0.2, 1.2, lamp_z - 0.15), emit("Bulb", (1.0, 0.75, 0.45), 30))
    l = bpy.data.lights.new("LampLight", "SPOT")
    l.energy = 900; l.color = (1.0, 0.78, 0.5); l.spot_size = math.radians(110); l.spot_blend = 0.6; l.shadow_soft_size = 0.1
    lo = bpy.data.objects.new("LampLight", l); bpy.context.collection.objects.link(lo)
    lo.location = (0.2, 1.2, lamp_z - 0.2)
    lo.visible_camera = False
    lo.visible_transmission = False
    # room light & window light
    point_light((-0.8, 4.0, 2.0), 400, (0.5, 0.7, 1.0), 1.0)
    area_light((-0.8, 2.8, 1.9), (-0.8, 0, 1.2), 300, 2.4, (0.45, 0.6, 1.0), shape="RECTANGLE")
    area_light((2.0, 2.4, 3.2), (2.0, 3.0, 3.2), 120, 1.5, (0.3, 0.9, 1.0))  # sign glow on wall
    area_light((0, -3, 3), (0, 2, 1.5), 120, 4, (1.0, 0.85, 0.7))
    # counter (kept in its own collection so it can be rendered as a separate layer)
    counter_col = bpy.data.collections.new("Counter")
    bpy.context.scene.collection.children.link(counter_col)
    before = set(bpy.data.objects)
    box((9, 0.9, 0.1), (0, -0.3, 0.95), WALNUT(), bev=0.03)
    box((9, 0.05, 0.05), (0, -0.76, 0.92), BRASS(), bev=0.015)
    panel_paint = paint("CounterTeal", (0.05, 0.16, 0.15), 0.4, 0.5)
    box((9, 0.1, 0.95), (0, -0.62, 0.45), panel_paint, bev=0.02)
    for x in range(-4, 5):
        box((0.06, 0.05, 0.8), (x * 0.9 + 0.45, -0.68, 0.45), BRASS(), bev=0.015)
    box((9, 0.06, 0.05), (0, -0.68, 0.1), BRASS(), bev=0.015)
    # service bell
    cyl(0.16, 0.04, (-1.55, -0.35, 1.02), mat=DARK(), bev=0.015)
    sphere(0.14, (-1.55, -0.35, 1.04), BRASS(), scale=(1, 1, 0.75))
    cyl(0.015, 0.06, (-1.55, -0.35, 1.17), mat=BRASS(), bev=0.004)
    sphere(0.025, (-1.55, -0.35, 1.21), BRASS())
    # tip jar with coins
    cyl(0.17, 0.36, (1.75, -0.3, 1.18), mat=glass("TipJar", (0.85, 0.95, 0.9), 0.02), bev=0.02)
    torus(0.17, 0.02, (1.75, -0.3, 1.36), mat=glass("TipJar"))
    random.seed(5)
    for k in range(22):
        c = cyl(0.04, 0.012, (1.75 + random.uniform(-0.1, 0.1), -0.3 + random.uniform(-0.1, 0.1), 1.03 + k * 0.006),
                rot=(random.uniform(-0.6, 0.6), random.uniform(-0.6, 0.6), 0), mat=metal("Coin", (0.9, 0.68, 0.3), 0.2), bev=0.004)
    box((0.25, 0.01, 0.12), (1.75, -0.48, 1.2), ceramic("TipLabel", (0.95, 0.9, 0.78), 0.4), bev=0.003)
    # ledger
    box((0.5, 0.36, 0.05), (-1.1, -0.35, 1.03), plastic("Ledger", (0.35, 0.05, 0.05), 0.5), bev=0.01, rot=(0, 0, 0.2))
    box((0.47, 0.33, 0.02), (-1.1, -0.35, 1.06), ceramic("Paper", (0.95, 0.92, 0.85), 0.6), bev=0.003, rot=(0, 0, 0.2))
    for o in set(bpy.data.objects) - before:
        for c in list(o.users_collection):
            c.objects.unlink(o)
        counter_col.objects.link(o)
    cam = persp_camera((0, -4.2, 1.6), (0, 3.0, 1.85), lens=34)
    cam.data.dof.use_dof = True
    cam.data.dof.focus_distance = 7.0
    cam.data.dof.aperture_fstop = 1.6
    return counter_col


def render_front():
    counter = build_front()
    s = bpy.context.scene
    s.render.film_transparent = False
    render("shop/front.jpg", FRONT_W, FRONT_H)
    # counter alone, on transparent, with the rest of the room still lighting it
    s.render.film_transparent = True
    for o in s.objects:
        if o.type == "MESH" or o.type == "FONT" or o.type == "CURVE":
            if counter not in o.users_collection:
                o.visible_camera = False
    render("shop/counter.png", FRONT_W, FRONT_H)


# ------------------------------------------------------------------ bench
def mat_grid():
    m, nt, b = _principled("CuttingMat")
    tc = nt.nodes.new("ShaderNodeTexCoord")
    sep = nt.nodes.new("ShaderNodeSeparateXYZ")
    nt.links.new(tc.outputs["Object"], sep.inputs[0])
    lines = []
    for idx in (0, 1):
        for step, w in ((0.3, 0.008), (1.5, 0.016)):
            mul = nt.nodes.new("ShaderNodeMath"); mul.operation = "DIVIDE"; mul.inputs[1].default_value = step
            nt.links.new(sep.outputs[idx], mul.inputs[0])
            fr = nt.nodes.new("ShaderNodeMath"); fr.operation = "FRACT"
            nt.links.new(mul.outputs[0], fr.inputs[0])
            lt = nt.nodes.new("ShaderNodeMath"); lt.operation = "LESS_THAN"; lt.inputs[1].default_value = w / step
            nt.links.new(fr.outputs[0], lt.inputs[0])
            lines.append(lt)
    acc = lines[0]
    for l in lines[1:]:
        mx = nt.nodes.new("ShaderNodeMath"); mx.operation = "MAXIMUM"
        nt.links.new(acc.outputs[0], mx.inputs[0]); nt.links.new(l.outputs[0], mx.inputs[1])
        acc = mx
    mix = nt.nodes.new("ShaderNodeMix"); mix.data_type = "RGBA"
    mix.inputs[6].default_value = (0.02, 0.09, 0.2, 1)
    mix.inputs[7].default_value = (0.3, 0.55, 0.8, 1)
    fac = nt.nodes.new("ShaderNodeMath"); fac.operation = "MULTIPLY"; fac.inputs[1].default_value = 0.55
    nt.links.new(acc.outputs[0], fac.inputs[0])
    nt.links.new(fac.outputs[0], mix.inputs[0])
    nt.links.new(mix.outputs[2], b.inputs["Base Color"])
    b.inputs["Roughness"].default_value = 0.75
    return m


def build_bench():
    reset(128)
    world_color((0.03, 0.035, 0.05), 1.0)
    random.seed(21)
    W, H = BENCH_W / 400, BENCH_H / 400      # 400 px per unit
    # planks
    n = 6
    for i in range(n):
        x = -W / 2 + (i + 0.5) * W / n
        p = box((W / n - 0.01, H + 0.4, 0.2), (x, 0, -0.1), wood(f"Plank{i}", (0.33, 0.17, 0.07), (0.12, 0.055, 0.02), 2.0 + i * 0.3), bev=0.008)
        p.rotation_euler.z = random.uniform(-0.002, 0.002)
    # cutting mat where the puzzle sits
    box((W - 0.5, H - 1.55, 0.02), (0, 0.18, 0.01), mat_grid(), bev=0.03)
    for x in (-1, 1):
        for y in (-1, 1):
            cyl(0.03, 0.01, (x * (W / 2 - 0.35), 0.18 + y * ((H - 1.55) / 2 - 0.1), 0.025), mat=BRASS(), bev=0.003)
    # tools around the top edge (under the counter) and the corners
    top = H / 2
    # screwdriver
    cyl(0.07, 0.55, (-1.2, top - 0.25, 0.07), rot=(0, math.pi / 2, 0.1), mat=plastic("SDHandle", (0.75, 0.1, 0.05), 0.25, 0.3), bev=0.03)
    cyl(0.018, 0.6, (-0.65, top - 0.2, 0.06), rot=(0, math.pi / 2, 0.1), mat=metal("Chrome", (0.86, 0.87, 0.9), 0.08), bev=0.004)
    # pliers
    for s in (-1, 1):
        curve_tube(f"Plier{s}", [(0.6, top - 0.35 + s * 0.05, 0.04), (0.9, top - 0.3 + s * 0.02, 0.04), (1.2, top - 0.25 - s * 0.06, 0.04)], 0.03,
                   plastic("PlierGrip", (0.1, 0.25, 0.6), 0.4))
    box((0.3, 0.07, 0.04), (1.37, top - 0.24, 0.04), STEEL(), bev=0.015, rot=(0, 0, 0.1))
    # coffee mug (bottom-right corner, under the toolbar)
    cyl(0.22, 0.25, (W / 2 - 0.45, -top + 0.5, 0.125), mat=ceramic("Mug", (0.75, 0.25, 0.12), 0.25), bev=0.03)
    cyl(0.19, 0.01, (W / 2 - 0.45, -top + 0.5, 0.235), mat=plastic("Coffee", (0.08, 0.04, 0.02), 0.08), bev=0)
    torus(0.09, 0.03, (W / 2 - 0.2, -top + 0.5, 0.13), rot=(math.pi / 2, 0, 0), mat=ceramic("Mug"))
    # loose screws and washers
    for i in range(16):
        x = random.choice([random.uniform(-W / 2 + 0.1, -W / 2 + 0.25), random.uniform(W / 2 - 0.25, W / 2 - 0.1)])
        y = random.uniform(-top + 0.2, top - 0.2)
        if random.random() < 0.5:
            cyl(0.025, 0.012, (x, y, 0.006), mat=BRASS(), bev=0.003)
        else:
            torus(0.025, 0.007, (x, y, 0.007), mat=STEEL(), maj=24, mino=8)
    # soldering iron in its stand on the left of the toolbar
    cyl(0.12, 0.05, (-W / 2 + 0.45, -top + 0.45, 0.025), mat=DARK(), bev=0.01)
    curve_tube("Coil", [(-W / 2 + 0.45 + 0.06 * math.cos(t * 0.6), -top + 0.45 + 0.06 * math.sin(t * 0.6), 0.05 + t * 0.012) for t in range(30)],
               0.01, STEEL())
    cyl(0.04, 0.6, (-W / 2 + 0.8, -top + 0.65, 0.08), rot=(0, math.pi / 2, 0.7), mat=plastic("IronGrip", (0.12, 0.12, 0.12), 0.5), bev=0.01)
    # lighting: the lamp above the bench, warm; cool fill from the window
    area_light((-1.0, 2.5, 4.5), (0, 0, 0), 900, 3.0, (1.0, 0.82, 0.6))
    area_light((2.5, -1.0, 3.0), (0, 0, 0), 250, 3.0, (0.5, 0.65, 1.0))
    ortho_camera((0, 0, 10), (0, 0, 0), H)


def render_bench():
    build_bench()
    bpy.context.scene.render.film_transparent = False
    render("shop/bench.jpg", BENCH_W, BENCH_H)


if __name__ == "__main__":
    os.makedirs(os.path.join(OUT, "shop"), exist_ok=True)
    if not ONLY or "front" in ONLY:
        render_front()
    if not ONLY or "bench" in ONLY:
        render_bench()

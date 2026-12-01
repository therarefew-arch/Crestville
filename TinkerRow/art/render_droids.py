"""Renders the five regular customers of Tinker Row as portrait sprites.

Each droid gets two frames: `<id>.png` (arriving, worried) and `<id>_happy.png` (fixed:
head tilted, eyes brighter). The game slides them in behind the counter.

Output: web/assets/droids/*.png
"""
import math
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bpy  # noqa: E402
from mathutils import Vector  # noqa: E402

from common import (OUT, _principled, area_light, assign, bevel, box, ceramic, cone, curve_tube, cyl,  # noqa: E402
                    emit, glass, group, metal, paint, plastic, render, reset, smooth, sphere, torus,
                    worn_paint, world_color, persp_camera, boolean)

ONLY = [a for a in sys.argv if a.startswith("only=")]
ONLY = ONLY[0][5:].split(",") if ONLY else None
R = 560  # render size (square)

BRASS = lambda: metal("Brass", (0.78, 0.56, 0.24), 0.28)
STEEL = lambda: metal("Steel", (0.62, 0.63, 0.65), 0.3)
DARK = lambda: metal("DarkSteel", (0.18, 0.18, 0.2), 0.4)
CHROME = lambda: metal("Chrome", (0.86, 0.87, 0.9), 0.08, 0.05)
RUBBER = lambda: plastic("Rubber", (0.04, 0.04, 0.04), 0.7)


def hazard(name, a, b, scale=6.0):
    m, nt, bs = _principled(name)
    tc = nt.nodes.new("ShaderNodeTexCoord")
    wave = nt.nodes.new("ShaderNodeTexWave")
    wave.wave_profile = "SAW"
    wave.bands_direction = "DIAGONAL"
    wave.inputs["Scale"].default_value = scale
    nt.links.new(tc.outputs["Object"], wave.inputs["Vector"])
    ramp = nt.nodes.new("ShaderNodeValToRGB")
    ramp.color_ramp.interpolation = "CONSTANT"
    ramp.color_ramp.elements[0].color = (*a, 1)
    ramp.color_ramp.elements[1].position = 0.5
    ramp.color_ramp.elements[1].color = (*b, 1)
    nt.links.new(wave.outputs["Fac"], ramp.inputs["Fac"])
    nt.links.new(ramp.outputs["Color"], bs.inputs["Base Color"])
    bs.inputs["Roughness"].default_value = 0.5
    return m


def eye(name, rgb, strength=8):
    return emit(name, rgb, strength)


# ------------------------------------------------------------------ PIM
def pim():
    """Housekeeping droid shaped like a teapot. Fussy, kind, always a little worried."""
    cream = paint("PimWhite", (0.88, 0.88, 0.86), 0.25, 0.9)
    red = eye("PimBand", (0.2, 0.95, 0.85), 5)
    objs = []
    objs.append(sphere(0.62, (0, 0, 0.55), cream, scale=(1, 0.95, 0.82)))
    objs.append(torus(0.6, 0.045, (0, 0, 0.62), mat=red))
    objs.append(torus(0.52, 0.03, (0, 0, 0.92), mat=BRASS()))
    # spout arm on the right, handle on the left
    sp = cone(0.13, 0.05, 0.6, (0.72, -0.05, 0.75), rot=(0, math.radians(55), 0), mat=cream)
    objs.append(sp)
    objs.append(torus(0.055, 0.015, (0.96, -0.05, 0.92), rot=(0, math.radians(55), 0), mat=BRASS()))
    objs.append(torus(0.22, 0.05, (-0.62, 0, 0.62), rot=(math.pi / 2, 0, 0), mat=BRASS()))
    # little arms
    for s in (-1, 1):
        objs.append(cyl(0.05, 0.3, (s * 0.45, -0.38, 0.5), rot=(math.radians(60), 0, s * 0.4), mat=STEEL(), bev=0.01))
        objs.append(sphere(0.07, (s * 0.52, -0.55, 0.38), BRASS()))
    # head = teapot lid
    head = []
    head.append(sphere(0.46, (0, 0, 0), cream, scale=(1, 1, 0.62)))
    head.append(box((0.34, 0.2, 0.2), (0, -0.33, -0.03), cream, bev=0.08, segs=4))
    head.append(torus(0.46, 0.035, (0, 0, -0.02), mat=BRASS()))
    head.append(cyl(0.05, 0.1, (0, 0, 0.3), mat=BRASS(), bev=0.01))
    head.append(sphere(0.09, (0, 0, 0.4), BRASS()))
    head.append(cyl(0.012, 0.3, (0.18, 0.05, 0.38), rot=(0, 0.4, 0), mat=STEEL(), bev=0))
    bulb = sphere(0.045, (0.24, 0.05, 0.53), eye("PimBulb", (1.0, 0.6, 0.2), 6))
    head.append(bulb)
    # one big round eye, face front (-Y)
    head.append(torus(0.13, 0.03, (0, -0.43, -0.02), rot=(math.pi / 2, 0, 0), mat=BRASS()))
    head.append(cyl(0.12, 0.04, (0, -0.42, -0.02), rot=(math.pi / 2, 0, 0), mat=DARK(), bev=0.0))
    eye_m = eye("PimEye", (0.25, 0.85, 1.0), 6)
    head.append(sphere(0.07, (0, -0.44, -0.02), eye_m, scale=(1, 0.4, 1)))
    head.append(sphere(0.12, (0, -0.43, -0.02), glass("EyeGlass"), scale=(1, 0.45, 1)))
    # rosy cheek lamps
    for s in (-1, 1):
        head.append(sphere(0.035, (s * 0.22, -0.37, -0.02), eye("PimCheek", (1.0, 0.35, 0.3), 1.5), scale=(1, 0.5, 0.7)))
    h = group("PimHead", head, loc=(0, 0, 1.12))
    return objs, h, [eye_m]


# ------------------------------------------------------------------ GUS
def gus():
    """Dockyard loader. Huge, gentle, slow to speak."""
    yel = worn_paint("GusYellow", (0.78, 0.26, 0.0), (0.42, 0.4, 0.38), wear=0.6)
    objs = []
    objs.append(box((1.5, 1.0, 1.1), (0, 0, 0.45), yel, bev=0.08))
    objs.append(box((0.8, 0.05, 0.4), (0, -0.52, 0.55), hazard("Hazard", (0.9, 0.65, 0.05), (0.05, 0.05, 0.05)), bev=0.02))
    objs.append(box((0.9, 0.04, 0.5), (0, -0.51, 0.55), DARK(), bev=0.02))
    for x in (-0.6, 0.6):
        objs.append(box((0.06, 0.03, 0.5), (x, -0.52, 0.55), eye("GusStrip", (0.2, 0.9, 1.0), 6), bev=0.01))
    for x in (-0.6, 0.6):
        for z in (0.0, 0.9):
            objs.append(sphere(0.035, (x, -0.51, z), STEEL(), scale=(1, 0.5, 1)))
    # shoulders
    for s in (-1, 1):
        objs.append(sphere(0.42, (s * 0.85, 0, 0.82), yel, scale=(1, 1, 0.8)))
        for i in range(5):
            a = math.radians(-40 + i * 25)
            objs.append(sphere(0.03, (s * (0.85 + 0.3 * math.sin(a) * 0), -0.42 * math.cos(a) + 0.0, 0.82 + 0.34 * math.sin(a)), STEEL()))
        objs.append(cyl(0.22, 0.7, (s * 1.0, -0.05, 0.2), mat=DARK(), bev=0.03))
        objs.append(cyl(0.08, 0.6, (s * 0.55, 0.35, 1.3), mat=DARK(), bev=0.01))
        objs.append(cyl(0.1, 0.06, (s * 0.55, 0.35, 1.6), mat=metal("Soot", (0.1, 0.09, 0.08), 0.6), bev=0.01))
    # neck grille
    for i in range(5):
        objs.append(cyl(0.3 - i * 0.02, 0.03, (0, 0, 1.03 + i * 0.045), mat=DARK(), bev=0.005))
    head = []
    head.append(box((0.62, 0.5, 0.42), (0, 0, 0), worn_paint("GusHead", (0.3, 0.3, 0.32), (0.55, 0.55, 0.55), wear=0.6), bev=0.06))
    head.append(box((0.5, 0.06, 0.1), (0, -0.25, 0.04), DARK(), bev=0.02))
    eye_m = eye("GusVisor", (1.0, 0.55, 0.12), 9)
    head.append(box((0.42, 0.04, 0.05), (0, -0.27, 0.04), eye_m, bev=0.01))
    head.append(box((0.3, 0.04, 0.12), (0, -0.25, -0.12), metal("Grille", (0.3, 0.3, 0.3), 0.4), bev=0.01))
    for i in range(5):
        head.append(box((0.24, 0.02, 0.012), (0, -0.275, -0.17 + i * 0.025), DARK(), bev=0))
    head.append(cyl(0.02, 0.25, (0.22, 0, 0.32), mat=STEEL(), bev=0))
    head.append(sphere(0.035, (0.22, 0, 0.45), eye("GusTip", (1.0, 0.15, 0.1), 5)))
    h = group("GusHead", head, loc=(0, -0.05, 1.42))
    return objs, h, [eye_m]


# ------------------------------------------------------------------ VOLTA
def volta():
    """Torch singer at the Blue Lantern. Rose-gold, a gramophone horn for an ear."""
    rose = metal("RoseGold", (0.9, 0.55, 0.45), 0.15, 0.05)
    plum = paint("Plum", (0.16, 0.015, 0.08), 0.3, 0.9)
    objs = []
    objs.append(cone(0.5, 0.26, 0.9, (0, 0, 0.35), mat=plum, verts=64))
    objs.append(torus(0.28, 0.035, (0, 0, 0.8), mat=rose))
    for s in (-1, 1):
        objs.append(sphere(0.17, (s * 0.36, 0, 0.78), rose, scale=(1.2, 1, 0.8)))
        objs.append(cyl(0.06, 0.55, (s * 0.45, -0.05, 0.45), rot=(0.1, s * 0.15, 0), mat=rose, bev=0.01))
    for i in range(6):
        objs.append(cyl(0.11 - i * 0.004, 0.035, (0, 0, 0.86 + i * 0.05), mat=rose if i % 2 else DARK(), bev=0.006))
    pearl = plastic("Pearl", (0.95, 0.92, 0.88), 0.15, sss=0.4)
    for i in range(19):
        a = math.radians(200 + i * (140 / 18))
        objs.append(sphere(0.035, (0.26 * math.cos(a), 0.24 * math.sin(a), 0.86 - 0.08 * math.sin(math.radians(i * 10))), pearl))
    head = []
    head.append(sphere(0.3, (0, 0, 0), rose, scale=(0.82, 0.8, 1.05)))
    face = sphere(0.27, (0, -0.105, -0.02), ceramic("Porcelain", (0.97, 0.94, 0.9), 0.12), scale=(0.75, 0.6, 0.95))
    head.append(face)
    eye_m = eye("VoltaEye", (1.0, 0.45, 0.7), 7)
    for s in (-1, 1):
        head.append(sphere(0.045, (s * 0.085, -0.245, 0.04), eye_m, scale=(1.3, 0.5, 0.7)))
        lid = sphere(0.055, (s * 0.085, -0.245, 0.065), rose, scale=(1.4, 0.6, 0.45))
        head.append(lid)
        head.append(box((0.07, 0.01, 0.012), (s * 0.13, -0.25, 0.1), DARK(), bev=0, rot=(0, s * 0.4, 0)))
    head.append(box((0.08, 0.02, 0.018), (0, -0.255, -0.12), paint("Lip", (0.6, 0.05, 0.1), 0.2), bev=0.008))
    # gramophone horn on the left side of the head
    horn = cone(0.04, 0.26, 0.5, (-0.38, 0.05, 0.22), rot=(0, math.radians(-55), math.radians(-15)), mat=paint("VoltaShell", (0.92, 0.9, 0.9), 0.2, 1.0), verts=64)
    horn.data.polygons.foreach_set("use_smooth", [True] * len(horn.data.polygons))
    head.append(horn)
    head.append(torus(0.26, 0.018, (-0.585, 0.1, 0.36), rot=(0, math.radians(-55), math.radians(-15)), mat=eye("VoltaRing", (1.0, 0.4, 0.8), 8)))
    head.append(cone(0.2, 0.02, 0.3, (-0.56, 0.09, 0.34), rot=(0, math.radians(-55), math.radians(-15)), mat=DARK(), verts=48))
    # feather fin on top
    for i in range(3):
        head.append(box((0.03, 0.12, 0.28 - i * 0.05), (0.08 + i * 0.05, 0.08, 0.32), plum, bev=0.012, rot=(0.3, 0.3 + i * 0.25, 0)))
    h = group("VoltaHead", head, loc=(0, 0, 1.47))
    return objs, h, [eye_m]


# ------------------------------------------------------------------ TICK
def tick():
    """Courier drone. Tiny, fast, talks faster."""
    teal = worn_paint("TickTeal", (0.06, 0.45, 0.42), (0.6, 0.55, 0.45), wear=0.68)
    leather = plastic("Leather", (0.35, 0.18, 0.08), 0.55)
    objs = []
    head = []
    head.append(box((0.55, 0.5, 0.5), (0, 0, 0), teal, bev=0.1, segs=5))
    head.append(cyl(0.18, 0.05, (0, -0.27, 0.02), rot=(math.pi / 2, 0, 0), mat=BRASS(), bev=0.015))
    eye_m = eye("TickEye", (0.4, 1.0, 0.4), 7)
    head.append(sphere(0.12, (0, -0.29, 0.02), eye_m, scale=(1, 0.35, 1)))
    head.append(sphere(0.06, (0.02, -0.32, 0.04), plastic("Pupil", (0.01, 0.01, 0.01), 0.1), scale=(1, 0.3, 1)))
    head.append(sphere(0.15, (0, -0.29, 0.02), glass("EyeGlass2"), scale=(1, 0.4, 1)))
    head.append(cyl(0.05, 0.12, (0, 0, 0.3), mat=DARK(), bev=0.01))
    for i in range(3):
        a = i * 2 * math.pi / 3 + 0.4
        bl = box((0.5, 0.07, 0.015), (0.25 * math.cos(a), 0.25 * math.sin(a), 0.37), metal("Blade", (0.7, 0.7, 0.72), 0.3), bev=0.01, rot=(0.25, 0, a))
        head.append(bl)
    head.append(sphere(0.06, (0, 0, 0.38), BRASS()))
    head.append(cyl(0.01, 0.25, (-0.2, 0.1, 0.35), rot=(0, -0.3, 0), mat=STEEL(), bev=0))
    head.append(box((0.12, 0.005, 0.07), (-0.2, 0.1, 0.46), paint("Flag", (0.85, 0.1, 0.08), 0.4), bev=0, rot=(0, 0, 0)))
    # satchel
    head.append(box((0.32, 0.12, 0.24), (0.22, -0.2, -0.25), leather, bev=0.04))
    head.append(box((0.32, 0.13, 0.08), (0.22, -0.21, -0.15), leather, bev=0.03))
    head.append(box((0.04, 0.14, 0.05), (0.22, -0.27, -0.16), BRASS(), bev=0.01))
    head.append(box((0.6, 0.04, 0.06), (0.0, -0.26, 0.14), leather, bev=0.015, rot=(0, -0.7, 0)))
    head.append(box((0.1, 0.02, 0.06), (0.24, -0.27, -0.22), ceramic("Letter", (0.95, 0.92, 0.85), 0.4), bev=0.005, rot=(0, 0.2, 0)))
    for s in (-1, 1):
        head.append(cyl(0.03, 0.25, (s * 0.32, 0, -0.25), rot=(0, s * 0.3, 0), mat=STEEL(), bev=0.005))
        head.append(sphere(0.05, (s * 0.36, 0, -0.38), BRASS()))
    # thruster underneath
    head.append(cone(0.14, 0.09, 0.15, (0, 0, -0.32), mat=DARK()))
    head.append(cyl(0.08, 0.02, (0, 0, -0.4), mat=eye("Thrust", (0.3, 0.7, 1.0), 6), bev=0))
    h = group("TickHead", head, loc=(0, -0.2, 1.25))
    return objs, h, [eye_m]


# ------------------------------------------------------------------ ROOK
def rook():
    """Officer Rook of the Crestville constabulary. Asks one question too many."""
    navy = paint("Navy", (0.03, 0.05, 0.1), 0.45, 0.4)
    coat = paint("Coat", (0.22, 0.17, 0.11), 0.6, 0.1)
    objs = []
    objs.append(box((1.0, 0.65, 1.2), (0, 0, 0.4), coat, bev=0.12, segs=4))
    for s in (-1, 1):
        lap = box((0.32, 0.05, 0.6), (s * 0.18, -0.34, 0.72), coat, bev=0.02, rot=(0.15, 0, s * -0.35))
        objs.append(lap)
        objs.append(box((0.35, 0.3, 0.12), (s * 0.48, 0, 1.0), navy, bev=0.04))
        objs.append(box((0.3, 0.02, 0.03), (s * 0.48, -0.15, 1.06), metal("Gold", (0.95, 0.72, 0.3), 0.2), bev=0.005))
    for z in (0.35, 0.15, -0.05):
        objs.append(cyl(0.035, 0.03, (0.1, -0.335, z), rot=(math.pi / 2, 0, 0), mat=plastic("Button", (0.1, 0.07, 0.04), 0.3), bev=0.008))
    objs.append(box((0.22, 0.05, 0.55), (0, -0.32, 0.65), navy, bev=0.02))
    star = []
    import bmesh
    bm = bmesh.new()
    pts = []
    for i in range(10):
        a = math.pi / 2 + i * math.pi / 5
        r = 0.1 if i % 2 == 0 else 0.045
        pts.append(bm.verts.new((r * math.cos(a), 0, r * math.sin(a))))
    f = bm.faces.new(pts)
    ext = bmesh.ops.extrude_face_region(bm, geom=[f])
    for v in ext["geom"]:
        if isinstance(v, bmesh.types.BMVert):
            v.co.y -= 0.03
    me = bpy.data.meshes.new("Star"); bm.to_mesh(me); bm.free()
    so = bpy.data.objects.new("Badge", me); bpy.context.collection.objects.link(so)
    bevel(so, 0.006, 2)
    assign(so, eye("RookBadge", (0.3, 0.8, 1.0), 6))
    so.location = (-0.28, -0.36, 0.72)
    objs.append(so)
    objs.append(cyl(0.12, 0.2, (0, 0, 1.08), mat=DARK(), bev=0.01))
    head = []
    head.append(box((0.48, 0.42, 0.46), (0, 0, 0), metal("RookSteel", (0.45, 0.47, 0.5), 0.35), bev=0.08, segs=4))
    eye_m = eye("RookEye", (1.0, 0.3, 0.12), 9)
    for s in (-1, 1):
        head.append(box((0.13, 0.03, 0.035), (s * 0.11, -0.215, 0.04), eye_m, bev=0.01, rot=(0, s * -0.12, 0)))
        head.append(box((0.16, 0.03, 0.025), (s * 0.11, -0.22, 0.09), DARK(), bev=0.008, rot=(0, s * -0.2, 0)))
    for i in range(4):
        head.append(box((0.18, 0.02, 0.012), (0, -0.22, -0.1 - i * 0.03), DARK(), bev=0))
    # peaked cap
    head.append(cyl(0.3, 0.18, (0, 0.01, 0.3), mat=navy, bev=0.04, segs=4))
    head.append(cyl(0.26, 0.06, (0, 0.0, 0.22), mat=metal("CapBand", (0.05, 0.05, 0.06), 0.4), bev=0.01))
    brim = cyl(0.22, 0.025, (0, -0.2, 0.2), mat=plastic("Brim", (0.01, 0.01, 0.015), 0.15), bev=0.01)
    brim.scale = (1.1, 0.7, 1)
    brim.rotation_euler.x = -0.18
    head.append(brim)
    head.append(cyl(0.05, 0.015, (0, -0.25, 0.28), rot=(math.pi / 2, 0, 0), mat=metal("Gold"), bev=0.004))
    h = group("RookHead", head, loc=(0, -0.02, 1.48))
    return objs, h, [eye_m]


DROIDS = {"pim": pim, "gus": gus, "volta": volta, "tick": tick, "rook": rook}


LENS = {"gus": 40}  # Gus is wide: a wider lens keeps his shoulders in frame (the game scales him up to match)


def stage(lens=56):
    reset(160)
    world_color((0.2, 0.22, 0.3), 0.25)
    area_light((-3.2, -3.0, 3.6), (0, 0, 1.0), 1400, 2.5, (1.0, 0.82, 0.62))       # shop lamp (warm)
    area_light((3.0, 2.8, 2.6), (0, 0, 1.1), 900, 1.6, (0.45, 0.65, 1.0))        # window rim (cool)
    area_light((2.5, -4.0, 1.0), (0, 0, 1.0), 200, 4.0, (0.85, 0.9, 1.0))        # soft fill
    area_light((-2.0, 3.0, 1.5), (0, 0, 1.2), 500, 1.0, (1.0, 0.4, 0.7))         # neon sign bounce
    persp_camera((0.85, -3.5, 1.55), (0, 0, 1.12), lens=lens)


def main():
    os.makedirs(os.path.join(OUT, "droids"), exist_ok=True)
    for name, fn in DROIDS.items():
        if ONLY and name not in ONLY:
            continue
        stage(LENS.get(name, 56))
        body, head, eyes = fn()
        render(f"droids/{name}.png", R, R)
        # happy: perk up, tilt head, brighten eyes
        head.rotation_euler = (math.radians(-8), math.radians(10), math.radians(-8))
        head.location.z += 0.04
        for m in eyes:
            b = m.node_tree.nodes["Principled BSDF"]
            b.inputs["Emission Strength"].default_value *= 1.8
        render(f"droids/{name}_happy.png", R, R)


if __name__ == "__main__":
    main()

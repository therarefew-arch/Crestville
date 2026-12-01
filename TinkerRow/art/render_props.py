"""Renders the repair-stage props: each droid's open chassis (with part sockets) and its
hatch cover, plus the screw, screwdriver, power toggle, scanner, credit chip and parts tray.

All props use the same slightly tilted top-down camera and studio lighting as the
parts, so everything sits together on the workbench.

Output: web/assets/props/*.png, props.json (socket and screw positions in pixels)
"""
import json
import math
import os
import random
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bpy  # noqa: E402
from bpy_extras.object_utils import world_to_camera_view  # noqa: E402
from mathutils import Matrix, Vector  # noqa: E402

from common import (OUT, area_light, assign, bevel, box, ceramic, cone, curve_tube, cyl, emit, glass,  # noqa: E402
                    metal, ortho_camera, paint, plastic, render, reset, rounded_rect_mesh, shadow_catcher,
                    smooth, sphere, torus, world_color, boolean, worn_paint, _principled)

ONLY = [a for a in sys.argv if a.startswith("only=")]
ONLY = ONLY[0][5:].split(",") if ONLY else None
PX = 200
VIEW = Vector((-0.12, 0.2, -1.0)).normalized()

STEEL = lambda: metal("Steel", (0.62, 0.63, 0.65), 0.3)
DARK = lambda: metal("DarkSteel", (0.16, 0.16, 0.18), 0.4)
CHROME = lambda: metal("Chrome", (0.86, 0.87, 0.9), 0.08, 0.05)
BRASS = lambda: metal("Brass", (0.78, 0.56, 0.24), 0.28)

DROID_PAINT = {
    "pim": ((0.88, 0.88, 0.86), (0.2, 0.95, 0.85)),
    "gus": ((0.78, 0.26, 0.0), (0.2, 0.9, 1.0)),
    "volta": ((0.16, 0.015, 0.08), (1.0, 0.4, 0.8)),
    "tick": ((0.06, 0.45, 0.42), (0.4, 1.0, 0.4)),
    "rook": ((0.03, 0.05, 0.1), (0.3, 0.8, 1.0)),
}

CH_W, CH_H = 3.2, 3.8                      # chassis size in units
SOCKETS = [(-0.72, 0.86), (0.72, 0.86), (-0.72, -0.86), (0.72, -0.86)]
SCREWS = [(-1.38, 1.68), (1.38, 1.68), (-1.38, -1.68), (1.38, -1.68)]


def stage(center=(0, 0, 0)):
    reset(128)
    world_color((0.55, 0.6, 0.7), 0.35)
    area_light((-2.5, 3.0, 5.0), (0, 0, 0), 650, 4.5, (1.0, 0.93, 0.82))
    area_light((3.0, -2.5, 3.0), (0, 0, 0), 140, 5.0, (0.75, 0.85, 1.0))
    shadow_catcher(30)


def camera(w_units, h_units, center=(0, 0, 0)):
    c = Vector(center)
    cam = ortho_camera(tuple(c - VIEW * 20), (0, 0, 0), max(w_units, h_units))
    zc = -VIEW
    yc = (Vector((0, 1, 0)) - zc * Vector((0, 1, 0)).dot(zc)).normalized()
    cam.rotation_euler = Matrix((yc.cross(zc), yc, zc)).transposed().to_euler()
    return cam


def to_px(cam, co, W, H):
    v = world_to_camera_view(bpy.context.scene, cam, Vector(co))
    return [round(v.x * W, 1), round((1 - v.y) * H, 1)]


def pcb_mat():
    m, nt, b = _principled("PCB")
    tc = nt.nodes.new("ShaderNodeTexCoord")
    vor = nt.nodes.new("ShaderNodeTexVoronoi")
    vor.feature = "DISTANCE_TO_EDGE"
    vor.distance = "MANHATTAN"
    vor.inputs["Scale"].default_value = 3.5
    nt.links.new(tc.outputs["Object"], vor.inputs["Vector"])
    ramp = nt.nodes.new("ShaderNodeValToRGB")
    ramp.color_ramp.elements[0].position = 0.0
    ramp.color_ramp.elements[1].position = 0.03
    ramp.color_ramp.elements[0].color = (1, 1, 1, 1)
    ramp.color_ramp.elements[1].color = (0, 0, 0, 1)
    nt.links.new(vor.outputs["Distance"], ramp.inputs["Fac"])
    mix = nt.nodes.new("ShaderNodeMix"); mix.data_type = "RGBA"
    mix.inputs[6].default_value = (0.02, 0.07, 0.12, 1)
    mix.inputs[7].default_value = (0.75, 0.55, 0.25, 1)
    nt.links.new(ramp.outputs["Color"], mix.inputs[0])
    nt.links.new(mix.outputs[2], b.inputs["Base Color"])
    nt.links.new(ramp.outputs["Color"], b.inputs["Metallic"])
    b.inputs["Roughness"].default_value = 0.35
    b.inputs["Coat Weight"].default_value = 0.6
    b.inputs["Emission Color"].default_value = (0.2, 0.8, 1.0, 1)
    em = nt.nodes.new("ShaderNodeMath"); em.operation = "MULTIPLY"; em.inputs[1].default_value = 0.25
    nt.links.new(ramp.outputs["Color"], em.inputs[0])
    nt.links.new(em.outputs[0], b.inputs["Emission Strength"])
    return m


def chassis(name):
    body_rgb, glow_rgb = DROID_PAINT[name]
    shell = paint(f"Shell_{name}", body_rgb, 0.28, 0.8)
    glow = emit(f"Glow_{name}", glow_rgb, 5)
    # outer shell: a tray with thick walls
    outer = rounded_rect_mesh("Outer", CH_W, CH_H, 0.42, 0.35)
    inner = rounded_rect_mesh("Inner", CH_W - 0.36, CH_H - 0.36, 0.6, 0.22)
    inner.location.z = 0.1
    boolean(outer, inner)
    bevel(outer, 0.04, 4); smooth(outer); assign(outer, shell)
    # screw bosses in the corners (where the hatch screws go)
    for x, y in SCREWS:
        cyl(0.16, 0.42, (x, y, 0.21), mat=shell, bev=0.03)
        cyl(0.06, 0.05, (x, y, 0.42), mat=DARK(), bev=0.01)
    # board
    rounded_rect_mesh("Board", CH_W - 0.4, CH_H - 0.4, 0.04, 0.2).location.z = 0.1
    b = bpy.context.scene.objects["Board"]; assign(b, pcb_mat())
    # sockets: recessed bays with clips and a contact strip
    sock = metal("SocketMetal", (0.32, 0.33, 0.36), 0.35)
    for sx, sy in SOCKETS:
        frame = rounded_rect_mesh("Sock", 1.2, 1.4, 0.08, 0.12)
        hole = rounded_rect_mesh("SockHole", 1.06, 1.26, 0.3, 0.08)
        hole.location.z = 0.04
        boolean(frame, hole)
        frame.location = (sx, sy, 0.14)
        bevel(frame, 0.015, 2); smooth(frame); assign(frame, sock)
        box((1.04, 1.24, 0.01), (sx, sy, 0.15), plastic("SockFloor", (0.03, 0.035, 0.04), 0.9), bev=0)
        for dx in (-0.5, 0.5):
            box((0.05, 0.28, 0.12), (sx + dx, sy, 0.2), BRASS(), bev=0.015)
        box((0.5, 0.06, 0.02), (sx, sy - 0.64, 0.23), glow, bev=0.005)
    # wiring looms between sockets
    random.seed(len(name))
    cols = [(0.7, 0.1, 0.05), (0.9, 0.7, 0.1), (0.1, 0.3, 0.8), (0.9, 0.9, 0.9)]
    for i in range(7):
        y = random.uniform(-0.2, 0.2)
        pts = [(-1.35, y + random.uniform(-0.1, 0.1), 0.16), (-0.6, y + 0.12, 0.2), (0.0, y - 0.1, 0.24), (0.6, y + 0.1, 0.2), (1.35, y, 0.16)]
        curve_tube(f"Wire{i}", pts, 0.028, plastic(f"WireC{i%4}", cols[i % 4], 0.4))
    for i, y in enumerate((-1.72, 1.72)):
        box((0.8, 0.14, 0.1), (0, y, 0.2), DARK(), bev=0.02)
        for k in range(6):
            sphere(0.02, (-0.3 + k * 0.12, y, 0.26), emit(f"Pin{i}{k}", glow_rgb if k % 2 else (1.0, 0.6, 0.2), 4), segs=10)


def hatch(name):
    body_rgb, glow_rgb = DROID_PAINT[name]
    shell = worn_paint(f"Hatch_{name}", body_rgb, (0.55, 0.56, 0.58), wear=0.72, rough=0.3)
    plate = rounded_rect_mesh("Plate", CH_W + 0.06, CH_H + 0.06, 0.14, 0.36)
    plate.location.z = 0.42
    for x, y in SCREWS:
        bpy.ops.mesh.primitive_cylinder_add(radius=0.11, depth=1, location=(x, y, 0.5), vertices=32)
        boolean(plate, bpy.context.object)
    bevel(plate, 0.04, 4); smooth(plate); assign(plate, shell)
    for x, y in SCREWS:  # countersink rings
        torus(0.14, 0.02, (x, y, 0.56), mat=STEEL())
    # panel lines + vent
    groove = plastic("Groove", (0.02, 0.02, 0.02), 0.6)
    box((CH_W - 0.7, 0.02, 0.01), (0, 0.95, 0.565), groove, bev=0)
    box((CH_W - 0.7, 0.02, 0.01), (0, -1.1, 0.565), groove, bev=0)
    for i in range(9):
        box((1.4, 0.06, 0.03), (-0.4, 0.55 - i * 0.12, 0.565), DARK(), bev=0.01)
    # label + glowing status bar
    box((0.9, 0.55, 0.006), (0.85, -1.45, 0.565), plastic("Label", (0.95, 0.9, 0.5), 0.5), bev=0)
    box((0.7, 0.06, 0.008), (0.85, -1.33, 0.57), plastic("LabelInk", (0.1, 0.1, 0.1), 0.5), bev=0)
    for k in range(3):
        box((0.55 - k * 0.12, 0.04, 0.008), (0.85 - k * 0.06, -1.47 - k * 0.08, 0.57), plastic("LabelInk"), bev=0)
    box((0.9, 0.08, 0.03), (-0.85, -1.45, 0.57), emit(f"HGlow_{name}", glow_rgb, 6), bev=0.01)
    # serial plate
    box((0.6, 0.25, 0.02), (0.9, 1.45, 0.565), STEEL(), bev=0.01)


def render_chassis_set():
    meta = {"chassis": {}}
    W = H = None
    for name in DROID_PAINT:
        if ONLY and name not in ONLY and "chassis" not in ONLY:
            continue
        stage()
        chassis(name)
        cam = camera(CH_W + 0.6, CH_H + 0.6)
        W = int(round((CH_W + 0.6) * PX)); H = int(round((CH_H + 0.6) * PX))
        render(f"props/chassis_{name}.png", W, H)
        meta["chassis"] = {
            "image": [W, H],
            "sockets": [to_px(cam, (x, y, 0.15), W, H) for x, y in SOCKETS],
            "screws": [to_px(cam, (x, y, 0.56), W, H) for x, y in SCREWS],
            "socketPx": PX,
        }
        # hatch on its own
        for o in list(bpy.data.objects):
            if o.type in ("MESH", "CURVE") and o.name != "ShadowCatcher":
                bpy.data.objects.remove(o, do_unlink=True)
        hatch(name)
        render(f"props/hatch_{name}.png", W, H)
    return meta


def screw():
    stage()
    head = cyl(0.32, 0.1, (0, 0, 0.05), mat=CHROME(), bev=0.045, segs=5)
    for rot in (0, math.pi / 2):
        boolean(head, box((0.42, 0.07, 0.2), (0, 0, 0.12), CHROME(), bev=0.02, rot=(0, 0, rot)))
    cyl(0.06, 0.02, (0, 0, 0.06), mat=DARK(), bev=0)
    camera(0.9, 0.9)
    render("props/screw.png", 120, 120)


def screwdriver():
    stage()
    grip = plastic("Grip", (0.95, 0.45, 0.05), 0.3, 0.2)
    cyl(0.17, 1.1, (-0.9, 0, 0.17), rot=(0, math.pi / 2, 0), mat=grip, verts=8, bev=0.06, segs=4)
    for i in range(8):
        a = i * math.pi / 4 + math.pi / 8
        box((0.9, 0.05, 0.03), (-0.9, 0.17 * math.cos(a), 0.17 + 0.17 * math.sin(a)), plastic("GripRubber", (0.08, 0.08, 0.08), 0.7),
            bev=0.01, rot=(a, 0, 0))
    cyl(0.12, 0.12, (-0.28, 0, 0.17), rot=(0, math.pi / 2, 0), mat=plastic("Ferrule", (0.08, 0.08, 0.08), 0.5), bev=0.03)
    cyl(0.05, 1.3, (0.4, 0, 0.17), rot=(0, math.pi / 2, 0), mat=CHROME(), bev=0.01)
    cone(0.05, 0.0, 0.14, (1.12, 0, 0.17), rot=(0, math.pi / 2, 0), mat=CHROME(), verts=4)
    sphere(0.06, (-1.47, 0, 0.17), emit("SDGlow", (0.3, 0.9, 1.0), 5), scale=(0.4, 1, 1))
    camera(3.2, 0.6, (0.1, 0, 0))
    render("props/screwdriver.png", 640, 120)


def toggle():
    for state in ("off", "on"):
        stage()
        box((1.4, 1.8, 0.16), (0, 0, 0.08), DARK(), bev=0.06)
        box((1.2, 1.6, 0.02), (0, 0, 0.16), metal("Plate", (0.3, 0.31, 0.34), 0.3, brushed=True), bev=0.01)
        for x, y in ((-0.55, 0.75), (0.55, 0.75), (-0.55, -0.75), (0.55, -0.75)):
            cyl(0.05, 0.03, (x, y, 0.18), mat=CHROME(), bev=0.01)
        cyl(0.28, 0.12, (0, -0.1, 0.2), mat=CHROME(), bev=0.03)
        ang = -0.55 if state == "off" else 0.55
        lever = cyl(0.07, 0.8, (0, -0.1 + 0.4 * math.sin(ang), 0.24 + 0.4 * math.cos(ang)), rot=(-ang, 0, 0), mat=CHROME(), bev=0.02)
        sphere(0.13, (0, -0.1 + 0.8 * math.sin(ang), 0.24 + 0.8 * math.cos(ang)),
               plastic("Knob", (0.85, 0.1, 0.05), 0.25) if state == "off" else plastic("KnobOn", (0.1, 0.75, 0.3), 0.25))
        lamp = emit("LampOff", (0.6, 0.05, 0.02), 3) if state == "off" else emit("LampOn", (0.2, 1.0, 0.45), 14)
        sphere(0.11, (0, 0.62, 0.2), lamp, scale=(1, 1, 0.7))
        torus(0.12, 0.025, (0, 0.62, 0.2), mat=CHROME())
        camera(1.9, 1.9)
        render(f"props/toggle_{state}.png", 300, 300)


def scanner():
    stage()
    body = plastic("ScanBody", (0.9, 0.9, 0.88), 0.25)
    box((0.9, 1.5, 0.22), (0, 0, 0.11), body, bev=0.12, segs=5)
    box((0.7, 0.75, 0.03), (0, 0.28, 0.225), plastic("Bezel", (0.03, 0.03, 0.04), 0.3), bev=0.03)
    box((0.62, 0.66, 0.01), (0, 0.28, 0.24), emit("Screen", (0.15, 0.75, 0.65), 1.5), bev=0.0)
    for i in range(5):  # waveform on the screen
        box((0.04, 0.08 + 0.1 * abs(math.sin(i * 1.3)), 0.005), (-0.2 + i * 0.1, 0.24, 0.247), emit("Wave", (0.6, 1.0, 0.9), 6), bev=0)
    cone(0.12, 0.05, 0.35, (0, 0.88, 0.11), rot=(-math.pi / 2, 0, 0), mat=DARK(), verts=32)
    sphere(0.05, (0, 1.06, 0.11), emit("ProbeTip", (1.0, 0.5, 0.2), 10))
    for i, c in enumerate(((0.9, 0.2, 0.1), (0.1, 0.6, 0.9))):
        cyl(0.08, 0.05, (-0.18 + i * 0.36, -0.35, 0.24), mat=plastic(f"Btn{i}", c, 0.3), bev=0.02)
    box((0.5, 0.05, 0.02), (0, -0.58, 0.23), DARK(), bev=0.01)
    camera(1.5, 2.4, (0, 0.15, 0))
    render("props/scanner.png", 240, 384)


def coin():
    stage()
    cyl(0.4, 0.1, (0, 0, 0.05), mat=metal("CoinGold", (0.95, 0.7, 0.3), 0.18), verts=6, bev=0.04, segs=4)
    cyl(0.25, 0.02, (0, 0, 0.1), mat=emit("CoinGlow", (0.3, 0.95, 1.0), 4), verts=6, bev=0)
    cyl(0.18, 0.04, (0, 0, 0.1), mat=metal("CoinGold"), verts=6, bev=0.01)
    camera(1.0, 1.0)
    render("props/coin.png", 128, 128)


def tray():
    stage()
    t = rounded_rect_mesh("Tray", 5.6, 1.7, 0.25, 0.2)
    for i in range(4):
        cut = rounded_rect_mesh("TCut", 1.2, 1.4, 0.4, 0.12)
        cut.location = (-2.1 + i * 1.4, 0, 0.06)
        boolean(t, cut)
    bevel(t, 0.03, 3); smooth(t); assign(t, plastic("TrayPlastic", (0.12, 0.14, 0.17), 0.45))
    for i in range(4):
        box((0.4, 0.05, 0.01), (-2.1 + i * 1.4, -0.78, 0.255), emit("TrayGlow", (0.3, 0.9, 1.0), 3), bev=0)
    cam = camera(5.9, 1.95)
    W, H = int(5.9 * PX * 0.5), int(1.95 * PX * 0.5)
    render("props/tray.png", W, H)
    return {"tray": {"image": [W, H], "slots": [to_px(cam, (-2.1 + i * 1.4, 0, 0.06), W, H) for i in range(4)], "px": PX * 0.5}}


if __name__ == "__main__":
    os.makedirs(os.path.join(OUT, "props"), exist_ok=True)
    meta = {}
    meta.update(render_chassis_set())
    if not ONLY or "small" in ONLY:
        screw(); screwdriver(); toggle(); scanner(); coin()
    if not ONLY or "tray" in ONLY:
        meta.update(tray())
    if not ONLY:
        with open(os.path.join(OUT, "props", "props.json"), "w") as f:
            json.dump(meta, f, indent=1)

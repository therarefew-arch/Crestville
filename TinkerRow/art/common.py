"""Shared helpers for the Tinker Row Blender art scripts.

Every script in this folder builds its scene from code and renders it with Cycles.
Run a script with either:
    blender -b -P TinkerRow/art/render_tiles.py
or, with the `bpy` module installed (pip install bpy):
    python TinkerRow/art/render_tiles.py
"""
import math
import os
import sys

import bpy  # noqa: I001 (bpy must load before bmesh)
import bmesh
from mathutils import Vector

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.normpath(os.path.join(HERE, "..", "web", "assets"))
os.makedirs(OUT, exist_ok=True)

QUICK = "--quick" in sys.argv  # low sample previews
_mat_cache = {}


# ----------------------------------------------------------------- scene
def reset(samples=96):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    _mat_cache.clear()
    s = bpy.context.scene
    s.render.engine = "CYCLES"
    s.cycles.device = "CPU"
    s.cycles.samples = 16 if QUICK else samples
    s.cycles.use_denoising = True
    s.cycles.use_adaptive_sampling = True
    s.cycles.max_bounces = 8
    s.cycles.transmission_bounces = 8
    s.render.film_transparent = True
    s.render.image_settings.file_format = "PNG"
    s.render.image_settings.color_mode = "RGBA"
    s.view_settings.view_transform = "AgX"
    s.view_settings.look = "AgX - Medium High Contrast"
    world = bpy.data.worlds.new("World")
    s.world = world
    world.use_nodes = True
    bg = world.node_tree.nodes["Background"]
    bg.inputs[0].default_value = (0.05, 0.055, 0.07, 1)
    bg.inputs[1].default_value = 0.6
    return s


def world_color(rgb, strength):
    bg = bpy.context.scene.world.node_tree.nodes["Background"]
    bg.inputs[0].default_value = (*rgb, 1)
    bg.inputs[1].default_value = strength


def render(path, w, h):
    s = bpy.context.scene
    s.render.resolution_x = w
    s.render.resolution_y = h
    s.render.resolution_percentage = 100
    s.render.filepath = os.path.join(OUT, path)
    if path.endswith(".jpg"):
        s.render.image_settings.file_format = "JPEG"
        s.render.image_settings.color_mode = "RGB"
        s.render.image_settings.quality = 88
    else:
        s.render.image_settings.file_format = "PNG"
        s.render.image_settings.color_mode = "RGBA"
    bpy.ops.render.render(write_still=True)
    print("rendered", path)


def ortho_camera(loc, rot_deg, scale):
    bpy.ops.object.camera_add(location=loc, rotation=[math.radians(a) for a in rot_deg])
    cam = bpy.context.object
    cam.data.type = "ORTHO"
    cam.data.ortho_scale = scale
    bpy.context.scene.camera = cam
    return cam


def persp_camera(loc, look_at, lens=50, dof_obj=None, fstop=2.8):
    bpy.ops.object.camera_add(location=loc)
    cam = bpy.context.object
    cam.data.lens = lens
    direction = Vector(look_at) - Vector(loc)
    cam.rotation_euler = direction.to_track_quat("-Z", "Y").to_euler()
    if dof_obj is not None:
        cam.data.dof.use_dof = True
        cam.data.dof.focus_distance = direction.length if dof_obj is True else 0
        if dof_obj is not True:
            cam.data.dof.focus_object = dof_obj
        cam.data.dof.aperture_fstop = fstop
    bpy.context.scene.camera = cam
    return cam


def area_light(loc, look_at, energy, size=2.0, color=(1, 1, 1), shape="DISK"):
    bpy.ops.object.light_add(type="AREA", location=loc)
    l = bpy.context.object
    l.data.energy = energy
    l.data.size = size
    l.data.shape = shape
    l.data.color = color
    l.visible_camera = False  # light the scene, never appear in it
    l.visible_transmission = False
    d = Vector(look_at) - Vector(loc)
    l.rotation_euler = d.to_track_quat("-Z", "Y").to_euler()
    return l


def point_light(loc, energy, color=(1, 1, 1), radius=0.1):
    bpy.ops.object.light_add(type="POINT", location=loc)
    l = bpy.context.object
    l.data.energy = energy
    l.data.color = color
    l.data.shadow_soft_size = radius
    l.visible_camera = False
    l.visible_transmission = False
    return l


def shadow_catcher(size=10, z=0.0):
    bpy.ops.mesh.primitive_plane_add(size=size, location=(0, 0, z))
    p = bpy.context.object
    p.is_shadow_catcher = True
    p.name = "ShadowCatcher"
    return p


# ------------------------------------------------------------- materials
_mat_cache = {}


def _principled(name):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    bsdf = nt.nodes["Principled BSDF"]
    return m, nt, bsdf


def _noise_rough(nt, bsdf, base, var, scale=40.0, detail=8.0):
    """Drive roughness with noise for wear/fingerprint variation."""
    tc = nt.nodes.new("ShaderNodeTexCoord")
    nz = nt.nodes.new("ShaderNodeTexNoise")
    nz.inputs["Scale"].default_value = scale
    nz.inputs["Detail"].default_value = detail
    nt.links.new(tc.outputs["Object"], nz.inputs["Vector"])
    mr = nt.nodes.new("ShaderNodeMapRange")
    mr.inputs["To Min"].default_value = max(0.0, base - var)
    mr.inputs["To Max"].default_value = min(1.0, base + var)
    nt.links.new(nz.outputs["Fac"], mr.inputs["Value"])
    nt.links.new(mr.outputs["Result"], bsdf.inputs["Roughness"])
    return nz


def _bump(nt, bsdf, strength=0.08, scale=200.0, kind="noise"):
    tc = nt.nodes.new("ShaderNodeTexCoord")
    if kind == "noise":
        tex = nt.nodes.new("ShaderNodeTexNoise")
        tex.inputs["Scale"].default_value = scale
        tex.inputs["Detail"].default_value = 10
        out = tex.outputs["Fac"]
    else:  # brushed: stretched noise
        mp = nt.nodes.new("ShaderNodeMapping")
        mp.inputs["Scale"].default_value = (1, 1, 60)
        nt.links.new(tc.outputs["Object"], mp.inputs["Vector"])
        tex = nt.nodes.new("ShaderNodeTexNoise")
        tex.inputs["Scale"].default_value = scale
        tex.inputs["Detail"].default_value = 6
        nt.links.new(mp.outputs["Vector"], tex.inputs["Vector"])
        out = tex.outputs["Fac"]
    if kind == "noise":
        nt.links.new(tc.outputs["Object"], tex.inputs["Vector"])
    b = nt.nodes.new("ShaderNodeBump")
    b.inputs["Strength"].default_value = strength
    b.inputs["Distance"].default_value = 0.003
    nt.links.new(out, b.inputs["Height"])
    nt.links.new(b.outputs["Normal"], bsdf.inputs["Normal"])


def metal(name, rgb=(0.6, 0.6, 0.6), rough=0.3, var=0.12, brushed=False, bump=0.04):
    key = ("metal", name)
    if key in _mat_cache:
        return _mat_cache[key]
    m, nt, b = _principled(name)
    b.inputs["Base Color"].default_value = (*rgb, 1)
    b.inputs["Metallic"].default_value = 1.0
    _noise_rough(nt, b, rough, var)
    _bump(nt, b, bump, 300 if not brushed else 30, "brushed" if brushed else "noise")
    _mat_cache[key] = m
    return m


def paint(name, rgb, rough=0.35, coat=0.3, var=0.08, bump=0.02):
    key = ("paint", name)
    if key in _mat_cache:
        return _mat_cache[key]
    m, nt, b = _principled(name)
    b.inputs["Base Color"].default_value = (*rgb, 1)
    b.inputs["Coat Weight"].default_value = coat
    b.inputs["Coat Roughness"].default_value = 0.15
    _noise_rough(nt, b, rough, var)
    if bump:
        _bump(nt, b, bump, 150)
    _mat_cache[key] = m
    return m


def worn_paint(name, rgb, metal_rgb=(0.55, 0.5, 0.45), wear=0.62, rough=0.4):
    """Painted metal with chipped edges showing metal underneath (noise mask)."""
    key = ("worn", name)
    if key in _mat_cache:
        return _mat_cache[key]
    m, nt, b = _principled(name)
    tc = nt.nodes.new("ShaderNodeTexCoord")
    nz = nt.nodes.new("ShaderNodeTexNoise")
    nz.inputs["Scale"].default_value = 9
    nz.inputs["Detail"].default_value = 12
    nz.inputs["Roughness"].default_value = 0.7
    nt.links.new(tc.outputs["Object"], nz.inputs["Vector"])
    ramp = nt.nodes.new("ShaderNodeValToRGB")
    ramp.color_ramp.elements[0].position = wear
    ramp.color_ramp.elements[1].position = wear + 0.04
    nt.links.new(nz.outputs["Fac"], ramp.inputs["Fac"])
    mix = nt.nodes.new("ShaderNodeMix")
    mix.data_type = "RGBA"
    mix.inputs[6].default_value = (*rgb, 1)
    mix.inputs[7].default_value = (*metal_rgb, 1)
    nt.links.new(ramp.outputs["Color"], mix.inputs[0])
    nt.links.new(mix.outputs[2], b.inputs["Base Color"])
    nt.links.new(ramp.outputs["Color"], b.inputs["Metallic"])
    mr = nt.nodes.new("ShaderNodeMapRange")
    mr.inputs["To Min"].default_value = rough
    mr.inputs["To Max"].default_value = 0.25
    nt.links.new(ramp.outputs["Color"], mr.inputs["Value"])
    nt.links.new(mr.outputs["Result"], b.inputs["Roughness"])
    _bump(nt, b, 0.03, 200)
    _mat_cache[key] = m
    return m


def glass(name, rgb=(1, 1, 1), rough=0.02, ior=1.45):
    key = ("glass", name)
    if key in _mat_cache:
        return _mat_cache[key]
    m, nt, b = _principled(name)
    b.inputs["Base Color"].default_value = (*rgb, 1)
    b.inputs["Transmission Weight"].default_value = 1.0
    b.inputs["Roughness"].default_value = rough
    b.inputs["IOR"].default_value = ior
    _mat_cache[key] = m
    return m


def emit(name, rgb, strength=6.0):
    key = ("emit", name)
    if key in _mat_cache:
        return _mat_cache[key]
    m, nt, b = _principled(name)
    b.inputs["Base Color"].default_value = (*rgb, 1)
    b.inputs["Emission Color"].default_value = (*rgb, 1)
    b.inputs["Emission Strength"].default_value = strength
    _mat_cache[key] = m
    return m


def plastic(name, rgb=(0.5, 0.5, 0.5), rough=0.35, sss=0.0):
    key = ("plastic", name)
    if key in _mat_cache:
        return _mat_cache[key]
    m, nt, b = _principled(name)
    b.inputs["Base Color"].default_value = (*rgb, 1)
    b.inputs["Roughness"].default_value = rough
    if sss:
        b.inputs["Subsurface Weight"].default_value = sss
        b.inputs["Subsurface Radius"].default_value = (0.05, 0.04, 0.03)
        b.inputs["Subsurface Scale"].default_value = 0.05
    _noise_rough(nt, b, rough, 0.06, 80)
    _mat_cache[key] = m
    return m


def wood(name, light, dark, scale=3.0, rough=0.45):
    key = ("wood", name)
    if key in _mat_cache:
        return _mat_cache[key]
    m, nt, b = _principled(name)
    tc = nt.nodes.new("ShaderNodeTexCoord")
    mp = nt.nodes.new("ShaderNodeMapping")
    mp.inputs["Scale"].default_value = (1, 14, 1)
    nt.links.new(tc.outputs["Object"], mp.inputs["Vector"])
    wave = nt.nodes.new("ShaderNodeTexWave")
    wave.wave_type = "RINGS"
    wave.inputs["Scale"].default_value = scale
    wave.inputs["Distortion"].default_value = 9
    wave.inputs["Detail"].default_value = 6
    wave.inputs["Detail Scale"].default_value = 1.5
    nt.links.new(mp.outputs["Vector"], wave.inputs["Vector"])
    ramp = nt.nodes.new("ShaderNodeValToRGB")
    ramp.color_ramp.elements[0].color = (*dark, 1)
    ramp.color_ramp.elements[1].color = (*light, 1)
    nt.links.new(wave.outputs["Fac"], ramp.inputs["Fac"])
    nt.links.new(ramp.outputs["Color"], b.inputs["Base Color"])
    b.inputs["Coat Weight"].default_value = 0.25
    b.inputs["Coat Roughness"].default_value = 0.3
    _noise_rough(nt, b, rough, 0.1, 30)
    bump = nt.nodes.new("ShaderNodeBump")
    bump.inputs["Strength"].default_value = 0.08
    nt.links.new(wave.outputs["Fac"], bump.inputs["Height"])
    nt.links.new(bump.outputs["Normal"], b.inputs["Normal"])
    _mat_cache[key] = m
    return m


def ceramic(name, rgb=(0.9, 0.88, 0.8), rough=0.18):
    """Bone/ivory tile face: subtle subsurface, glossy coat, faint mottling."""
    key = ("ceramic", name)
    if key in _mat_cache:
        return _mat_cache[key]
    m, nt, b = _principled(name)
    tc = nt.nodes.new("ShaderNodeTexCoord")
    nz = nt.nodes.new("ShaderNodeTexNoise")
    nz.inputs["Scale"].default_value = 3
    nz.inputs["Detail"].default_value = 4
    nt.links.new(tc.outputs["Object"], nz.inputs["Vector"])
    ramp = nt.nodes.new("ShaderNodeValToRGB")
    ramp.color_ramp.elements[0].color = (rgb[0] * 0.92, rgb[1] * 0.9, rgb[2] * 0.84, 1)
    ramp.color_ramp.elements[1].color = (*rgb, 1)
    nt.links.new(nz.outputs["Fac"], ramp.inputs["Fac"])
    nt.links.new(ramp.outputs["Color"], b.inputs["Base Color"])
    b.inputs["Roughness"].default_value = rough
    b.inputs["Coat Weight"].default_value = 0.6
    b.inputs["Coat Roughness"].default_value = 0.08
    b.inputs["Subsurface Weight"].default_value = 0.15
    b.inputs["Subsurface Radius"].default_value = (0.3, 0.2, 0.12)
    b.inputs["Subsurface Scale"].default_value = 0.02
    _mat_cache[key] = m
    return m


def rubber(name, rgb, rough=0.7):
    return plastic(name, rgb, rough)


# ---------------------------------------------------------------- meshes
def assign(obj, mat):
    obj.data.materials.clear()
    obj.data.materials.append(mat)
    return obj


def smooth(obj, angle=35):
    try:
        bpy.context.view_layer.objects.active = obj
        bpy.ops.object.select_all(action="DESELECT")
        obj.select_set(True)
        bpy.ops.object.shade_auto_smooth(angle=math.radians(angle))
    except Exception:
        for p in obj.data.polygons:
            p.use_smooth = True
    return obj


def bevel(obj, width=0.02, segs=3, limit="ANGLE"):
    mod = obj.modifiers.new("Bevel", "BEVEL")
    mod.width = width
    mod.segments = segs
    mod.limit_method = limit
    mod.harden_normals = False
    return obj


def subsurf(obj, levels=2):
    mod = obj.modifiers.new("Subsurf", "SUBSURF")
    mod.levels = levels
    mod.render_levels = levels
    return obj


def box(size, loc=(0, 0, 0), mat=None, bev=0.02, segs=3, rot=(0, 0, 0)):
    bpy.ops.mesh.primitive_cube_add(size=1, location=loc, rotation=rot)
    o = bpy.context.object
    o.scale = size
    bpy.ops.object.transform_apply(scale=True)
    if bev:
        bevel(o, bev, segs)
    smooth(o)
    if mat:
        assign(o, mat)
    return o


def cyl(r, depth, loc=(0, 0, 0), rot=(0, 0, 0), mat=None, verts=48, bev=0.01, segs=2):
    bpy.ops.mesh.primitive_cylinder_add(radius=r, depth=depth, location=loc, rotation=rot, vertices=verts)
    o = bpy.context.object
    if bev:
        bevel(o, bev, segs)
    smooth(o)
    if mat:
        assign(o, mat)
    return o


def cone(r1, r2, depth, loc=(0, 0, 0), rot=(0, 0, 0), mat=None, verts=48, bev=0.0):
    bpy.ops.mesh.primitive_cone_add(radius1=r1, radius2=r2, depth=depth, location=loc, rotation=rot, vertices=verts)
    o = bpy.context.object
    if bev:
        bevel(o, bev, 2)
    smooth(o)
    if mat:
        assign(o, mat)
    return o


def sphere(r, loc=(0, 0, 0), mat=None, scale=(1, 1, 1), segs=48, rot=(0, 0, 0)):
    bpy.ops.mesh.primitive_uv_sphere_add(radius=r, location=loc, segments=segs, ring_count=segs // 2, rotation=rot)
    o = bpy.context.object
    o.scale = scale
    for p in o.data.polygons:
        p.use_smooth = True
    if mat:
        assign(o, mat)
    return o


def torus(R, r, loc=(0, 0, 0), rot=(0, 0, 0), mat=None, maj=64, mino=24):
    bpy.ops.mesh.primitive_torus_add(major_radius=R, minor_radius=r, location=loc, rotation=rot,
                                     major_segments=maj, minor_segments=mino)
    o = bpy.context.object
    for p in o.data.polygons:
        p.use_smooth = True
    if mat:
        assign(o, mat)
    return o


def rounded_rect_mesh(name, w, h, depth, radius, segs=10):
    """A rounded-rectangle slab centred at origin, bottom at z=0."""
    bm = bmesh.new()
    pts = []
    cx, cy = w / 2 - radius, h / 2 - radius
    for cxs, cys, a0 in ((cx, cy, 0), (-cx, cy, 90), (-cx, -cy, 180), (cx, -cy, 270)):
        for i in range(segs + 1):
            a = math.radians(a0 + 90 * i / segs)
            pts.append((cxs + radius * math.cos(a), cys + radius * math.sin(a)))
    vb = [bm.verts.new((x, y, 0)) for x, y in pts]
    face = bm.faces.new(vb)
    ext = bmesh.ops.extrude_face_region(bm, geom=[face])
    for v in ext["geom"]:
        if isinstance(v, bmesh.types.BMVert):
            v.co.z = depth
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    o = bpy.data.objects.new(name, me)
    bpy.context.collection.objects.link(o)
    return o


def curve_tube(name, points, radius, mat=None, closed=False, res=12):
    cu = bpy.data.curves.new(name, "CURVE")
    cu.dimensions = "3D"
    cu.bevel_depth = radius
    cu.bevel_resolution = 6
    cu.resolution_u = res
    sp = cu.splines.new("POLY" if len(points) > 60 else "BEZIER")
    if sp.type == "BEZIER":
        sp.bezier_points.add(len(points) - 1)
        for bp, p in zip(sp.bezier_points, points):
            bp.co = p
            bp.handle_left_type = bp.handle_right_type = "AUTO"
    else:
        sp.points.add(len(points) - 1)
        for bp, p in zip(sp.points, points):
            bp.co = (*p, 1)
    sp.use_cyclic_u = closed
    o = bpy.data.objects.new(name, cu)
    bpy.context.collection.objects.link(o)
    if mat:
        cu.materials.append(mat)
    return o


def boolean(target, cutter, op="DIFFERENCE", apply=True):
    mod = target.modifiers.new("Bool", "BOOLEAN")
    mod.operation = op
    mod.object = cutter
    mod.solver = "EXACT"
    if apply:
        bpy.context.view_layer.objects.active = target
        bpy.ops.object.modifier_apply(modifier=mod.name)
        bpy.data.objects.remove(cutter, do_unlink=True)
    return target


def parent_all(objs, parent):
    for o in objs:
        if o is not parent and o.parent is None:
            o.parent = parent
    return parent


def group(name, objs, loc=(0, 0, 0), rot=(0, 0, 0), scale=1.0):
    """Parent objects under an empty so a part can be placed as a unit."""
    e = bpy.data.objects.new(name, None)
    bpy.context.collection.objects.link(e)
    for o in objs:
        if o.parent is None:
            o.parent = e
    e.location = loc
    e.rotation_euler = [math.radians(a) for a in rot]
    e.scale = (scale, scale, scale)
    return e


def rivets(points, r, mat, z=0.0, normal_axis="Z"):
    out = []
    for p in points:
        s = sphere(r, (p[0], p[1], p[2] if len(p) > 2 else z), mat, scale=(1, 1, 0.55), segs=16)
        out.append(s)
    return out


def delete_all():
    for o in list(bpy.data.objects):
        bpy.data.objects.remove(o, do_unlink=True)

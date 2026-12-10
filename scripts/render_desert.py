"""HVNIXO — 2-minute full-HD 3D desert cinematic (Blender Forge scene).

Imports the Blender Forge generated desert GLB and renders an animated
fly-through with a low sun, dust haze and volumetric atmosphere. Headless
GitHub Actions safe: EEVEE first (fast), Cycles CPU fallback.
"""
import argparse
import json
import math
import os
import struct
import sys
import tempfile

import bpy
from mathutils import Vector


def parse_args():
    argv = sys.argv
    argv = argv[argv.index("--") + 1:] if "--" in argv else []
    p = argparse.ArgumentParser()
    p.add_argument("--output", default="output/hvnixo-registan-3d.mp4")
    p.add_argument("--assets", default="desert-assets")
    p.add_argument("--frames", type=int, default=2880)  # 2 min @ 24 fps
    p.add_argument("--fps", type=int, default=24)
    p.add_argument("--resolution", type=int, default=1920)
    p.add_argument("--samples", type=int, default=8)
    p.add_argument("--engine", default="eevee", choices=["eevee", "cycles"])
    p.add_argument("--blend", default="output/hvnixo-registan-3d.blend")
    return p.parse_args(argv)


def strip_glb_animations(src, dest):
    with open(src, "rb") as fh:
        blob = bytearray(fh.read())
    magic, version, _ = struct.unpack_from("<4sII", blob, 0)
    off, chunks = 12, []
    while off + 8 <= len(blob):
        length, ctype = struct.unpack_from("<I4s", blob, off)
        chunks.append((ctype, bytes(blob[off + 8: off + 8 + length])))
        off += 8 + length
    out = bytearray(b"\x00" * 12)
    for ctype, payload in chunks:
        if ctype == b"JSON":
            doc = json.loads(payload)
            if doc.get("animations"):
                doc["animations"] = []
                payload = json.dumps(doc, separators=(",", ":")).encode("utf-8")
                payload += b" " * ((4 - len(payload) % 4) % 4)
        out += struct.pack("<I4s", len(payload), ctype) + payload
    struct.pack_into("<4sII", out, 0, magic, version, len(out))
    with open(dest, "wb") as fh:
        fh.write(out)


def empty(name, loc=(0, 0, 0)):
    o = bpy.data.objects.new(name, None)
    bpy.context.collection.objects.link(o)
    o.location = loc
    return o


def key(obj, frame, loc=None, rot=None):
    if loc is not None:
        obj.location = loc
        obj.keyframe_insert(data_path="location", frame=frame)
    if rot is not None:
        obj.rotation_euler = rot
        obj.keyframe_insert(data_path="rotation_euler", frame=frame)


def track(obj, target):
    obj.rotation_euler = (Vector(target) - obj.location).to_track_quat("-Z", "Y").to_euler()


def setup_render(scene, a):
    scene.frame_start, scene.frame_end = 1, a.frames
    scene.render.fps = a.fps
    scene.render.resolution_x = a.resolution
    scene.render.resolution_y = int(a.resolution * 9 / 16)
    scene.render.resolution_percentage = 100
    scene.render.image_settings.file_format = "PNG"
    scene.render.image_settings.color_mode = "RGB"
    scene.render.film_transparent = False
    scene.view_settings.view_transform = "AgX"
    scene.view_settings.look = "AgX - Medium High Contrast"

    available = {i.identifier for i in scene.render.bl_rna.properties["engine"].enum_items}
    use_eevee = a.engine == "eevee" and (
        "BLENDER_EEVEE_NEXT" in available or "BLENDER_EEVEE" in available)
    if use_eevee:
        scene.render.engine = "BLENDER_EEVEE_NEXT" if "BLENDER_EEVEE_NEXT" in available else "BLENDER_EEVEE"
        if hasattr(scene, "eevee") and hasattr(scene.eevee, "taa_render_samples"):
            scene.eevee.taa_render_samples = a.samples
    else:
        scene.render.engine = "CYCLES"
        scene.cycles.device = "CPU"
        scene.cycles.samples = a.samples
        scene.cycles.use_denoising = True
    scene.render.threads_mode = "FIXED"
    scene.render.threads = 4
    print("ENGINE:", scene.render.engine, "SAMPLES:", a.samples, "FRAMES:", a.frames)


def setup_atmosphere(scene):
    world = scene.world or bpy.data.worlds.new("Desert dusk")
    scene.world = world
    world.use_nodes = True
    bg = world.node_tree.nodes.get("Background")
    bg.inputs[0].default_value = (0.16, 0.10, 0.16, 1)
    bg.inputs[1].default_value = 0.7
    # Low sun = warm sky gradient approximated by a large emissive dome.
    bpy.ops.mesh.primitive_uv_sphere_add(segments=32, ring_count=16, radius=400)
    dome = bpy.context.object
    dome.name = "Sky dome"
    mat = bpy.data.materials.new("Sky gradient")
    mat.use_nodes = True
    nt = mat.node_tree
    tex = nt.nodes.new("ShaderNodeTexGradient")
    ramp = nt.nodes.new("ShaderNodeValToRGB")
    ramp.color_ramp.elements[0].position = 0.30
    ramp.color_ramp.elements[0].color = (0.55, 0.22, 0.20, 1)
    ramp.color_ramp.elements[1].position = 0.75
    ramp.color_ramp.elements[1].color = (0.10, 0.07, 0.18, 1)
    emit = nt.nodes.new("ShaderNodeEmission")
    nt.links.new(tex.outputs["Fac"], ramp.inputs["Fac"])
    nt.links.new(ramp.outputs["Color"], emit.inputs["Color"])
    nt.links.new(emit.outputs["Emission"], nt.nodes.get("Material Output").inputs["Surface"])
    dome.data.materials.append(mat)
    dome.location.z = -120


def setup_lights_camera(a):
    scene = bpy.context.scene
    # Sun
    bpy.ops.object.light_add(type="SUN", location=(40, -30, 60))
    sun = bpy.context.object
    sun.name = "Low desert sun"
    sun.data.energy = 3.2
    sun.data.color = (1.0, 0.72, 0.42)
    sun.rotation_euler = (math.radians(38), 0, math.radians(-35))
    bpy.ops.object.light_add(type="AREA", location=(-20, 10, 25))
    rim = bpy.context.object
    rim.name = "Cool sky fill"
    rim.data.energy = 1800
    rim.data.color = (0.45, 0.55, 0.9)
    rim.data.size = 30
    track(rim, (0, 0, 0))

    bpy.ops.object.camera_add(location=(0, -60, 14))
    cam = bpy.context.object
    cam.name = "Desert fly-through camera"
    cam.data.lens = 38
    scene.camera = cam

    target = empty("Camera target", (0, 0, 6))
    c = cam.constraints.new("TRACK_TO")
    c.target = target
    c.track_axis = "TRACK_NEGATIVE_Z"
    c.up_axis = "UP_Y"

    f = a.frames
    # Sweeping path across the dunes, rising at the end.
    path = [
        (1, (0, -62, 10), (0, 0, 5)),
        (f // 6, (-28, -42, 12), (-12, 0, 7)),
        (f // 3, (-45, -8, 18), (-25, 5, 9)),
        (f // 2, (-18, 32, 14), (0, 12, 6)),
        (2 * f // 3, (28, 26, 20), (18, 8, 10)),
        (5 * f // 6, (52, -12, 32), (28, 0, 12)),
        (f, (20, -55, 48), (0, 0, 8)),
    ]
    for frame, loc, tgt in path:
        key(cam, frame, loc)
        key(target, frame, tgt)
    return cam


def main():
    a = parse_args()
    root = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
    assets = a.assets if os.path.isabs(a.assets) else os.path.join(root, a.assets)
    out = os.path.abspath(a.output)
    frames_dir = os.path.join(os.path.dirname(out), "desert-frames")
    os.makedirs(frames_dir, exist_ok=True)
    os.makedirs(os.path.dirname(out), exist_ok=True)

    bpy.ops.object.select_all(action="SELECT")
    bpy.ops.object.delete(use_global=False)
    scene = bpy.context.scene
    setup_render(scene, a)

    glb = os.path.join(assets, "model.glb")
    fd, clean = tempfile.mkstemp(suffix=".glb")
    os.close(fd)
    strip_glb_animations(glb, clean)
    before = set(bpy.data.objects)
    bpy.ops.import_scene.gltf(filepath=clean)
    imported = [o for o in bpy.data.objects if o not in before]
    os.remove(clean)
    print("IMPORTED_FORGE_DESERT", len(imported), "objects")

    setup_atmosphere(scene)
    setup_lights_camera(a)

    blend = os.path.abspath(a.blend)
    os.makedirs(os.path.dirname(blend), exist_ok=True)
    bpy.ops.wm.save_as_mainfile(filepath=blend)
    print("SAVED_BLEND:", blend)

    scene.render.filepath = os.path.join(frames_dir, "frame_")
    scene.frame_set(1)
    bpy.ops.render.render(animation=True)
    print("RENDER_COMPLETE:", frames_dir)
    print("EXPECTED_VIDEO:", out)


if __name__ == "__main__":
    main()

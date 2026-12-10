"""Blender Forge - Toon & Outline Studio.
Imports model.glb from this folder, builds cel-band materials, an inverted-hull
outline, an anime sky, bloom and optional speed lines. Blender 4.2+ / 5.x.
"""
import bpy, os, math

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
GLB = os.path.join(SCRIPT_DIR, "model.glb")
BANDS = 3
OUTLINE = False
SPEED_LINES = False
WIND = True
FPS = 24
FRAMES = 120

def clear_scene():
    bpy.ops.object.select_all(action="SELECT")
    bpy.ops.object.delete(use_global=False)

def import_model():
    if not os.path.isfile(GLB):
        raise FileNotFoundError("Put model.glb next to this script: " + GLB)
    bpy.ops.import_scene.gltf(filepath=GLB)
    return [o for o in bpy.context.scene.objects if o.type == "MESH"]

def toon_material(name, color):
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    diff = nt.nodes.new("ShaderNodeBsdfDiffuse")
    s2rgb = nt.nodes.new("ShaderNodeShaderToRGB")
    ramp = nt.nodes.new("ShaderNodeValToRGB")
    ramp.color_ramp.interpolation = "CONSTANT"
    shadows = max(2, BANDS)
    for i in range(shadows):
        t = i / max(1, shadows - 1)
        col = (color[0] * (0.36 + 0.64 * t), color[1] * (0.36 + 0.64 * t), color[2] * (0.36 + 0.64 * t), 1)
        if i == 0:
            ramp.color_ramp.elements[0].position = 0.0
            ramp.color_ramp.elements[0].color = col
        elif i == shadows - 1:
            ramp.color_ramp.elements[1].position = 0.98
            ramp.color_ramp.elements[1].color = col
        else:
            el = ramp.color_ramp.elements.new(i / max(1, shadows - 1) * 0.96)
            el.color = col
    emit = nt.nodes.new("ShaderNodeEmission")
    emit.inputs["Strength"].default_value = 1.0
    nt.links.new(diff.outputs[0], s2rgb.inputs[0])
    nt.links.new(s2rgb.outputs[0], ramp.inputs[0])
    nt.links.new(ramp.outputs[0], emit.inputs["Color"])
    nt.links.new(emit.outputs[0], out.inputs["Surface"])
    mat.diffuse_color = (color[0], color[1], color[2], 1)
    return mat

def outline_material():
    mat = bpy.data.materials.new("BF_Outline")
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    emit = nt.nodes.new("ShaderNodeEmission")
    emit.inputs["Color"].default_value = (0.012, 0.014, 0.02, 1)
    emit.inputs["Strength"].default_value = 1.0
    nt.links.new(emit.outputs[0], out.inputs["Surface"])
    return mat

def style_meshes(meshes):
    omat = outline_material()
    for obj in meshes:
        for slot in list(obj.material_slots):
            old = slot.material
            if old is None:
                continue
            base = tuple(old.diffuse_color)[:3] if old.diffuse_color else (0.5, 0.6, 0.4)
            if old.use_nodes:
                bsdf = old.node_tree.nodes.get("Principled BSDF")
                if bsdf and "Base Color" in bsdf.inputs:
                    base = tuple(bsdf.inputs["Base Color"].default_value)[:3]
            slot.material = toon_material("BF_Toon_" + old.name, base)
        if OUTLINE:
            obj.data.materials.append(omat)
            mod = obj.modifiers.new("BF_Outline", "SOLIDIFY")
            mod.thickness = 0.018
            mod.offset = 1.0
            mod.use_flip_normals = True
            mod.material_offset = len(obj.material_slots) - 1

def make_world():
    world = bpy.context.scene.world or bpy.data.worlds.new("BF_World")
    bpy.context.scene.world = world
    world.use_nodes = True
    nt = world.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputWorld")
    bg = nt.nodes.new("ShaderNodeBackground")
    tex = nt.nodes.new("ShaderNodeTexCoord")
    sep = nt.nodes.new("ShaderNodeSeparateXYZ")
    ramp = nt.nodes.new("ShaderNodeValToRGB")
    ramp.color_ramp.elements[0].position = 0.36
    ramp.color_ramp.elements[0].color = (1.0, 0.76, 0.60, 1)
    ramp.color_ramp.elements[1].position = 0.8
    ramp.color_ramp.elements[1].color = (0.28, 0.52, 0.90, 1)
    nt.links.new(tex.outputs["Generated"], sep.inputs[0])
    nt.links.new(sep.outputs["Z"], ramp.inputs[0])
    nt.links.new(ramp.outputs[0], bg.inputs["Color"])
    nt.links.new(bg.outputs[0], out.inputs["Surface"])

def ground_lights():
    bpy.ops.mesh.primitive_plane_add(size=200, location=(0, 0, 0))
    ground = bpy.context.object
    ground.name = "BF_Ground"
    mat = bpy.data.materials.new("BF_Ground")
    mat.use_nodes = True
    bsdf = mat.node_tree.nodes.get("Principled BSDF")
    if bsdf:
        bsdf.inputs["Base Color"].default_value = (0.2431, 0.6078, 0.3098, 1)
        bsdf.inputs["Roughness"].default_value = 0.95
    ground.data.materials.append(mat)
    sun = bpy.data.lights.new("BF_Sun", "SUN")
    sun.energy = 3.2
    sun.angle = math.radians(7)
    sobj = bpy.data.objects.new("BF_Sun", sun)
    bpy.context.collection.objects.link(sobj)
    sobj.rotation_euler = (math.radians(52), 0, math.radians(-38))
    rim = bpy.data.lights.new("BF_Rim", "AREA")
    rim.energy = 380
    rim.size = 6
    robj = bpy.data.objects.new("BF_Rim", rim)
    bpy.context.collection.objects.link(robj)
    robj.location = (-5, 5, -4)
    robj.rotation_euler = (math.radians(60), 0, math.radians(-35))

def make_camera():
    target = bpy.data.objects.new("BF_CameraTarget", None)
    bpy.context.collection.objects.link(target)
    target.location = (0, 1.0, 0)
    cam = bpy.data.cameras.new("BF_Camera")
    cam.lens = 50
    obj = bpy.data.objects.new("BF_Camera", cam)
    bpy.context.collection.objects.link(obj)
    bpy.context.scene.camera = obj
    obj.location = (6.2, 3.2, 8.5)
    con = obj.constraints.new("TRACK_TO")
    con.target = target
    con.track_axis = "TRACK_NEGATIVE_Z"
    con.up_axis = "UP_Y"
    return obj

def speed_lines(camera):
    if not SPEED_LINES:
        return
    verts, faces = [], []
    cx, cy = 0.0, 0.0
    for i in range(48):
        a0 = (i / 48.0) * math.tau
        a1 = a0 + 0.012 + (i % 3) * 0.004
        r0, r1 = 1.15, 2.0
        base = len(verts)
        verts.extend([(math.cos(a0) * r0 + cx, math.sin(a0) * r0 + cy, -2.0)])
        verts.extend([(math.cos(a1) * r0 + cx, math.sin(a1) * r0 + cy, -2.0)])
        verts.extend([(math.cos(a1) * r1 + cx, math.sin(a1) * r1 + cy, -2.0)])
        verts.extend([(math.cos(a0) * r1 + cx, math.sin(a0) * r1 + cy, -2.0)])
        faces.append((base, base + 1, base + 2, base + 3))
    mesh = bpy.data.meshes.new("BF_SpeedLines")
    mesh.from_pydata(verts, [], faces)
    mesh.update()
    obj = bpy.data.objects.new("BF_SpeedLines", mesh)
    bpy.context.collection.objects.link(obj)
    obj.parent = camera
    mat = bpy.data.materials.new("BF_SpeedLineMat")
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    emit = nt.nodes.new("ShaderNodeEmission")
    emit.inputs["Color"].default_value = (1, 1, 1, 1)
    emit.inputs["Strength"].default_value = 1.2
    trans = nt.nodes.new("ShaderNodeBsdfTransparent")
    mix = nt.nodes.new("ShaderNodeMixShader")
    mix.inputs[0].default_value = 0.18
    nt.links.new(trans.outputs[0], mix.inputs[1])
    nt.links.new(emit.outputs[0], mix.inputs[2])
    nt.links.new(mix.outputs[0], out.inputs["Surface"])
    mesh.materials.append(mat)

def bloom():
    scene = bpy.context.scene
    scene.use_nodes = True
    nt = scene.node_tree
    nt.nodes.clear()
    rl = nt.nodes.new("CompositorNodeRLayers")
    glare = nt.nodes.new("CompositorNodeGlare")
    glare.glare_type = "FOG_GLOW"
    glare.quality = "HIGH"
    glare.threshold = 0.9
    glare.size = 7
    comp = nt.nodes.new("CompositorNodeComposite")
    nt.links.new(rl.outputs["Image"], glare.inputs["Image"])
    nt.links.new(glare.outputs["Image"], comp.inputs["Image"])

def wind(meshes):
    if not WIND:
        return
    keys = ["canopy", "frond", "leaf", "strand", "grass", "bush", "culm"]
    for obj in meshes:
        low = obj.name.lower()
        if not any(k in low for k in keys):
            continue
        if not obj.data.vertices:
            continue
        center = sum((obj.matrix_world @ v.co for v in obj.data.vertices), obj.matrix_world.translation.copy()) / len(obj.data.vertices)
        pivot = bpy.data.objects.new("BF_Wind_" + obj.name, None)
        bpy.context.collection.objects.link(pivot)
        pivot.location = center
        obj.parent = pivot
        obj.matrix_parent_inverse = pivot.matrix_world.inverted()
        phase = (abs(hash(obj.name)) % 100) / 100.0 * math.tau
        for f in range(1, FRAMES + 1):
            t = (f - 1) / max(1, FRAMES - 1)
            pivot.rotation_euler[0] = math.sin(t * math.tau * 1.5 + phase) * math.radians(4.5)
            pivot.rotation_euler[2] = math.cos(t * math.tau * 1.1 + phase) * math.radians(2.5)
            pivot.keyframe_insert(data_path="rotation_euler", frame=f)

def setup_render():
    scene = bpy.context.scene
    engines = [e.identifier for e in bpy.types.RenderSettings.bl_rna.properties["engine"].enum_items]
    scene.render.engine = "BLENDER_EEVEE_NEXT" if "BLENDER_EEVEE_NEXT" in engines else "BLENDER_EEVEE"
    scene.render.fps = FPS
    scene.frame_start = 1
    scene.frame_end = FRAMES
    scene.render.resolution_x = 1080
    scene.render.resolution_y = 1080
    scene.render.image_settings.file_format = "PNG"
    scene.render.filepath = os.path.join(SCRIPT_DIR, "toon-render-")
    scene.view_settings.view_transform = "Standard"
    scene.view_settings.look = "None"

def main():
    clear_scene()
    meshes = import_model()
    style_meshes(meshes)
    make_world()
    ground_lights()
    cam = make_camera()
    speed_lines(cam)
    bloom()
    wind(meshes)
    setup_render()
    bpy.context.scene.frame_set(1)
    print("Blender Forge toon scene ready: " + str(len(meshes)) + " meshes, " + str(BANDS) + " bands")

if __name__ == "__main__":
    main()

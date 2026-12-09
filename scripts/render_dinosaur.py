import bpy, math, os, sys, argparse, random
from mathutils import Vector

def args():
    argv = sys.argv
    argv = argv[argv.index("--")+1:] if "--" in argv else []
    p = argparse.ArgumentParser()
    p.add_argument("--output", default="/tmp/dinosaur-cinematic.mp4")
    p.add_argument("--frames", type=int, default=240)
    p.add_argument("--fps", type=int, default=24)
    p.add_argument("--resolution", type=int, default=1280)
    return p.parse_args(argv)

def clear_scene():
    bpy.ops.object.select_all(action="SELECT")
    bpy.ops.object.delete(use_global=False)
    for datablocks in (bpy.data.meshes, bpy.data.curves, bpy.data.materials, bpy.data.cameras, bpy.data.lights):
        pass

def mat(name, color, rough=0.75, metallic=0.0):
    m=bpy.data.materials.new(name); m.diffuse_color=(*color,1); m.use_nodes=True
    bs=m.node_tree.nodes.get("Principled BSDF")
    bs.inputs["Base Color"].default_value=(*color,1)
    bs.inputs["Roughness"].default_value=rough
    bs.inputs["Metallic"].default_value=metallic
    return m

def uv(name, loc, scale, material, seg=24, rings=16):
    bpy.ops.mesh.primitive_uv_sphere_add(segments=seg, ring_count=rings, location=loc)
    o=bpy.context.object; o.name=name; o.scale=scale; o.data.materials.append(material)
    bpy.ops.object.shade_smooth()
    return o

def cone(name, loc, radius, depth, material, vertices=12):
    bpy.ops.mesh.primitive_cone_add(vertices=vertices, radius1=radius, radius2=0.0, depth=depth, location=loc)
    o=bpy.context.object; o.name=name; o.data.materials.append(material)
    return o

def cylinder(name, loc, radius, depth, material, vertices=12):
    bpy.ops.mesh.primitive_cylinder_add(vertices=vertices, radius=radius, depth=depth, location=loc)
    o=bpy.context.object; o.name=name; o.data.materials.append(material)
    return o

def track(obj, target):
    obj.rotation_euler=(Vector(target)-obj.location).to_track_quat("-Z","Y").to_euler()

def key(obj, frame, loc=None, rot=None):
    if loc is not None:
        obj.location=loc; obj.keyframe_insert(data_path="location",frame=frame)
    if rot is not None:
        obj.rotation_euler=rot; obj.keyframe_insert(data_path="rotation_euler",frame=frame)

def build_dino():
    skin=mat("Dinosaur | deep forest teal",(0.075,0.19,0.15),0.82)
    belly=mat("Dinosaur | warm underside",(0.34,0.29,0.17),0.9)
    ridge=mat("Dinosaur | dorsal plates",(0.12,0.25,0.18),0.9)
    eye=mat("Amber eyes",(0.95,0.42,0.035),0.28)
    black=mat("Pupils",(0.012,0.009,0.006),0.2)
    ivory=mat("Ivory teeth",(0.9,0.83,0.62),0.4)
    body=uv("T-Rex | torso",(0,0,2.25),(1.55,0.62,0.82),skin,40,24)
    uv("Chest",(0.85,0,2.35),(0.72,0.57,0.7),skin)
    uv("Belly",(0.15,-0.02,1.82),(1.08,0.56,0.35),belly)
    uv("Neck",(1.22,0,2.8),(0.62,0.48,0.58),skin)
    uv("Skull",(1.78,0,3.12),(0.78,0.49,0.48),skin,32,20)
    uv("Upper jaw",(2.15,0,2.92),(0.62,0.42,0.2),skin)
    jaw=uv("Lower jaw",(2.12,0,2.68),(0.58,0.39,0.14),belly)
    for side in (-1,1):
        uv("Eye socket",(1.98,side*0.405,3.34),(0.19,0.105,0.18),ridge)
        uv("Eye",(2.02,side*0.49,3.35),(0.095,0.045,0.095),eye)
        uv("Pupil",(2.045,side*0.526,3.35),(0.037,0.022,0.055),black,16,12)
        for i in range(5):
            x=1.82+i*0.15
            cone("Upper tooth",(x,side*0.39,2.79),0.055,0.19,ivory,10)
            cone("Lower tooth",(x+0.03,side*0.37,2.79),0.045,0.15,ivory,10).rotation_euler[0]=math.pi
    tail_parts=[]
    for i in range(7):
        x=-1.25-i*0.36; r=0.42-i*0.047
        part=uv("Tail segment %02d"%i,(x,0,2.22-i*0.035),(0.52,r,r*0.88),skin)
        tail_parts.append(part)
    for side in (-1,1):
        a=uv("Tiny forearm",(1.0,side*0.48,2.22),(0.2,0.18,0.43),skin)
        a.rotation_euler[1]=-0.55
        for c in range(2):
            cone("Claw",(1.16,side*(0.49+c*0.08),1.89),0.055,0.16,ivory,8)
    legs=[]
    for side in (-1,1):
        hip=uv("Thigh",(0.0,side*0.42,1.7),(0.46,0.34,0.72),skin)
        shin=uv("Shin",(0.2,side*0.42,0.83),(0.22,0.23,0.62),skin)
        foot=uv("Foot",(0.48,side*0.42,0.35),(0.48,0.3,0.2),skin)
        toes=[]
        for j in range(3):
            toes.append(cone("Toe claw",(0.76,side*0.42+(j-1)*0.16,0.31),0.075,0.22,ivory,9))
        legs.append((hip,shin,foot,toes))
    for i in range(12):
        x=0.75-i*0.23; z=3.02+0.16*math.sin(i/11*math.pi)
        cone("Dorsal scute",(x,0,z),0.13,0.28,ridge,7)
    root=bpy.data.objects.new("Dinosaur motion controller",None); bpy.context.collection.objects.link(root)
    dino_objs=[o for o in bpy.context.scene.objects if o.type=="MESH" and o.name not in ("Ground",)]
    for o in dino_objs:
        world=o.matrix_world.copy(); o.parent=root; o.matrix_world=world
    key(root,1,(-0.65,0,0),(0,0,math.radians(-5)))
    key(root,120,(0.15,0,0),(0,0,math.radians(0)))
    key(root,240,(0.75,0,0),(0,0,math.radians(4)))
    for idx,(hip,shin,foot,toes) in enumerate(legs):
        phase=0 if idx==0 else math.pi
        for f in range(1,241,12):
            a=2*math.pi*f/48+phase
            hip.rotation_euler[1]=0.28*math.sin(a); hip.keyframe_insert(data_path="rotation_euler",frame=f)
            shin.rotation_euler[1]=0.18+0.22*max(0,math.sin(a+0.8)); shin.keyframe_insert(data_path="rotation_euler",frame=f)
            foot.rotation_euler[1]=-0.12*math.sin(a); foot.keyframe_insert(data_path="rotation_euler",frame=f)
    for f in range(1,241,12):
        a=2*math.pi*f/48
        body.location.z=2.25+0.045*(1-math.cos(2*a)); body.keyframe_insert(data_path="location",frame=f)
        jaw.rotation_euler[1]=0.06+0.09*(0.5+0.5*math.sin(a*0.5)); jaw.keyframe_insert(data_path="rotation_euler",frame=f)
        for i,p in enumerate(tail_parts):
            p.rotation_euler[1]=0.07*math.sin(a-i*0.35); p.keyframe_insert(data_path="rotation_euler",frame=f)
    # Blender 5.x changed the Action F-Curve API; avoid legacy action.fcurves access.
    # Blender's default keyframe interpolation remains valid across supported versions.
    return root

def build_world():
    ground=mat("Wet jungle earth",(0.045,0.075,0.047),0.95)
    trunk=mat("Tree bark",(0.12,0.075,0.045),0.95)
    leafmats=[mat("Canopy green %d"%i,c,0.9) for i,c in enumerate([(0.025,0.11,0.055),(0.045,0.17,0.075),(0.09,0.22,0.09)])]
    fernmat=mat("Fern green",(0.08,0.28,0.12),0.9)
    bpy.ops.mesh.primitive_plane_add(size=200, location=(0,0,0))
    bpy.context.object.name="Ground"; bpy.context.object.data.materials.append(ground)
    random.seed(12)
    for side in (-1,1):
        for i in range(18):
            x=random.uniform(-12,12); y=side*random.uniform(3.6,8.5); h=random.uniform(4.5,9)
            cylinder("Jungle tree trunk",(x,y,h/2),random.uniform(0.18,0.34),h,trunk,10)
            for j in range(4):
                z=h*random.uniform(0.58,0.94)
                uv("Canopy cluster",(x+random.uniform(-1.1,1.1),y+random.uniform(-0.8,0.8),z),(random.uniform(1.0,1.8),random.uniform(0.8,1.4),random.uniform(0.8,1.5)),random.choice(leafmats),16,10)
        for i in range(16):
            x=random.uniform(-10,10); y=side*random.uniform(1.8,3.1)
            for k in range(5):
                ang=k*2*math.pi/5
                fr=uv("Fern frond",(x+math.cos(ang)*0.45,y+math.sin(ang)*0.35,0.42),(0.62,0.10,0.12),fernmat,12,8)
                fr.rotation_euler[2]=ang
    rock=mat("Mossy rocks",(0.12,0.16,0.105),1)
    for i in range(28):
        x=random.uniform(-12,12); y=random.choice([-1,1])*random.uniform(2.3,5.5)
        uv("Mossy jungle rock",(x,y,0.22),(random.uniform(0.25,0.8),random.uniform(0.3,0.65),random.uniform(0.2,0.45)),rock,12,8)

def setup_lighting_camera(frames):
    world=bpy.context.scene.world or bpy.data.worlds.new("Jungle atmosphere")
    bpy.context.scene.world=world; world.use_nodes=True
    world.node_tree.nodes["Background"].inputs[0].default_value=(0.025,0.045,0.035,1)
    world.node_tree.nodes["Background"].inputs[1].default_value=0.45
    bpy.ops.object.light_add(type="AREA", location=(1,-5,8))
    keylight=bpy.context.object; keylight.name="Warm cinematic key"; keylight.data.energy=1700; keylight.data.shape="DISK"; keylight.data.size=7
    track(keylight,(0,0,2))
    bpy.ops.object.light_add(type="AREA", location=(-5,4,6))
    rim=bpy.context.object; rim.name="Jungle rim light"; rim.data.energy=2200; rim.data.color=(0.36,0.72,0.48); rim.data.size=5
    track(rim,(0,0,2))
    bpy.ops.object.light_add(type="AREA", location=(5,3,4))
    fill=bpy.context.object; fill.name="Soft fill"; fill.data.energy=900; fill.data.size=6
    track(fill,(0,0,2))
    bpy.ops.object.camera_add(location=(5.4,-12.8,5.0))
    cam=bpy.context.object; cam.name="Cinematic tracking camera"; cam.data.lens=48
    track(cam,(0,0,2.0)); bpy.context.scene.camera=cam
    cam.keyframe_insert(data_path="location",frame=1); cam.keyframe_insert(data_path="rotation_euler",frame=1)
    cam.location=(4.4,-11.5,4.5); track(cam,(0.2,0,2.0))
    cam.keyframe_insert(data_path="location",frame=frames); cam.keyframe_insert(data_path="rotation_euler",frame=frames)
    cam.data.dof.use_dof=True; cam.data.dof.focus_distance=13; cam.data.dof.aperture_fstop=5.6
    scene=bpy.context.scene
    scene.view_settings.view_transform="AgX"
    # Blender 5 removed FFMPEG from ImageFormatSettings; render PNG frames instead.
    scene.render.image_settings.file_format="PNG"
    scene.render.image_settings.color_mode="RGB"

def main():
    a=args()
    clear_scene()
    scene=bpy.context.scene
    scene.frame_start=1; scene.frame_end=a.frames; scene.render.fps=a.fps
    scene.render.resolution_x=a.resolution; scene.render.resolution_y=int(a.resolution*9/16)
    scene.render.resolution_percentage=100
    available={item.identifier for item in scene.render.bl_rna.properties["engine"].enum_items}
    if "BLENDER_EEVEE_NEXT" in available:
        scene.render.engine="BLENDER_EEVEE_NEXT"
    elif "BLENDER_EEVEE" in available:
        scene.render.engine="BLENDER_EEVEE"
    elif "CYCLES" in available:
        scene.render.engine="CYCLES"
    else:
        raise RuntimeError("No supported Blender render engine found: "+", ".join(sorted(available)))
    output_path=os.path.abspath(a.output)
    frames_dir=os.path.join(os.path.dirname(output_path), "frames")
    os.makedirs(frames_dir,exist_ok=True)
    scene.render.filepath=os.path.join(frames_dir,"frame_")
    build_dino()
    build_world()
    setup_lighting_camera(a.frames)
    scene.frame_set(1)
    bpy.ops.render.render(animation=True)
    print("RENDER_FRAMES_COMPLETE:",frames_dir)
    print("EXPECTED_VIDEO_OUTPUT:",output_path)

if __name__=="__main__": main()

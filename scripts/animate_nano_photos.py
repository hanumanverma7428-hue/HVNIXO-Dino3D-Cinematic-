#!/usr/bin/env python3
"""Animate Nano Banana desert stills into a 2-hour film with in-photo flow.

Method (honest): layered parallax tracking flow, NOT AI object animation
and NOT a centre-zoom slideshow. Three horizontal bands of the same photo
move at different speeds (sky slowest, foreground fastest), so every
element - caravan, dunes, sky - visibly flows across the frame like a
tracking shot. Blowing-sand particles and cinematic grade on top.
Camel legs are frozen silhouettes; the group traverses the frame.
Segments dip to black at the joins so offset resets are hidden, then the
unique 280s of material is loop-concatenated to 7200s with original
wind/SFX (no narration, no copyrighted music).
"""
import math, os, random, subprocess
import numpy as np
from PIL import Image, ImageDraw

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PHOTOS = os.path.join(ROOT, "ai-desert-photos")
WORK = os.path.join(ROOT, "work-anim")
SEGDIR = os.path.join(WORK, "segments-v2")
PARTS = os.path.join(WORK, "parts")
OUT = os.path.join(ROOT, "output")
for d in (WORK, SEGDIR, PARTS, OUT):
    os.makedirs(d, exist_ok=True)

W, H, FPS = 1920, 1080, 24
SEG_SEC = 20
FRAMES = FPS * SEG_SEC
TARGET = 7200

# name, sky_full, sky_fade, mid stops [(frac,alpha)...], signed speeds (sky,mid,fore)
SHOTS = [
    ("nano-desert-01.jpg", 0.30, 0.34, [(0,0),(0.315,0),(0.40,255),(0.65,255),(0.74,0),(1,0)], (3,6,9)),
    ("nano-sunrise.jpg",   0.32, 0.38, [(0,0),(0.35,0),(0.45,255),(0.70,255),(0.80,0),(1,0)], (3,6,9)),
    ("nano-night.jpg",     0.38, 0.45, [(0,0),(0.42,0),(0.52,255),(0.75,255),(0.85,0),(1,0)], (2,5,8)),
    ("nano-fort.jpg",      0.20, 0.27, [(0,0),(0.25,0),(0.35,255),(0.68,255),(0.78,0),(1,0)], (3,6,9)),
    ("nano-camel.jpg",     0.24, 0.32, [(0,0),(0.30,0),(0.40,255),(0.75,255),(0.85,0),(1,0)], (-2,-5,-7)),
    ("nano-oasis.jpg",     0.28, 0.35, [(0,0),(0.32,0),(0.42,255),(0.72,255),(0.82,0),(1,0)], (3,5,8)),
    ("nano-aerial.jpg",    0.0, 0.0, None, (0,0,8)),
]

def make_mask(name, stops):
    grad = np.zeros((H, W), dtype=np.uint8)
    ys = [s[0]*H for s in stops]
    for y in range(H):
        a = stops[-1][1]
        for i in range(len(stops)-1):
            y0, y1 = ys[i], ys[i+1]
            if y0 <= y <= y1:
                a = int(stops[i][1] + (stops[i+1][1]-stops[i][1]) * (y-y0)/max(1.0,(y1-y0)))
                break
        grad[y, :] = max(0, min(255, a))
    p = os.path.join(WORK, name)
    Image.fromarray(grad, mode="L").convert("RGB").save(p)
    return p

def make_particles(total_frames):
    rng = random.Random(7)
    parts = []
    for _ in range(320):
        parts.append({"x": rng.uniform(0,W), "y": rng.uniform(H*0.30,H),
                      "sp": rng.uniform(55,250), "dr": rng.uniform(-8,14),
                      "len": rng.uniform(8,40), "al": rng.randint(35,115),
                      "ph": rng.uniform(0,6.28), "wd": rng.uniform(0.5,2.0)})
    for f in range(total_frames):
        t = f/FPS
        im = Image.new("RGBA",(W,H),(0,0,0,0))
        dr = ImageDraw.Draw(im)
        for p in parts:
            x = (p["x"] + p["sp"]*t) % (W+80) - 40
            y = p["y"] + p["dr"]*t + math.sin(t*p["wd"]+p["ph"])*7
            if y<0 or y>H: continue
            dr.line([(x,y),(x+p["len"], y+p["dr"]*0.08)], fill=(232,200,150,p["al"]), width=2)
        im.save(os.path.join(PARTS, f"frame_{f:04d}.png"))

grade_nofmt = ("eq=saturation=1.18:contrast=1.10:brightness=-0.01,"
               "colorbalance=rs=-0.03:bs=0.05:rm=0.025:bm=-0.02,"
               "vignette=PI/5,noise=alls=6:allf=t+u,"
               f"fade=t=in:st=0:d=0.6:alpha=1,fade=t=out:st={SEG_SEC-0.6}:d=0.6:alpha=1,format=yuv420p")

def cx(speed):
    return f"320{speed:+g}*t"

def render_segment(photo, sky_mask, mid_mask, speeds, flip, part_start, out):
    s_sky, s_mid, s_fore = speeds
    if mid_mask:
        fc = (
            "[0:v]scale=2560:1440:flags=lanczos,split=3[s1][s2][s3];"
            f"[s1]crop=1920:1080:'{cx(s_sky)}':180[sky];"
            f"[s2]crop=1920:1080:'{cx(s_mid)}':180[mid];"
            f"[s3]crop=1920:1080:'{cx(s_fore)}':180[fore];"
            "[1:v]loop=loop=-1:size=1,setpts=N/(24*TB),format=yuv420p[masksky];"
            "[2:v]loop=loop=-1:size=1,setpts=N/(24*TB),format=yuv420p[maskmid];"
            "[fore][mid][maskmid]maskedmerge[m1];"
            "[m1][sky][masksky]maskedmerge[m2];"
            f"[m2][3:v]overlay=0:0,{grade_nofmt}[vout]"
        )
        inputs = ["-loop","1","-framerate","24","-i",photo,
                  "-loop","1","-framerate","24","-i",sky_mask,
                  "-loop","1","-framerate","24","-i",mid_mask,
                  "-framerate","24","-start_number",str(part_start),"-i",os.path.join(PARTS,"frame_%04d.png")]
    else:
        fc = (
            "[0:v]scale=2560:1440:flags=lanczos;"
            f"crop=1920:1080:'{cx(s_fore)}':180[base];"
            f"[base][1:v]overlay=0:0,{grade_nofmt}[vout]"
        )
        inputs = ["-loop","1","-framerate","24","-i",photo,
                  "-framerate","24","-start_number",str(part_start),"-i",os.path.join(PARTS,"frame_%04d.png")]
    if flip:
        fc = fc.replace("[0:v]", "[0:v]hflip,", 1)
    cmd = ["ffmpeg","-hide_banner","-loglevel","error","-y"] + inputs + [
        "-filter_complex", fc, "-map", "[vout]", "-t", str(SEG_SEC),
        "-c:v","libx264","-preset","veryfast","-crf","19","-pix_fmt","yuv420p",
        "-movflags","+faststart", out]
    r = subprocess.run(cmd, capture_output=True, text=True)
    if r.returncode != 0:
        print(r.stderr[-3000:]); raise SystemExit("render failed: " + out)

def main():
    masks = {}
    for name, sf, sfd, mid_stops, speeds in SHOTS:
        if mid_stops:
            sky_mask = make_mask("mask-sky-" + name + ".png", [(0,255),(sf,255),(sfd,0),(1,0)])
            mid_mask = make_mask("mask-mid-" + name + ".png", mid_stops)
            masks[name] = (sky_mask, mid_mask)
    if not os.path.exists(os.path.join(PARTS, f"frame_{FRAMES-1:04d}.png")):
        print("generating sand particles...", flush=True)
        make_particles(FRAMES)

    seg_files = []
    idx = 0
    for name, sf, sfd, mid_stops, speeds in SHOTS:
        photo = os.path.join(PHOTOS, name)
        if not os.path.exists(photo):
            raise SystemExit(f"missing photo {photo}")
        sky_mask, mid_mask = masks.get(name, (None, None))
        for variant in (0, 1):
            flip = variant == 1
            sp = tuple(-s for s in speeds) if flip else speeds
            pstart = (idx * 97) % FRAMES
            out = os.path.join(SEGDIR, f"seg{idx:02d}.mp4")
            seg_files.append(out)
            if not os.path.exists(out):
                print(f"render seg{idx} {name} v{variant} speeds={sp}", flush=True)
                render_segment(photo, sky_mask, mid_mask, sp, flip, pstart, out)
            idx += 1

    cycle = len(seg_files) * SEG_SEC
    reps = math.ceil(TARGET / cycle)
    lst = os.path.join(WORK, "concat-v2.txt")
    with open(lst, "w") as f:
        for _ in range(reps):
            for s in seg_files:
                f.write(f"file '{os.path.abspath(s)}'\n")
    picture = os.path.join(WORK, "picture-2h-v2.mp4")
    subprocess.run(["ffmpeg","-hide_banner","-loglevel","error","-y",
                    "-f","concat","-safe","0","-i",lst,
                    "-t",str(TARGET),"-c","copy", picture], check=True)

    sfx = os.path.join(WORK, "sfx.m4a")
    bell = "volume='if(lt(mod(t\\,14),0.8),exp(-7*mod(t\\,14)),0)':eval=frame"
    subprocess.run(["ffmpeg","-hide_banner","-loglevel","error","-y",
      "-f","lavfi","-i","anoisesrc=color=brown:amplitude=0.35",
      "-f","lavfi","-i","anoisesrc=color=white:amplitude=0.10",
      "-f","lavfi","-i","sine=frequency=58:sample_rate=48000",
      "-f","lavfi","-i","sine=frequency=87:sample_rate=48000",
      "-f","lavfi","-i","sine=frequency=660:sample_rate=48000",
      "-filter_complex", f"[0:a]lowpass=f=480,volume=0.5[wind];[1:a]bandpass=f=3100,tremolo=f=0.13:d=0.4,volume=0.10[sand];[2:a]volume=0.045[d1];[3:a]volume=0.028[d2];[4:a]{bell}[bell];[wind][sand][d1][d2][bell]amix=inputs=5:duration=longest,afade=t=in:st=0:d=3,afade=t=out:st={TARGET-3}:d=3,atrim=duration={TARGET},volume=1.7[out]",
      "-map","[out]","-c:a","aac","-b:a","160k", sfx], check=True)

    final = os.path.join(OUT, "HVNIXO_NanoDesert_Animated_2h.mp4")
    subprocess.run(["ffmpeg","-hide_banner","-loglevel","error","-y","-i",picture,"-i",sfx,
      "-c:v","copy","-c:a","aac","-b:a","160k","-movflags","+faststart", final], check=True)

    probe = subprocess.check_output(["ffprobe","-v","error","-show_entries",
        "stream=codec_name,width,height:format=duration,size","-of","json", final], text=True)
    print(probe)
    dur = float(__import__("json").loads(probe)["format"]["duration"])
    if dur < TARGET - 2:
        raise SystemExit(f"duration too short: {dur}")
    print("SUCCESS 2h parallax-flow nano desert film:", final)

if __name__ == "__main__":
    main()

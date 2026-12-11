#!/usr/bin/env python3
"""Animate Nano Banana desert stills into a 2-hour cinematic film.

Method (honest): in-photo motion compositing, NOT AI object animation and
NOT a zoompan slideshow. Each still gets:
  - a slow horizontal drift of its sky band (masked merge, per-photo horizon)
  - blowing-sand particle streaks moving across the lower frame
  - cinematic grade (teal shadows / warm highlights, vignette, film grain)
Camel legs, water and other object motion are NOT synthesised.

Unique 60-second segments (7 photos x 2 variants = 840s) are rendered once,
then loop-concatenated (stream copy) to exactly 7200s with an original
procedural wind/SFX bed. No narration, no copyrighted music.
"""
import math, os, random, subprocess, sys
import numpy as np
from PIL import Image, ImageDraw

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PHOTOS = os.path.join(ROOT, "ai-desert-photos")
WORK = os.path.join(ROOT, "work-anim")
SEGDIR = os.path.join(WORK, "segments")
PARTS = os.path.join(WORK, "parts")
OUT = os.path.join(ROOT, "output")
for d in (WORK, SEGDIR, PARTS, OUT):
    os.makedirs(d, exist_ok=True)

W, H, FPS = 1920, 1080, 24
SEG_SEC = 60
FRAMES = FPS * SEG_SEC
TARGET = 7200

# photo, mask full-to, fade-to, sky amplitude px (0 = no sky layer)
SHOTS = [
    ("nano-desert-01.jpg", 0.26, 0.34, 26),
    ("nano-sunrise.jpg",   0.30, 0.38, 22),
    ("nano-night.jpg",     0.36, 0.44, 10),
    ("nano-fort.jpg",      0.20, 0.28, 22),
    ("nano-camel.jpg",     0.24, 0.32, 16),
    ("nano-oasis.jpg",     0.26, 0.34, 18),
    ("nano-aerial.jpg",    0.0,  0.0,  0),
]

def make_mask(name, full_to, fade_to):
    grad = np.zeros((H, W), dtype=np.uint8)
    y0, y1 = int(full_to * H), int(fade_to * H)
    for y in range(H):
        if y < y0: a = 255
        elif y < y1: a = int(255 * (1 - (y - y0) / max(1, (y1 - y0))) ** 1.5)
        else: a = 0
        grad[y, :] = a
    p = os.path.join(WORK, name)
    Image.fromarray(grad, mode="L").convert("RGB").save(p)
    return p

def make_particles(total_frames):
    rng = random.Random(7)
    parts = []
    for _ in range(320):
        parts.append({"x": rng.uniform(0, W), "y": rng.uniform(H*0.30, H),
                      "sp": rng.uniform(55, 250), "dr": rng.uniform(-8, 14),
                      "len": rng.uniform(8, 40), "al": rng.randint(35, 115),
                      "ph": rng.uniform(0, 6.28), "wd": rng.uniform(0.5, 2.0)})
    for f in range(total_frames):
        t = f / FPS
        im = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        dr = ImageDraw.Draw(im)
        for p in parts:
            x = (p["x"] + p["sp"] * t) % (W + 80) - 40
            y = p["y"] + p["dr"] * t + math.sin(t * p["wd"] + p["ph"]) * 7
            if y < 0 or y > H: continue
            dr.line([(x, y), (x + p["len"], y + p["dr"] * 0.08)],
                    fill=(232, 200, 150, p["al"]), width=2)
        im.save(os.path.join(PARTS, f"frame_{f:04d}.png"))

grade = ("eq=saturation=1.18:contrast=1.10:brightness=-0.01,"
         "colorbalance=rs=-0.03:bs=0.05:rm=0.025:bm=-0.02,"
         "vignette=PI/5,noise=alls=6:allf=t+u,format=yuv420p")

def render_segment(photo, mask_path, sky_amp, flip, part_start, out):
    if sky_amp > 0:
        fc = (
            "[0:v]scale=2200:1230:flags=lanczos,split[b0][s0];"
            "[b0]crop=1920:1080:150:75[base];"
            f"[s0]crop=1920:486:'150+{sky_amp}*sin(2*PI*t/18)':0,pad=1920:1080:0:0[sky];"
            "[1:v]loop=loop=-1:size=1,setpts=N/(24*TB),format=yuv420p[mask];"
            "[base][sky][mask]maskedmerge[merged];"
            f"[merged][2:v]overlay=0:0,{grade}[vout]"
        )
        inputs = ["-loop","1","-framerate","24","-i",photo,
                  "-loop","1","-framerate","24","-i",mask_path,
                  "-framerate","24","-start_number",str(part_start),"-i",os.path.join(PARTS,"frame_%04d.png")]
    else:
        fc = (
            "[0:v]scale=2200:1230:flags=lanczos,crop=1920:1080:150:75[base];"
            f"[base][1:v]overlay=0:0,{grade}[vout]"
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
    for name, full, fade, amp in SHOTS:
        if amp > 0:
            masks[name] = make_mask("mask-" + name + ".png", full, fade)
    total_part_frames = FRAMES * 2  # variant B uses second half of particle loop
    if not os.path.exists(os.path.join(PARTS, f"frame_{total_part_frames-1:04d}.png")):
        print("generating sand particles...", flush=True)
        make_particles(total_part_frames)

    seg_files = []
    idx = 0
    for name, full, fade, amp in SHOTS:
        photo = os.path.join(PHOTOS, name)
        if not os.path.exists(photo):
            raise SystemExit(f"missing photo {photo}")
        for variant, (flip, pstart) in enumerate([(False, 0), (True, FRAMES)]):
            out = os.path.join(SEGDIR, f"seg{idx:02d}.mp4")
            seg_files.append(out)
            if not os.path.exists(out):
                print(f"render seg{idx} {name} v{variant}", flush=True)
                render_segment(photo, masks.get(name), amp, flip, pstart, out)
            idx += 1

    # loop-concat (stream copy) to 7200s
    cycle = len(seg_files) * SEG_SEC
    reps = math.ceil(TARGET / cycle)
    lst = os.path.join(WORK, "concat.txt")
    with open(lst, "w") as f:
        for _ in range(reps):
            for s in seg_files:
                f.write(f"file '{os.path.abspath(s)}'\n")
    picture = os.path.join(WORK, "picture-2h.mp4")
    subprocess.run(["ffmpeg","-hide_banner","-loglevel","error","-y",
                    "-f","concat","-safe","0","-i",lst,
                    "-t",str(TARGET),"-c","copy", picture], check=True)

    sfx = os.path.join(WORK, "sfx.m4a")
    subprocess.run(["ffmpeg","-hide_banner","-loglevel","error","-y",
      "-f","lavfi","-i","anoisesrc=color=brown:amplitude=0.35",
      "-f","lavfi","-i","anoisesrc=color=white:amplitude=0.10",
      "-f","lavfi","-i","sine=frequency=58:sample_rate=48000",
      "-f","lavfi","-i","sine=frequency=87:sample_rate=48000",
      "-f","lavfi","-i","sine=frequency=660:sample_rate=48000",
      "-filter_complex", f"[0:a]lowpass=f=480,volume=0.5[wind];[1:a]bandpass=f=3100,tremolo=f=0.13:d=0.4,volume=0.10[sand];[2:a]volume=0.045[d1];[3:a]volume=0.028[d2];[4:a]volume='if(lt(mod(t\\,14),0.8),exp(-7*mod(t\\,14)),0)':eval=frame[bell];[wind][sand][d1][d2][bell]amix=inputs=5:duration=longest,afade=t=in:st=0:d=3,afade=t=out:st={TARGET-3}:d=3,atrim=duration={TARGET},volume=1.7[out]",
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
    print("SUCCESS 2h animated nano desert film:", final)

if __name__ == "__main__":
    main()

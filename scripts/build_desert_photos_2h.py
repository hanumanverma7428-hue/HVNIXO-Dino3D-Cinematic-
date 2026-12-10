#!/usr/bin/env python3
"""Build a 2-hour desert film from Wikimedia Commons PHOTOGRAPHS with attribution."""
import json, os, random, re, subprocess, sys, time, urllib.parse, urllib.request
from pathlib import Path

ROOT = Path("work")
MEDIA = ROOT / "media"
SEGMENTS = ROOT / "segments"
OUT = Path("output")
for p in (MEDIA, SEGMENTS, OUT): p.mkdir(parents=True, exist_ok=True)

API = "https://commons.wikimedia.org/w/api.php"
UA = "HVNIXO-DocumentaryBuilder/1.0 (GitHub Actions; media attribution preserved)"
MAX_BYTES = 140 * 1024 * 1024
TARGET_SEGMENTS = 160
SEGMENT_SECONDS = 45
WIDTH, HEIGHT, FPS = 1280, 720, 24

def api(params):
    url = API + "?" + urllib.parse.urlencode(params)
    req = urllib.request.Request(url, headers={"User-Agent": UA})
    with urllib.request.urlopen(req, timeout=45) as r:
        return json.loads(r.read().decode("utf-8"))

def search_files(query, limit=50):
    data = api({
        "action":"query", "format":"json", "generator":"search",
        "gsrsearch":query, "gsrnamespace":6, "gsrlimit":limit,
        "prop":"imageinfo", "iiprop":"url|size|mime|extmetadata",
        "iiurlwidth":1920
    })
    return list(data.get("query",{}).get("pages",{}).values())

queries = ["desert landscape dunes", "desert sand dunes", "Sahara desert dunes", "Thar desert Rajasthan", "desert sunset dunes photograph", "sand dune photography"]
pages = {}
for q in queries:
    try:
        for page in search_files(q):
            pages[page["pageid"]] = page
    except Exception as e:
        print(f"Search warning for {q}: {e}")

assets, credits = [], []
for page in pages.values():
    info = (page.get("imageinfo") or [{}])[0]
    mime = info.get("mime","")
    original = info.get("url","")
    thumb = info.get("thumburl","")
    is_video = mime.startswith("video/") or re.search(r"\.(mp4|webm|ogv|mov)$", original, re.I)
    if is_video:
        continue  # photographs only - never download stock video clips
    url = thumb or original
    size = int(info.get("size",0) or 0)
    if not url or (size and size > MAX_BYTES) or not url.startswith("https://"):
        continue
    ext = ".mp4" if is_video else ".jpg"
    name = re.sub(r"[^a-zA-Z0-9_-]+","_",page.get("title","media"))[:70]
    dest = MEDIA / f"{page['pageid']}_{name}{ext}"
    try:
        req = urllib.request.Request(url, headers={"User-Agent":UA})
        with urllib.request.urlopen(req, timeout=90) as r, open(dest,"wb") as f:
            total=0
            while True:
                chunk=r.read(1024*1024)
                if not chunk: break
                total += len(chunk)
                if total > MAX_BYTES: raise ValueError("file exceeds download cap")
                f.write(chunk)
        if dest.stat().st_size < 20000:
            dest.unlink(missing_ok=True); continue
        meta = info.get("extmetadata",{})
        def val(k):
            return re.sub("<[^>]+>","",meta.get(k,{}).get("value","")).strip()
        title = page.get("title","")
        artist = val("Artist") or val("Credit") or "Author not stated"
        license_name = val("LicenseShortName") or "License not stated in metadata"
        license_url = val("LicenseUrl")
        desc = f"{title} | Creator: {artist} | License: {license_name} | {license_url} | {info.get('descriptionurl','')}"
        credits.append(desc)
        assets.append((dest, is_video, title))
        print(f"Downloaded {'video' if is_video else 'image'}: {title} ({dest.stat().st_size//1024} KB)")
    except Exception as e:
        dest.unlink(missing_ok=True)
        print(f"Skipping {page.get('title')}: {e}")

videos=[]  # photographs only - no stock video clips
images=[a for a in assets if not a[1]]
print(f"Downloaded {len(videos)} videos (unused) and {len(images)} photographs")
if len(images) < 20:
    raise SystemExit("Not enough licensed Commons media downloaded; refusing to create a fake/empty film.")

# Prioritize video footage, then use stills with slow cinematic movement.
pool = images
random.Random(20261210).shuffle(pool)
if not pool: raise SystemExit("No media assets available.")

def run(cmd):
    subprocess.run(cmd, check=True)

made=0
for idx in range(TARGET_SEGMENTS):
    path, is_video, title = pool[idx % len(pool)]
    out = SEGMENTS / f"seg_{idx:03d}.mp4"
    try:
        if is_video:
            # Offset the loop start between repeats to reduce obvious repetition.
            seek = (idx // len(pool)) * 17
            cmd=["ffmpeg","-hide_banner","-loglevel","error","-y","-stream_loop","-1","-ss",str(seek),"-i",str(path),
                 "-t",str(SEGMENT_SECONDS),"-vf",
                 f"scale={WIDTH}:{HEIGHT}:force_original_aspect_ratio=increase,crop={WIDTH}:{HEIGHT},fps={FPS},setsar=1,format=yuv420p",
                 "-an","-c:v","libx264","-preset","veryfast","-crf","23","-pix_fmt","yuv420p","-movflags","+faststart",str(out)]
        else:
            frames=SEGMENT_SECONDS*FPS
            cmd=["ffmpeg","-hide_banner","-loglevel","error","-y","-loop","1","-framerate",str(FPS),"-i",str(path),
                 "-t",str(SEGMENT_SECONDS),"-vf",
                 f"scale={WIDTH}:{HEIGHT}:force_original_aspect_ratio=increase,crop={WIDTH}:{HEIGHT},zoompan=z='min(zoom+0.00010,1.10)':d={frames}:x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':s={WIDTH}x{HEIGHT}:fps={FPS},setsar=1,format=yuv420p",
                 "-an","-c:v","libx264","-preset","veryfast","-crf","23","-pix_fmt","yuv420p","-movflags","+faststart",str(out)]
        run(cmd)
        made += 1
    except Exception as e:
        print(f"Segment {idx} failed for {title}: {e}")
        out.unlink(missing_ok=True)

if made < 40:
    raise SystemExit(f"Only {made} segments rendered; refusing to publish incomplete 1-hour video.")

# Recycle successful segments in order until exactly 160 x 45 seconds.
files=sorted(SEGMENTS.glob("seg_*.mp4"))
with open(ROOT/"concat.txt","w") as f:
    for i in range(TARGET_SEGMENTS):
        p=files[i % len(files)].resolve()
        f.write("file '" + str(p).replace("'","'\\''") + "'\n")

# Original ambient wind bed, generated locally (no third-party music).
run(["ffmpeg","-hide_banner","-loglevel","error","-y",
     "-f","lavfi","-i","anoisesrc=color=pink:amplitude=0.16:sample_rate=48000:duration=7200",
     "-af","highpass=f=70,lowpass=f=900,volume=0.22,afade=t=in:st=0:d=8,afade=t=out:st=7190:d=10",
     "-c:a","aac","-b:a","128k",str(ROOT/"ambient.m4a")])

# Copy-concat identical H.264 segments, then mux 2-hour ambient bed.
run(["ffmpeg","-hide_banner","-loglevel","error","-y","-f","concat","-safe","0","-i",str(ROOT/"concat.txt"),
     "-t","7200","-c","copy","-an",str(ROOT/"picture.mp4")])
run(["ffmpeg","-hide_banner","-loglevel","error","-y","-i",str(ROOT/"picture.mp4"),"-i",str(ROOT/"ambient.m4a"),
     "-map","0:v:0","-map","1:a:0","-t","7200","-c:v","copy","-c:a","aac","-b:a","128k",
     "-movflags","+faststart",str(OUT/"HVNIXO_Desert_2h_Photos.mp4")])

with open(OUT/"MEDIA_CREDITS.txt","w",encoding="utf-8") as f:
    f.write("HVNIXO 2-hour desert film — source media attribution\n")
    f.write("All downloaded media below came from Wikimedia Commons. Check each original file page for the exact license and reuse conditions.\n\n")
    f.write("\n".join(credits))
    f.write("\n\nAmbient audio was procedurally generated for this video.\n")

probe=subprocess.check_output(["ffprobe","-v","error","-show_entries","format=duration,size","-of","json",str(OUT/"HVNIXO_Desert_2h_Photos.mp4")],text=True)
print("FINAL_MEDIA_PROBE="+probe)
duration=float(json.loads(probe)["format"]["duration"])
if duration < 7198:
    raise SystemExit(f"Output duration too short: {duration}")
print("SUCCESS: verified 2-hour stock-footage documentary created.")

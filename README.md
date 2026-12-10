# HVNIXO — Blender Forge Dinosaur Cinematic

Professional 3D cinematic pipeline for HVNIXO. **Blender Forge v8.0.0** is the
primary 3D asset and scene generator; Blender assembles and renders the scene
on GitHub Actions; FFmpeg encodes the final H.264 MP4.

## Pipeline

```
Blender Forge worker.js  →  assets/*.glb (real PBR geometry + animations)
        ↓
Blender (headless, Cycles CPU)  →  PNG frame sequence + .blend project
        ↓
FFmpeg  →  H.264 MP4  →  GitHub Actions artifact
```

## What is in this repo

| Path | Purpose |
|---|---|
| `assets/` | Blender Forge generated GLB/OBJ/STL meshes, `scene.py`, `preview.html`, PBR material groups and keyframe animations for T-Rex, Triceratops, Velociraptor, Stegosaurus, Brachiosaurus and a 90k-triangle jungle environment |
| `assets/forge-manifest.json` | Generator metadata: triangle/vertex/material counts per asset |
| `tools/forge_generate.js` | Re-runs the Blender Forge generator on the Android device (uses the installed `blender-forge` extension worker) |
| `scripts/render_forge_cinematic.py` | Blender scene assembly: imports Forge GLBs, adds a detailed hero T-Rex, cinematic lighting, DOF, animated crane/dolly camera; saves `.blend` and renders PNGs |
| `scripts/render_dinosaur.py` | Original procedural hero-creature builder (preserved) |
| `.github/workflows/render-forge-cinematic.yml` | Headless render, FFmpeg encode, ffprobe verify, artifact upload |

## Render on GitHub Actions

1. Open **Actions** → **Render HVNIXO Forge Dinosaur Cinematic**.
2. **Run workflow**. Use `frames=24, samples=8` for a quick test render, then
   `frames=240, samples=24` for the final ~10 s cinematic.
3. When the run finishes, download the artifacts:
   - `hvnixo-forge-cinematic` — the final MP4
   - `hvnixo-forge-blend` — the editable Blender project

A push to `main` that touches `assets/`, the render scripts or this workflow
also triggers a render automatically.

## Run locally (device with Blender)

```sh
blender --background --threads 4 --python scripts/render_forge_cinematic.py -- \
  --output output/hvnixo-forge-cinematic.mp4 \
  --assets assets --blend output/hvnixo-forge-cinematic.blend \
  --frames 240 --fps 24 --resolution 1280 --samples 24

ffmpeg -y -framerate 24 -i output/frames/frame_%04d.png \
  -c:v libx264 -crf 18 -pix_fmt yuv420p -movflags +faststart \
  output/hvnixo-forge-cinematic.mp4
```

## Regenerate assets (this Android device)

```sh
node tools/forge_generate.js
git add assets && git commit -m "Regenerate Blender Forge assets" && git push
```

The generator calls the installed Blender Forge v8 worker directly. No model
download, no API key and no Blender install are needed for asset generation.

## Notes

- Blender 5.x: EEVEE needs `libEGL.so.1` and aborts on headless runners, so the
  renderer uses **Cycles CPU** (genuine ray-traced 3D) and avoids the legacy
  `action.fcurves` API.
- Blender treats glTF as Y-up and converts to its Z-up space on import; do not
  pre-rotate the GLBs.
- The meshes are original procedural geometry from Blender Forge (low-poly,
  flat/smooth shaded, PBR groups) — not scans or third-party game assets.
- No voiceover, no copyrighted music, no external model downloads.

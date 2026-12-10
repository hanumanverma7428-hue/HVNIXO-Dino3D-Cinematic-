# HVNIXO — Blender Forge cinematic delivery

## Links

- Repository: https://github.com/hanumanverma7428-hue/HVNIXO-Dino3D-Cinematic-
- Workflow: https://github.com/hanumanverma7428-hue/HVNIXO-Dino3D-Cinematic-/actions/workflows/render-forge-cinematic.yml
- Quick test run (success): https://github.com/hanumanverma7428-hue/HVNIXO-Dino3D-Cinematic-/actions/runs/48450524524
- Final render run: https://github.com/hanumanverma7428-hue/HVNIXO-Dino3D-Cinematic-/actions/runs/48451021848

Artifacts on each successful run:
- `hvnixo-forge-cinematic` — final H.264 MP4
- `hvnixo-forge-blend` — editable Blender 5.x project

## Generated 3D assets (Blender Forge v8)

| Asset | GLB | Geometry | Material groups |
|---|---|---|---|
| T-Rex (hero) | `assets/trex/model.glb` | 876 tris, 748 verts | 4 |
| Triceratops | `assets/triceratops/model.glb` | 876 tris | 4 |
| Velociraptor | `assets/velociraptor/model.glb` | 876 tris | 4 |
| Stegosaurus | `assets/stegosaurus/model.glb` | 876 tris | 4 |
| Brachiosaurus | `assets/brachiosaurus/model.glb` | 876 tris | 4 |
| Jungle environment | `assets/jungle/model.glb` | 91,794 tris | 24 |

Each folder also has `scene.py` (self-contained Blender scene), `preview.html`
(offline WebGL viewer), `scene.json` and a PNG render. The creature folders
include `animation.json` with keyframe clips from Forge's animation lab.

Regenerate with `node tools/forge_generate.js` on the Android device.

> **Honest limitation:** Blender Forge v8 has no `dinosaur` model family. Its
> `abstract` generator produces the geometric sculptures shown in
> `output/forge-assets-contact-sheet.png`, not anatomically correct dinosaurs.
> Forge is genuinely the environment/scene generator here (91,794-triangle
> PBR jungle with 24 material groups). The hero T-Rex with skull, jaws, teeth,
> eyes, tail segments, claws and dorsal scutes comes from the repository's
> existing detailed procedural Blender builder. A future step is to add a real
> dinosaur family to a local Forge fork; this delivery does not claim the
> Forge creatures are scan-quality or anatomically accurate.

## Render pipeline

1. Blender Forge writes real GLB geometry + PBR material groups (no downloads,
   no API key).
2. Blender 5 imports the GLBs (animation arrays stripped because Forge writes
   invalid BEZIER glTF interpolation), assembles the herd + detailed hero
   T-Rex, adds cinematic area lights, volumetric mist, DOF and an animated
   crane/dolly camera, saves a `.blend`, then ray-traces PNG frames with
   Cycles CPU.
3. FFmpeg muxes the frames into H.264 (`-crf 18`, `yuv420p`, `+faststart`).
4. `ffprobe` verifies codec, resolution, frame count and duration before the
   artifacts are uploaded.

## Failure fixes applied

| Error | Fix |
|---|---|
| `libEGL.so.1: cannot open shared object file` (EEVEE abort, exit 134) | Use Cycles CPU instead of EEVEE; install `libegl1`/`libgl1` anyway |
| `AttributeError: 'Action' object has no attribute 'fcurves'` | Avoid legacy F-Curve API in Blender 5 |
| `ModuleNotFoundError: No module named 'numpy'` | Install `python3-numpy`, expose dist-packages via `PYTHONPATH` |
| `KeyError: 'BEZIER'` in glTF importer | Strip `animations` from the GLB JSON chunk before import |
| `keyword "import_animations" unrecognized` | Blender 5 has no such operator flag — GLB preprocessing instead |
| `Bad GLB: first chunk not JSON` | Reserve the 12-byte GLB header when rebuilding the binary |

## Verification

Quick test run: 24 PNG frames → MP4, `codec=h264, 960x540, 24 fps, 24 frames,
1.0 s`, both artifacts uploaded. `.blend` project 3.3 MB.

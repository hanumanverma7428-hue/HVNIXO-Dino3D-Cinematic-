# HVNIXO Dino3D Cinematic

A Blender-first 3D dinosaur cinematic renderer. Blender creates the scene, models, animation, lighting, camera work, and renders the final MP4. GitHub Actions runs the render headlessly and publishes the MP4 as a downloadable workflow artifact.

## Render

1. Open **Actions**.
2. Select **Render Dinosaur Cinematic**.
3. Press **Run workflow**.
4. Wait for the render job to finish.
5. Download the `dinosaur-cinematic` artifact from the completed run.

## Defaults

- 10-second cinematic
- 24 FPS
- 1280×720 output (configurable in the workflow)
- Procedural 3D T-Rex, animated legs/tail/jaw, jungle environment, cinematic camera and lighting
- No external model download or API key required

The project uses Blender as the 3D renderer. Blender's own video output module encodes the rendered frames into MP4.

## Run locally

```bash
blender -b -t 4 --python scripts/render_dinosaur.py -- --output /tmp/dinosaur-cinematic.mp4
```

## Quality note

The dinosaur is a procedural, rigless animated 3D model built from Blender meshes. It is not a licensed scan or a downloaded AAA game asset. For a different creature design or higher-detail character, replace the procedural model with a properly licensed rigged asset.

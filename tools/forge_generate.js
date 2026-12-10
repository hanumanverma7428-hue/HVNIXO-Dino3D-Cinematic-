#!/usr/bin/env node
/*
 * HVNIXO — Blender Forge asset generator
 * --------------------------------------
 * Calls the installed Blender Forge v8 worker directly (its exported
 * tool functions) through a Node.js IO adapter. Every asset written here
 * is REAL geometry produced by the plugin: GLB meshes, PBR material
 * groups, keyframe animations and self-contained Blender scene.py files.
 *
 * Run (on this device):
 *   node tools/forge_generate.js
 *
 * Output: assets/  (committed to GitHub; the Actions renderer imports these)
 * No API key, no model download, no Blender install needed for generation.
 */
'use strict';

const fs = require('fs');
const path = require('path');
const os = require('os');

const FORGE_WORKER = path.join(
  os.homedir(), 'extensions', 'blender-forge', 'worker.js'
);
const forge = require(FORGE_WORKER);

const ROOT = path.resolve(__dirname, '..');
const ASSETS = path.join(ROOT, 'assets');
const FORGE_HOME = path.join(os.homedir(), 'blender-forge');

/* ---- Node IO adapter for the plugin's chrome.antigem.* file API ---------- */
function expand(p) {
  if (p.startsWith('~/')) return path.join(os.homedir(), p.slice(2));
  if (p.startsWith('/sdcard/') || p.startsWith('/storage/emulated/0/')) {
    return path.join(os.homedir(), 'blender-forge-downloads',
      p.split('/').slice(2).join('/'));
  }
  return p;
}
function nodeIO() {
  return {
    writeFile: async ({ path: p, data, encoding }) => {
      const f = expand(p);
      fs.mkdirSync(path.dirname(f), { recursive: true });
      if (encoding === 'base64') fs.writeFileSync(f, Buffer.from(data, 'base64'));
      else fs.writeFileSync(f, String(data), encoding || 'utf8');
      return { path: f };
    },
    readFile: async ({ path: p, encoding }) => {
      const f = expand(p);
      if (encoding === 'base64') return { data: fs.readFileSync(f).toString('base64') };
      return { data: fs.readFileSync(f, encoding || 'utf8') };
    },
    copyFile: async ({ src, dest }) => {
      const s = expand(src), d = expand(dest);
      fs.mkdirSync(path.dirname(d), { recursive: true });
      fs.copyFileSync(s, d);
      return { path: d };
    },
    stat: async ({ path: p }) => {
      try {
        const s = fs.statSync(expand(p));
        return { size: s.size, isDirectory: s.isDirectory() };
      } catch (_) { return { size: 0, isDirectory: false }; }
    },
  };
}
const IO = nodeIO();

const stamp = () => new Date().toISOString().replace(/[:.]/g, '-');

/* Copy the useful generated files from a Forge folder into assets/<name>. */
function collect(name, forgeFolder, extra = []) {
  const src = expand(forgeFolder);
  const dest = path.join(ASSETS, name);
  fs.mkdirSync(dest, { recursive: true });
  // GLB is the interchange format for the Blender renderer. OBJ/STL/USD are
  // still written by Forge into ~/forge-work/ but are not committed: the
  // jungle's OBJ alone is 14 MB and would bloat the repo for no render gain.
  const wanted = [
    'model.glb', 'model.mtl',
    'scene.py', 'preview.html', 'scene.json', 'README.txt',
    'animation.json', 'render.png',
    ...extra,
  ];
  const copied = [];
  for (const file of wanted) {
    const s = path.join(src, file);
    if (fs.existsSync(s)) {
      fs.copyFileSync(s, path.join(dest, file));
      copied.push(file);
    }
  }
  return { name, folder: `assets/${name}`, files: copied };
}

async function generateCreature(spec) {
  const outDir = `~/forge-work/${spec.name}-${stamp()}`;
  const model = await forge.toolModel({
    prompt: spec.prompt,
    kind: spec.kind || 'abstract',
    color: spec.color,
    accent_color: spec.accent,
    scale: spec.scale || 1,
    smooth: true,
    smart_smooth: true,
    smooth_angle: 35,
    camera: spec.camera || 'orbit',
    duration: spec.duration || 8,
    fps: 24,
    resolution: 1080,
    format: 'all',
    blender_python: true,
    preview: true,
    export_downloads: false,
    out_dir: outDir,
    name: spec.name,
  }, IO);
  if (!model.success) throw new Error(`${spec.name}: model failed`);

  let folder = outDir;
  if (spec.animation) {
    const anim = await forge.forgeCall({
      tool: 'blender_animation',
      args: {
        model_path: outDir,
        animation: spec.animation,
        duration: spec.duration || 8,
        fps: 24,
        amplitude: spec.amplitude || 1,
        loop: true,
        camera: spec.camera || 'tracking',
        blender_python: true,
        preview: true,
        out_dir: outDir,
      },
    }, IO);
    if (!anim.success) throw new Error(`${spec.name}: animation failed`);
    folder = anim.folder || outDir;
  }
  return { folder, model };
}

async function generateJungle() {
  const outDir = `~/forge-work/hvnixo-jungle-${stamp()}`;
  const res = await forge.forgeCall({
    tool: 'blender_scatter',
    args: {
      preset: 'tropical',
      prompt: 'dense tropical jungle, ancient trees, thick ferns, mossy rocks, winding river, mist',
      seed: 20261210,
      density: 1.1,
      grid: 45,
      width_m: 90,
      depth_m: 90,
      height_m: 14,
      trees: 42,
      grass: 160,
      bushes: 60,
      rocks: 38,
      hills: 6,
      clouds: 8,
      path: true,
      path_width: 2.4,
      water: true,
      fence: false,
      wind: true,
      outline: false,
      toon_preset: 'anime',
      sky: 'day',
      view: 'hero',
      width: 1280,
      height: 720,
      format: 'all',
      camera: 'crane',
      preview: true,
      export_downloads: false,
      name: 'hvnixo-jungle',
      out_dir: outDir,
    },
  }, IO);
  if (!res.success) throw new Error('jungle scatter failed');
  return { folder: res.folder || outDir, model: res.model };
}

async function main() {
  fs.mkdirSync(ASSETS, { recursive: true });
  const manifest = {
    generator: 'Blender Forge v8.0.0',
    plugin: 'blender-forge',
    generated_at: new Date().toISOString(),
    assets: [],
  };

  const creatures = [
    {
      name: 'trex',
      prompt: 'Tyrannosaurus Rex, apex predator, deep green scaly hide, powerful jaws, tiny arms, long thick tail, muscular hind legs',
      color: '#2E6B4F', accent: '#8B5A2B', scale: 3.0,
      animation: 'walk', camera: 'tracking', duration: 10, amplitude: 0.9,
    },
    {
      name: 'triceratops',
      prompt: 'Triceratops, three horned herbivore, broad frill, beaked mouth, sturdy four legs, earthy brown hide',
      color: '#8B6B43', accent: '#4A7C59', scale: 2.4,
      animation: 'walk', camera: 'orbit', duration: 8,
    },
    {
      name: 'velociraptor',
      prompt: 'Velociraptor, agile feathered hunter, sickle claws, long tail, alert hunting pose, amber and rust plumage',
      color: '#C26A33', accent: '#2E4A3A', scale: 1.6,
      animation: 'run', camera: 'tracking', duration: 6,
    },
    {
      name: 'stegosaurus',
      prompt: 'Stegosaurus, plated herbivore, dorsal plates, spiked tail, small head, olive green hide',
      color: '#5C7A3A', accent: '#8B4A2B', scale: 2.2,
      animation: 'walk', camera: 'orbit', duration: 8,
    },
    {
      name: 'brachiosaurus',
      prompt: 'Brachiosaurus, giant long necked herbivore, towering posture, column legs, slate blue grey hide',
      color: '#5B7C8C', accent: '#3A5A45', scale: 3.5,
      animation: 'sway', camera: 'crane', duration: 10,
    },
  ];

  for (const spec of creatures) {
    process.stdout.write(`[forge] generating ${spec.name} ...\r`);
    const { folder, model } = await generateCreature(spec);
    const copy = collect(spec.name, folder);
    manifest.assets.push({
      ...copy,
      kind: model.model.kind,
      triangles: model.model.triangles,
      vertices: model.model.vertices,
      materials: model.model.materials,
      size_m: model.model.size_m,
      animation: spec.animation,
    });
    console.log(`[forge] ${spec.name}: ${model.model.triangles} tris, ${model.model.materials} materials OK`);
  }

  process.stdout.write('[forge] generating jungle environment ...\r');
  const jungle = await generateJungle();
  const jcopy = collect('jungle', jungle.folder,
    ['environment.png', 'scatter-map.png', 'scatter.py', 'scatter.json']);
  manifest.assets.push({
    ...jcopy,
    kind: jungle.model.kind,
    triangles: jungle.model.triangles,
    vertices: jungle.model.vertices,
    materials: jungle.model.materials,
    size_m: jungle.model.size_m,
  });
  console.log(`[forge] jungle: ${jungle.model.triangles} tris, ${jungle.model.materials} materials OK`);

  fs.writeFileSync(path.join(ASSETS, 'forge-manifest.json'),
    JSON.stringify(manifest, null, 2));
  console.log('[forge] manifest -> assets/forge-manifest.json');
  console.log('[forge] ALL ASSETS GENERATED:', manifest.assets.length);
}

main().catch((e) => { console.error('[forge] FATAL:', e); process.exit(1); });

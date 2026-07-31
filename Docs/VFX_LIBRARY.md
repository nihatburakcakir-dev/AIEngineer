# Local VFX Library

AI Engineer maintains a license-aware, searchable Unity VFX reference library.
Downloaded sources stay outside Unity projects until the planner selects a
compatible example, preventing unnecessary imports and render-pipeline conflicts.

## Installed sources

| Source | License | Pipeline | Primary use |
|---|---|---|---|
| TinyPlay URP Shaders Collection | MIT | URP | Plasma, force fields, water, fog and stylized shaders |
| Daniel Ilett VFX Portal | MIT | URP | Portal and magic VFX Graph examples |
| Particle Effect For UGUI | MIT | URP | Canvas/UI particle rendering |
| Robert-K GPU Particles | MIT | Legacy | High-count GPU particle techniques |
| Unity Visual Effect Graph Samples | Unity Companion + notices | HDRP | Official fire, smoke, lightning, portal, trails and VFX Graph patterns |
| Kenney Particle Pack | CC0 | Any | 80 particle textures and Unity particle samples |
| CodeManu Free VFX Asset Pack | CC0 | Any | 22 effects with 30/60 FPS sheets and individual frames |
| Para Animated Particle Effects | CC0 | Any | Fire, smoke, flame and magic sprite sheets |

The generated catalog is stored at `Data/VFXLibrary/index.json`. Every record
keeps its source, license, pipeline and original path.

## Refresh

```powershell
python scripts/sync_vfx_library.py --download --update
```

The official Unity VFX Graph Samples repository is optional on a fresh
installation because it is approximately 2 GB and has additional license
notices. It is installed on the current workstation:

```powershell
python scripts/sync_vfx_library.py --download --include-large
```

Unity Asset Store packages must be acquired through the user's Unity account.
They are governed by the Unity Asset Store EULA and are not mirrored or
redistributed by AI Engineer.

## Render-pipeline safety

The Unity executor checks the active render pipeline before creating generated
materials. URP projects use supported URP particle/unlit shaders; Built-in
projects use supported Built-in particle shaders. Generated materials whose
shader is missing, unsupported, or resolves to `Hidden/InternalErrorShader` are
repaired while preserving their texture, transparency and render order. This
prevents the usual bright-pink fallback caused by a pipeline mismatch.

# AI Engineer v0.3.1 — Visual and Multi-Model Production

> One Unity request can now coordinate project reasoning, code, vision, and
> asset specialists through a single validated workflow.

## Highlights

### Unified specialist orchestration

The user submits one request. AI Engineer decides when it needs project
analysis, C# generation, visual grounding, 2D assets, VFX, or 3D production.
Specialists communicate through structured handoffs and converge on one
reviewable change set.

```mermaid
flowchart LR
    U["Prompt + references"] --> O["Orchestrator"]
    O --> P["Planning"]
    O --> C["Unity / C#"]
    O --> V["Vision"]
    O --> A["2D · VFX · 3D"]
    P --> S["Validated change set"]
    C --> S
    V --> S
    A --> S
    S --> X["Apply · compile · repair · rollback"]
```

### Local, browser, and API modes

- Local Ollama routes support configurable planning, code, repair, and vision
  roles.
- Browser account surfaces are available for ChatGPT, Gemini, Claude, Grok,
  and Qwen.
- The authenticated ChatGPT browser bridge can generate or edit reference
  images when enabled.
- OpenRouter-compatible and Qwen API routes are available.
- A dedicated Meshy key slot prepares optional cloud-3D integration; local
  Hunyuan3D is the implemented 3D route.

### Bilingual Unity intent specialist

- An optional local QLoRA intent adapter was trained on reviewed Turkish and
  English Unity requests and is exposed as `ai-engineer-intent:v5` in Ollama.
- The intent specialist only extracts structured meaning; the larger planning
  and code models still inspect the live Unity project and produce executable
  change sets.
- Training weights are intentionally excluded from Git. Reproducible dataset,
  translation, training, and evaluation scripts are included.

### 2D and animated VFX

- FLUX.2 Klein 4B generates and edits local 2D assets through ComfyUI.
- Reference images can enter through file selection, drag-and-drop, or
  clipboard paste.
- Generated images are imported as Unity textures or Sprites and can be wired
  into prefabs.
- LTX-Video provides an optional animated VFX workflow.
- No model weights are bundled in this release. The optional intent LoRA can be
  trained locally; base-model fallback remains supported.

### Multi-view 3D

- Hunyuan3D supports single-reference generation.
- Front, left, right, and rear references can be routed together.
- Generated models are imported with material data, packaged as prefabs, and
  opened in a dedicated 3D preview scene.

### Project-level autonomy

- Approved workspace folders can be browsed and edited independently of the
  selected AI provider.
- The active Unity scene, scripts, assets, packages, and Console evidence are
  included in planning context.
- Live progress reports which specialist or operation is active.
- Manual stop performs a safe rollback.
- Console errors can enter a bounded automatic repair loop.

## In active development

Unity-native animation operations are available. Fully automatic rigging and
end-to-end animation for arbitrary generated meshes remain in development.
UniRig is being evaluated for local skeleton generation and skin weighting.

## Post-release reliability update

- Focused button edits now preserve the existing background and route layout,
  colour, and full-menu restyling requests to separate deterministic handlers.
- Generated plaque layers inherit later colour changes, so a requested blue
  button is visibly blue rather than being hidden beneath an opaque dark face.
- Unity `Image` and `RawImage` bounds are exported for reference-grounded scene
  reasoning, reducing false matches against unrelated gameplay objects.
- Multi-region visual requests can produce one bounded operation per detected
  reference region.
- Complete UI requests now produce a clean reference-derived background and
  separate editable Unity controls instead of baking or duplicating interface
  elements inside the artwork.
- Generated entrance menus hide legacy gameplay HUD canvases, route BAŞLA to
  the real gameplay scene and existing start behavior, and add local button
  audio feedback.
- The offline Unity knowledge layer now provides task-specific contracts for
  responsive UI, VFX, audio, physics, animation, and scene edits.
- A local VFX catalog can be synchronized from approved free sources without
  committing downloaded packages or model weights.
- HUD overflow requests now target the real score and heart RectTransforms,
  while component/path mix-ups are repaired before strict validation.
- Inconclusive visual validation can no longer mark a job complete; it enters
  bounded repair or rollback instead.

## Distribution

The proprietary implementation is stored in the encrypted
`Protected/AIEngineer-Protected-Source.rar` archive. Model weights, extracted
source, API keys, browser profiles, and virtual environments remain outside
Git.

See [Second PC Setup](Docs/SECOND_PC_SETUP.md) for the complete installation.

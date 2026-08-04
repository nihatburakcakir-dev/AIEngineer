# AI Engineer — Technical Overview

## Product boundary

AI Engineer is a Unity 6 editor workspace that converts one user request into a
project-grounded, reviewable, and reversible sequence of engineering actions.
It coordinates multiple specialists but keeps Unity execution behind a
versioned change-set protocol.

```mermaid
flowchart TB
    UI["Unity Control Center"] --> API["Local HTTP service"]
    API --> CTX["Project context builder"]
    CTX --> ORC["Orchestrator"]
    ORC --> PLN["Planning"]
    ORC --> COD["C# / Unity code"]
    ORC --> VIS["Vision"]
    ORC --> AST["2D · VFX · 3D assets"]
    PLN --> PRO["Validated change-set protocol"]
    COD --> PRO
    VIS --> PRO
    AST --> PRO
    PRO --> EXE["Unity transactional executor"]
    EXE --> CMP["Compile and runtime validation"]
    CMP -->|pass| DONE["Commit result"]
    CMP -->|fail| FIX["Bounded repair"]
    FIX -->|still failing| RB["Rollback"]
```

## Core layers

| Layer | Responsibility |
|---|---|
| **Control Center** | Prompt entry, workspace selection, provider selection, permissions, progress, stop, history, and rollback |
| **Project context** | Scene hierarchy, scripts, C# APIs, prefabs, assets, packages, render pipeline, reference images, and Console evidence |
| **Orchestrator** | Breaks one intent into specialist responsibilities and reconciles their structured outputs |
| **Provider router** | Chooses local, browser-account, or API execution per user selection and installed capability |
| **Change-set protocol** | Normalizes operations, validates paths/types, rejects invented targets, and assigns risk |
| **Unity executor** | Applies file, asset, prefab, scene, audio, animation, image, VFX, and 3D operations |
| **Autonomous job runner** | Backs up, compiles, validates, repairs within a bounded budget, or rolls back |

## Specialist communication

The models do not directly mutate the Unity project. They communicate through
structured handoffs:

1. The context layer exports bounded project evidence.
2. The planning specialist creates responsibilities and acceptance criteria.
3. Code, vision, and asset specialists return only supported artifacts.
4. The orchestrator combines them into one change set.
5. The protocol rejects invalid paths, unsupported fields, duplicate targets,
   malformed JSON, and unsafe scope expansion.
6. Unity applies the accepted operations transactionally.

This design allows many models to cooperate without giving any single model
unrestricted filesystem or Unity access.

## Provider modes

### Local

- Ollama-compatible planning, code, repair, and vision routes
- FLUX.2 Klein 4B through ComfyUI for 2D generation/editing
- LTX-Video through ComfyUI for animated VFX
- Hunyuan3D for single-image and multi-view 3D reconstruction

Local role assignments are configurable in `ai_config.json`.

### Browser accounts

The settings surface provides isolated sign-in profiles for ChatGPT, Gemini,
Claude, Grok, and Qwen. Provider credentials stay in their own browser profile.
The current automated image-generation bridge uses ChatGPT; other browser
routes must be treated as connection surfaces until their execution adapters
are completed and validated.

### API

- OpenRouter-compatible chat/planning/code/vision routing
- Qwen code/API credentials
- Meshy API credential slot for optional cloud 3D work

API keys are read from user environment variables. A credential slot does not
claim that every provider operation is already implemented.

## Project and filesystem access

AI Engineer can work with the active Unity project and additional user-approved
workspace folders. The project browser exposes files independently of the
selected AI provider.

Access is bounded by:

- explicit workspace roots;
- safe path normalization;
- protected package paths;
- approved generated-output folders;
- risk-based confirmation;
- transaction backups and undo points.

## Supported production operations

| Category | Examples |
|---|---|
| Project files | Create, replace bounded text, inspect, and repair C# |
| Unity scene | Create/delete objects, add components, set serialized properties |
| Assets | Prefabs, materials, UI, audio assignment, animation clips/controllers |
| 2D | Generate/edit PNG, import Texture/Sprite, build prefab |
| VFX | Unity-native particle/effect construction and generated animated texture workflows |
| 3D | Generate mesh, import material/texture, create prefab and preview scene |
| Reliability | Compile monitoring, Console capture, bounded repair, rollback |

## Deterministic menu production

Full-menu requests use a constrained production route instead of treating the
reference image as a finished interface:

```mermaid
flowchart LR
    R["Reference and instruction"] --> B["Generate a clean background"]
    B --> C["Create real Unity controls"]
    C --> I["Isolate legacy HUD and menu objects"]
    I --> W["Bridge the new Start control to gameplay"]
    W --> V["Compile and validate the gameplay scene"]
```

Button labels remain Unity text, interactive controls remain Unity `Button`
objects, and decorative text or controls baked into a generated background are
explicitly excluded. Generated menus can bridge to an existing legacy Start
button while hiding the previous menu overlay, avoiding duplicate controls and
preserving established gameplay wiring.

## Offline Unity and VFX knowledge

Common Unity tasks are backed by deterministic local recipes before a model is
asked to invent an operation. The knowledge layer covers responsive Canvas
configuration, UI wiring, scene transitions, particle-system constraints,
render-pipeline material compatibility, and other recurring editor operations.

The optional local VFX catalog indexes user-installed effect packages without
committing third-party binaries. Its source manifest and installation workflow
are documented in [Local VFX Library](VFX_LIBRARY.md).

## Asset routing

```mermaid
flowchart LR
    R["Asset request"] --> T{"Asset type"}
    T -->|2D| I["ChatGPT online<br/>or FLUX local"]
    T -->|Animated VFX| V["Unity-native<br/>or LTX local"]
    T -->|3D| H["Hunyuan3D local<br/>multi-view optional"]
    I --> U["Unity import and prefab"]
    V --> U
    H --> U
```

## LoRA policy

The current development workstation can route intent extraction through the
locally trained `ai-engineer-intent:v5` QLoRA model. It is deliberately bounded
to structured Turkish/English Unity intent; planning and C# generation remain
separate roles. The adapter weights are not bundled or tracked. Any trained
adapter must be:

1. documented with its base model and license;
2. stored outside Git;
3. referenced through a portable workflow token;
4. validated against the same output and rollback rules.

## Rigging and animation status

Unity-native animation assets and Animator wiring are supported. Fully
automatic rigging of arbitrary generated meshes is not complete.

The active engineering target is:

```text
mesh classification
  → semantic part detection
  → skeleton template/generation
  → skin weighting
  → Unity humanoid/creature import
  → motion assignment
  → deformation and Play Mode validation
```

UniRig is being evaluated as a local skeleton/weighting provider. The feature
must remain marked experimental until the complete Unity acceptance loop is
reliable.

## Security and distribution

The proprietary implementation is shipped in
`Protected/AIEngineer-Protected-Source.rar`. The repository does not contain
the password. Model weights, API keys, browser profiles, virtual environments,
and extracted protected folders are ignored.

Generated work is kept under `Assets/AIEngineerGenerated`, while package code
remains under `Assets/AIEngineer`.

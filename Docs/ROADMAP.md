# AI Engineer — Roadmap

> Status is based on implemented project paths, not aspiration.

## Current capability map

| Capability | Status | Notes |
|---|---|---|
| Project and C# understanding | Available | Project files, Unity context, public APIs, assets, and scene evidence |
| Unified autonomous workflow | Available | Ask, plan, apply, progress, manual stop, repair, and rollback |
| Multi-model orchestration | Available | Structured planner/code/vision/asset handoffs |
| Local, browser, and API modes | Available | Capability depends on installed or authenticated provider |
| Reference-aware 2D generation | Available | ChatGPT online route and local FLUX fallback |
| Unity-native and generated VFX | Available | Particle/effect operations plus LTX workflow |
| Multi-view 3D generation | Available | Hunyuan3D model, prefab, material, and preview scene |
| Unity animation assets | Available | Clips, controllers, states, transitions, and assignments |
| Automatic arbitrary-mesh rigging | In development | UniRig research path; not production-ready |
| End-to-end autonomous animation | In development | Depends on reliable rigging and deformation validation |

## Active milestone — autonomous rigging

```mermaid
flowchart LR
    M["Generated/imported mesh"] --> C["Classify<br/>humanoid · creature · prop · vehicle"]
    C --> S["Select or generate skeleton"]
    S --> W["Skin weights"]
    W --> I["Unity import and rig mapping"]
    I --> V{"Pose and deformation valid?"}
    V -- No --> R["Repair weights or skeleton"]
    R --> V
    V -- Yes --> A["Animation-ready prefab"]
```

Acceptance criteria:

- distinguish riggable characters from props and vehicles;
- choose an appropriate skeleton instead of forcing a humanoid rig;
- preserve topology and material bindings;
- generate stable skin weights without duplicate or disconnected limbs;
- import the result into Unity with a valid Avatar/Animator configuration;
- validate rest pose and representative motion in Play Mode;
- expose progress, cancellation, repair, and rollback in Control Center.

## Next milestone — autonomous animation

After rigging passes:

- infer a motion set from the project request;
- create or select compatible clips;
- generate Animator states, transitions, and parameters;
- bind movement/gameplay code;
- preview the result in a dedicated scene;
- detect clipping, extreme deformation, missing bones, and root-motion errors;
- repair within a bounded attempt budget.

## Provider completion

- finish validated browser execution adapters beyond the current ChatGPT image
  bridge;
- complete optional cloud-3D execution behind the existing Meshy credential
  slot;
- add provider health, cost, privacy, and timeout indicators;
- keep local fallback behavior explicit.

## Asset quality

- improve multi-view consistency checks before Hunyuan3D generation;
- add texture/material quality validation;
- expand VFX style control without repeating one particle template;
- add render-pipeline-aware material conversion;
- provide reusable acceptance scenes for 2D, VFX, 3D, rigging, and animation.

## Packaging

- keep one canonical setup guide;
- keep proprietary source encrypted and model weights outside Git;
- produce a reproducible Unity package;
- publish release notes only after project-level validation.

<div align="center">

# AI Engineer

### A project-aware, multi-model engineering workspace for Unity 6

[![Unity](https://img.shields.io/badge/Unity-6000.x-111111?logo=unity)](https://unity.com/)
[![Platform](https://img.shields.io/badge/Platform-Windows-0078D4?logo=windows)](Docs/SECOND_PC_SETUP.md)
[![Runtime](https://img.shields.io/badge/Runtime-Local--first-20C997)](Docs/TECHNICAL_OVERVIEW.md)
[![Intent LoRA](https://img.shields.io/badge/Intent%20LoRA-Bilingual%20Unity%20v5-8A2BE2)](#lora-status)
[![Build](https://img.shields.io/badge/Build-v0.3.x%20Development-6F42C1)](RELEASE_NOTES_v0.3.1.md)
[![Source](https://img.shields.io/badge/Source-Protected-E67E22)](#authorized-source-access)

**One request enters the Control Center. Project context, specialist models,
asset generators, validation, and rollback work together behind it.**

[Current capabilities](#current-development-build) ·
[Architecture](#one-prompt-coordinated-specialists) ·
[Setup](Docs/SECOND_PC_SETUP.md) ·
[Roadmap](Docs/ROADMAP.md)

</div>

---

## Current development build

The repository landing page reflects the newest integrated workflow—not the
older phase-by-phase prototype.

| Area | Current state |
|---|---|
| **Unified Control Center** | Ask, plan, or apply from one prompt with live workflow progress, manual stop, and safe rollback. |
| **Project awareness** | Reads approved Unity projects and workspace folders, scene hierarchy, scripts, prefabs, assets, render pipeline, and Console errors. |
| **Multi-model orchestration** | Routes one request through planning, code, vision, asset, and validation specialists using structured handoffs. |
| **Bilingual Intent LoRA** | Optional locally trained `ai-engineer-intent:v5` adapter understands Turkish and English Unity requests, preserves exclusions and targets, and routes them to the appropriate specialist. |
| **Provider choice** | Switch between local models, signed-in browser accounts, and API providers without changing the prompt workflow. |
| **2D and VFX** | Reference-aware image editing, Sprite/prefab creation, Unity-native effects, FLUX generation, and LTX-assisted animated VFX. |
| **3D** | Single-image or multi-view Hunyuan3D generation with Unity material, prefab, and preview-scene installation. |
| **Autonomous repair** | Watches compilation and Console errors, attempts bounded repairs, revalidates, and rolls back unsafe results. |
| **Rigging and animation** | Unity-native animation operations are available; fully automatic mesh rigging and end-to-end animation are **actively being developed**. |

### Latest development update — 31 July 2026

- Complete menu redesign requests now regenerate clean environment art before
  creating editable Unity controls. Reference characters and scenery are kept,
  while baked HUD, score, hearts, labels, watermarks, and fake button plaques
  are removed from the generated background.
- Generated menus use real **BAŞLA**, **AYARLAR**, and **KAPAT** buttons with a
  project font, click feedback, gameplay-scene routing, legacy-start bridging,
  and automatic isolation from an older gameplay HUD.
- The project-aware intent layer now includes offline Unity task recipes for
  responsive UI, runtime buttons, VFX, audio, physics, animation, and scene
  editing.
- A license-aware local VFX catalog can index approved free reference packs and
  reject render-pipeline-incompatible or pink-material output.

## One prompt, coordinated specialists

AI Engineer does not expose a separate production button for every model.
Specialists exchange structured project context and change-set results through
the orchestrator.

```mermaid
flowchart LR
    U["One prompt<br/>+ optional references"] --> C["AI Engineer<br/>Control Center"]
    C --> P["Project context<br/>scene · code · assets · Console"]
    P --> O["Orchestrator"]
    O --> L["Planning specialist"]
    O --> K["C# / Unity specialist"]
    O --> V["Vision specialist"]
    O --> A["2D · VFX · 3D specialists"]
    L --> S["Validated change set"]
    K --> S
    V --> S
    A --> S
    S --> X["Transactional Unity executor"]
    X --> Q{"Compile and validation pass?"}
    Q -- Yes --> R["Keep result"]
    Q -- No --> F["Repair or rollback"]
    F --> O
```

This is coordinated specialist communication rather than unrestricted
model-to-model chat. Each handoff is bounded by project evidence, supported
operations, output paths, and validation rules.

## Provider architecture

| Mode | Available routes | Notes |
|---|---|---|
| **Local** | Ollama text/code/vision routes, FLUX.2 Klein 4B, LTX-Video, Hunyuan3D | Default privacy-first path; model roles are configurable. |
| **Browser accounts** | ChatGPT, Gemini, Claude, Grok, Qwen connection surfaces | Authentication stays in provider-owned browser profiles. The automated image bridge currently uses ChatGPT; other browser routes remain provider-dependent. |
| **API** | OpenRouter-compatible routing and Qwen API; Meshy credential slot for optional cloud 3D integration | Keys are stored in user environment variables, never in the repository. |

Example local roles are defined in
[`ai_config.example.json`](ai_config.example.json). Models can be replaced
without changing the Control Center workflow.

### LoRA status

An optional bilingual Unity intent LoRA has been trained locally and can be
served through Ollama as `ai-engineer-intent:v5`. It classifies the request and
preserves scope, language, targets, and exclusions before the planning model
runs. Model weights are never committed; the repository includes reproducible
dataset, QLoRA training, and evaluation tools, while a base-model fallback
keeps second-PC setup portable.

## Asset pipelines

| Request | Primary path | Unity result |
|---|---|---|
| Generate or edit a 2D reference | Signed-in ChatGPT when enabled, otherwise local FLUX | PNG → Texture/Sprite → prefab |
| Create an animated visual effect | Unity-native effect or local LTX/ComfyUI route | Generated texture/animation → material → scene object |
| Convert references to 3D | Local Hunyuan3D, including multi-view references | OBJ/material → prefab → dedicated preview scene |
| Change code or scene behavior | Project-aware planner + C# specialist | Validated change set → compile → repair/rollback |
| Redesign a complete menu | Clean reference-derived background + deterministic Unity UI builder | Editable buttons, labels, audio, settings panel, and gameplay wiring |

Generated work is isolated under:

```text
Assets/
|-- AIEngineer/             # Installed package
`-- AIEngineerGenerated/    # Editable generated assets and scenes
```

## Authorized source access

The proprietary implementation is distributed as:

```text
Protected/AIEngineer-Protected-Source.rar
```

The archive contains:

```text
Source/Core/
Source/LLM/
UnityPackage/Editor/
```

Its file data and headers are encrypted. Authorized users must obtain the
password privately, extract the archive into the repository root, and never
commit the extracted folders. Full instructions are in
[Second PC Setup](Docs/SECOND_PC_SETUP.md#2-unlock-the-protected-source).

## Quick start

```powershell
git clone https://github.com/nihatburakcakir-dev/AIEngineer.git C:\AIEngineer
Set-Location C:\AIEngineer
```

For an existing checkout:

```powershell
Set-Location C:\AIEngineer
git pull --ff-only
```

1. Unlock the protected source package.
2. Install the Python backend and select the Unity project.
3. Import or link `UnityPackage`.
4. Install only the local asset/model providers you need.
5. Open **AI Engineer → Control Center** in Unity.

Use the single maintained guide:
[Second PC Setup](Docs/SECOND_PC_SETUP.md).

## Repository map

```text
AIEngineer/
|-- Docs/                  # Setup, architecture, roadmap, and changelog
|-- Protected/             # Encrypted proprietary implementation
|-- Source/Server/         # Local orchestration service entry point
|-- Tools/Workflows/       # Portable ComfyUI API workflows
|-- UnityPackage/Runtime/  # Public Unity runtime contracts
|-- ai_config.example.json # Safe configuration template
`-- main.py                # Local entry point
```

## Safety model

- Explicit project/workspace roots define the accessible filesystem scope.
- High-risk operations can require confirmation.
- API keys and browser credentials never enter project files.
- Generated assets are constrained to approved Unity output folders.
- Scene and file changes use backups, compilation checks, bounded repair, and
  rollback.
- A manual stop action can cancel the active autonomous workflow.

## Documentation

| Document | Purpose |
|---|---|
| [Documentation index](Docs/README.md) | Canonical documentation map |
| [Second PC Setup](Docs/SECOND_PC_SETUP.md) | Complete installation and provider setup |
| [Technical Overview](Docs/TECHNICAL_OVERVIEW.md) | Architecture, routing, and safety boundaries |
| [Local VFX Library](Docs/VFX_LIBRARY.md) | Approved free VFX sources, catalog refresh, and render-pipeline safety |
| [Roadmap](Docs/ROADMAP.md) | Completed capabilities and active rig/animation work |
| [Changelog](Docs/CHANGELOG.md) | Release history |
| [v0.3.1 Release Notes](RELEASE_NOTES_v0.3.1.md) | Visual asset generation milestone |

---

<div align="center">

**AI Engineer is being developed toward autonomous project understanding,
production, repair, rigging, and animation inside one Unity workspace.**

</div>

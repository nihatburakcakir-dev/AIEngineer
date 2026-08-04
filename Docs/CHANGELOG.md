# Changelog

## v0.3.x development — 2026-08-04

- Added the optional `ai-engineer-intent:v5` bilingual intent specialist,
  trained locally on reviewed Turkish/English Unity requests. Model weights
  remain outside Git; public dataset preparation, evaluation, and QLoRA tools
  are included for reproducible local training.
- Added strict scene-operation normalization so Unity component names such as
  `RectTransform` and `CanvasScaler` cannot be mistaken for Hierarchy paths.
- Added deterministic HUD screen fitting for real score text and numbered
  heart/life Images, including CanvasScaler configuration and safe top anchors.
- Fixed HUD targeting to edit visible leaf controls (`Skor`, `can1`–`can3`)
  instead of moving their manager or root Canvas objects.
- Tightened visual acceptance: an inconclusive before/after comparison no
  longer reports success and instead enters repair or safe rollback.
- Expanded the focused regression suite to 30 checks and verified the exact
  Turkish HUD-overflow request through the live HTTP planning endpoint.

## v0.3.x development — 2026-08-03

- Hardened focused UI intent routing: background-preserving button edits no
  longer rebuild the full menu, while position requests target the real Button
  and RectTransform instead of every control.
- Added Unity UI visual bounds export for `Image` and `RawImage` objects so
  reference-grounded effects resolve backdrop regions instead of unrelated
  gameplay objects.
- Added multi-region visual effect planning for requests such as applying the
  same pulse to every matching crystal in a reference.
- Synchronized generated plaque layers when a button colour changes, ensuring
  opaque carved-metal children cannot hide the requested colour.
- Expanded the regression suite to 28 focused checks and a 15-case live HTTP
  prompt matrix covering VFX, UI, code, scene, 2D, and 3D routing.

## v0.3.x development — 2026-07-31

- Added deterministic full-menu intent routing so a complete redesign cannot
  collapse into a single button-restyle operation.
- Added clean-background generation rules that retain requested characters and
  scenery while removing baked HUD, labels, score, hearts, and fake controls.
- Added real BAŞLA, AYARLAR, and KAPAT controls with editable labels, project
  font assignment, click audio, gameplay-scene routing, and legacy Start-event
  bridging.
- Added generated-menu Canvas isolation so old gameplay HUD elements remain
  hidden until gameplay begins.
- Added offline Unity task recipes and a license-aware local VFX catalog with
  render-pipeline compatibility guidance.
- Expanded second-PC installation instructions for local models, browser
  accounts, API providers, VFX sources, FLUX, LTX-Video, and Hunyuan3D.

## v0.3.x development — 2026-07-29

- Replaced separate model-facing actions with one project prompt and structured
  specialist orchestration.
- Added local, browser-account, and API provider selection in Control Center.
- Added approved workspace folders, project file browsing, live progress,
  manual stop, Console monitoring, bounded repair, and history/rollback views.
- Added ChatGPT-online/local-FLUX 2D routing, reference-preserving edits, and
  Unity Sprite/prefab installation.
- Added optional LTX animated-VFX workflow.
- Added Hunyuan3D single/multi-view model generation and Unity preview scenes.
- Added API settings for OpenRouter, Qwen, and an optional Meshy 3D credential
  slot.
- Protected proprietary implementation in an encrypted source archive.
- Consolidated installation and architecture documentation.
- Began local automatic-rigging research; full rigging and autonomous animation
  remain in development.

## v0.3.1 — Visual asset generation

- Added the bounded `generate_image` operation.
- Added reference-aware image editing and automatic Unity import.
- Added FLUX.2 Klein 4B ComfyUI workflows.
- Added single-prompt planner, code, vision, and asset coordination.
- Simplified Control Center around one production workflow.

## v0.3.0 — Transactional Unity automation

- Added Turkish and English Control Center UI.
- Added project-grounded planning for scene objects, C# APIs, and assets.
- Added autonomous compilation, bounded repair, Play Mode validation, and
  transaction rollback.
- Added local Ollama operation and optional account/API provider paths.

## v0.2.0 — Workflow foundation

- Added the local LLM client, workflow parser, prompt builder, scene export,
  knowledge engine, and Unity execution pipeline.

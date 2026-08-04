# AI Engineer — Second PC Setup

> The canonical Windows installation guide for the current development build.

## Installation map

| Layer | Required | Purpose |
|---|---:|---|
| Git + WinRAR | Yes | Clone the repository and unlock protected source |
| Unity 6 | Yes | Run the Control Center and execute change sets |
| Python 3.11 | Yes | Local orchestration service |
| Ollama | Recommended | Local planning, code, and vision specialists |
| ComfyUI + FLUX | Optional | Local 2D generation and reference editing |
| LTX-Video | Optional | Animated VFX generation |
| Hunyuan3D | Optional | Local image-to-3D generation |
| Node.js + Playwright | Optional | Signed-in browser provider bridge |
| WSL2 + UniRig | Experimental | Automatic rigging research |

Model weights, virtual environments, API keys, browser profiles, and extracted
proprietary source must remain local.

### Choose an installation profile

| Profile | Install |
|---|---|
| **Core / API** | Unity, Python backend, protected source, and one API key |
| **Local coding** | Core + Ollama + `qwen2.5-coder:14b` |
| **Local 2D** | Local coding + ComfyUI + FLUX.2 Klein 4B |
| **Local VFX** | Local 2D + approved VFX catalog; LTX-Video is optional |
| **Local 3D** | Core + Hunyuan3D; multi-view references are recommended |
| **Full workstation** | All providers required by the current project |

You do not need every model on every computer. The provider router uses only
the roles enabled in `ai_config.json` and the mode selected in Control Center.

## 1. Install the base software

Install:

- [Git for Windows](https://git-scm.com/download/win)
- [WinRAR](https://www.win-rar.com/download.html)
- [Python 3.11](https://www.python.org/downloads/)
- [Node.js LTS](https://nodejs.org/)
- [Unity Hub](https://unity.com/download)
- Unity `6000.3.18f1`, or a compatible Unity 6 editor
- [Ollama for Windows](https://ollama.com/download/windows)
- A current NVIDIA driver for local GPU providers

During Python installation enable **Add Python to PATH**.

Verify:

```powershell
git --version
py -3.11 --version
node --version
npm --version
ollama --version
```

Clone the current default branch:

```powershell
git clone https://github.com/nihatburakcakir-dev/AIEngineer.git C:\AIEngineer
Set-Location C:\AIEngineer
```

Update an existing installation without replacing machine-local models or
credentials:

```powershell
Set-Location C:\AIEngineer
git pull --ff-only
```

After an update, extract the protected archive again because the public Git
checkout intentionally does not contain `Source\Core`, `Source\LLM`, or
`UnityPackage\Editor`.

## 2. Unlock the protected source

The repository contains:

```text
Protected\AIEngineer-Protected-Source.rar
```

The archive restores:

```text
Source\Core\
Source\LLM\
UnityPackage\Editor\
```

Obtain the password privately from the repository owner. Do not write it into a
script, issue, commit, or documentation file.

### WinRAR interface

1. Open `Protected\AIEngineer-Protected-Source.rar`.
2. Choose **Extract To**.
3. Select `C:\AIEngineer`.
4. Enter the privately supplied password.
5. Keep the archive paths enabled.

### PowerShell

The following command opens WinRAR and requests the password interactively:

```powershell
& "C:\Program Files\WinRAR\WinRAR.exe" x `
  ".\Protected\AIEngineer-Protected-Source.rar" ".\"
```

Verify the extraction:

```powershell
Test-Path .\Source\Core\Models\change_protocol.py
Test-Path .\Source\LLM\ollama_client.py
Test-Path .\UnityPackage\Editor\AIEngineerControlCenter.cs
```

All three commands must return `True`. These folders are ignored by Git and
must stay untracked.

## 3. Configure the Python backend

Create an isolated environment:

```powershell
Set-Location C:\AIEngineer
py -3.11 -m venv .venv
.\.venv\Scripts\python.exe -m pip install --upgrade pip
.\.venv\Scripts\python.exe -m pip install pillow opencv-python-headless
Copy-Item .\ai_config.example.json .\ai_config.json
```

Edit `ai_config.json`:

- Set `project_root` to the Unity project.
- Update absolute workflow paths if the repository is not at `C:\AIEngineer`.
- Select only models installed on this computer.
- Keep secrets in environment variables.

Start the backend:

```powershell
.\.venv\Scripts\python.exe -m Source.Server.autonomous_server
```

Health check:

```powershell
Invoke-RestMethod http://127.0.0.1:8080/ready
```

## 4. Install the Unity package

### Package Manager

1. Open the target Unity project.
2. Choose **Window → Package Manager**.
3. Select **+ → Add package from disk**.
4. Select `C:\AIEngineer\UnityPackage\package.json`.
5. Wait for compilation to finish.

For an embedded package, copy `UnityPackage` into the target project as
`Assets\AIEngineer`.

Open:

```text
AI Engineer → Control Center
```

Select:

```text
Backend folder: C:\AIEngineer
Python:        C:\AIEngineer\.venv\Scripts\python.exe
```

## 5. Install local specialist models

AI Engineer routes roles independently. Start with the practical local coding
model:

```powershell
ollama pull qwen2.5-coder:14b
```

Add larger specialists only when the computer has enough RAM/VRAM and the
selected configuration actually uses them:

```powershell
ollama pull qwen3-vl:30b
ollama pull qwen3.6:35b
ollama pull qwen3-coder:30b
ollama list
```

Suggested roles:

| Role | Example configuration |
|---|---|
| Fast code and validation | `qwen2.5-coder:14b` |
| Planning and project reasoning | `qwen3.6:35b` |
| Visual grounding | `qwen3-vl:30b` |
| Heavy repair/refactoring | `qwen3-coder:30b` |
| Fast bilingual intent extraction | `ai-engineer-intent:v5` (optional local adapter) |

Large models are optional. Update `model_routes` in `ai_config.json` when a
smaller local model is preferred.

### Intent model on a second PC

The trained adapter weights are intentionally not stored on GitHub. For an
immediate portable installation, use the base fallback:

```powershell
ollama pull qwen2.5-coder:7b
```

Then set:

```json
"intent_analysis": "qwen2.5-coder:7b"
```

To reproduce the optional local adapter, install the training requirements and
run the reviewed pipeline on a CUDA-capable machine:

```powershell
Set-Location C:\AIEngineer
py -3.11 -m venv .venv-intent
.\.venv-intent\Scripts\python.exe -m pip install -r requirements-intent-training.txt
.\.venv-intent\Scripts\python.exe scripts\prepare_intent_training_data.py
.\.venv-intent\Scripts\python.exe scripts\train_intent_qlora.py
```

Do not copy API keys, browser profiles, raw private conversations, model
weights, or `.venv-intent` into Git. Evaluate the adapter before routing Unity:

```powershell
.\.venv-intent\Scripts\python.exe scripts\evaluate_intent_adapter.py
```

## 6. Install ComfyUI and FLUX

```powershell
Set-Location C:\AIEngineer\Tools
git clone https://github.com/comfyanonymous/ComfyUI.git ComfyUI
py -3.11 -m venv .\ComfyUI\.venv
.\ComfyUI\.venv\Scripts\python.exe -m pip install --upgrade pip
.\ComfyUI\.venv\Scripts\python.exe -m pip install -r .\ComfyUI\requirements.txt
```

Download FLUX.2 Klein 4B from the official
[Black Forest Labs repository](https://github.com/black-forest-labs/flux2) or
[model page](https://huggingface.co/black-forest-labs/FLUX.2-klein-4B).

Expected checkpoint:

```text
C:\AIEngineer\Tools\ComfyUI\models\checkpoints\flux-2-klein-4b.safetensors
```

Copy the API workflows:

```powershell
New-Item -ItemType Directory `
  C:\AIEngineer\Tools\ComfyUI\user\default\workflows -Force
Copy-Item C:\AIEngineer\Tools\Workflows\*.json `
  C:\AIEngineer\Tools\ComfyUI\user\default\workflows\ -Force
```

Start ComfyUI:

```powershell
Set-Location C:\AIEngineer\Tools\ComfyUI
.\.venv\Scripts\python.exe main.py `
  --listen 127.0.0.1 --port 8188 --disable-auto-launch
```

No custom LoRA is required or shipped. The default route uses the base FLUX
checkpoint.

## 7. Install LTX-Video for animated VFX

Download the official LTX checkpoint from
[Lightricks/LTX-Video](https://huggingface.co/Lightricks/LTX-Video):

```text
ltxv-2b-0.9.8-distilled-fp8.safetensors
```

Place it at:

```text
C:\AIEngineer\Tools\ComfyUI\models\checkpoints\
```

Place the configured T5 encoder at:

```text
C:\AIEngineer\Tools\ComfyUI\models\text_encoders\
t5xxl_fp8_e4m3fn.safetensors
```

Use the tracked workflow:

```text
Tools\Workflows\ltx-vfx-i2v-api.json
```

Set `comfyui_vfx_workflow_path` in `ai_config.json` to that file.

## 8. Install the local VFX reference catalog

The catalog downloads approved free reference projects and sprite packs into
the ignored `Tools\VFXLibrary` directory. Licenses and searchable metadata are
kept in the generated local index.

```powershell
Set-Location C:\AIEngineer
py -3.11 .\scripts\sync_vfx_library.py --download --update
```

The official Unity VFX Graph sample project is large and remains opt-in:

```powershell
py -3.11 .\scripts\sync_vfx_library.py --download --include-large
```

Open [Local VFX Library](VFX_LIBRARY.md) before copying examples into a Unity
project. The executor must match the active Built-in/URP/HDRP pipeline and
repair unsupported materials instead of accepting pink output.

## 9. Install Hunyuan3D

```powershell
Set-Location C:\AIEngineer\Tools
git clone https://github.com/Tencent-Hunyuan/Hunyuan3D-2.1.git
py -3.11 -m venv .\Hunyuan3D-2.1\.venv
.\Hunyuan3D-2.1\.venv\Scripts\python.exe -m pip install --upgrade pip
.\Hunyuan3D-2.1\.venv\Scripts\python.exe -m pip install `
  -r .\Hunyuan3D-2.1\requirements.txt
```

The AI Engineer entry point is:

```text
scripts\generate_hunyuan3d.py
```

Model caches belong under local `Models\` or the provider cache and must not be
committed. Front, left, right, and rear references can be supplied together for
multi-view reconstruction.

## 10. Configure browser accounts

Install the browser bridge:

```powershell
Set-Location C:\AIEngineer\Tools\ChatGPTBrowser
npm install playwright
npx playwright install chromium
```

In **AI Engineer Settings**, connect the selected browser account. ChatGPT,
Gemini, Claude, Grok, and Qwen profile surfaces are available. Authentication
is completed on the provider's own page.

The automated image bridge currently uses ChatGPT. Other browser providers may
be used only where their selected route is implemented.

| Provider | Local installation | Connection method | Current boundary |
|---|---|---|---|
| ChatGPT | No model download | Sign in through the isolated browser profile | Planning surface and implemented image bridge |
| Gemini | No model download | Sign in through its provider page | Browser conversation surface; adapter-dependent execution |
| Claude | No model download | Sign in through its provider page | Browser conversation surface; adapter-dependent execution |
| Grok | No model download | Sign in through its provider page | Browser conversation surface; adapter-dependent execution |
| Qwen | No model download for browser mode | Sign in through its provider page | Browser surface; local/API Qwen routes are configured separately |

Keep one conversation/profile per provider instead of opening a new chat for
every prompt. Login state belongs to the local browser profile and must never
be copied into Git.

## 11. Configure API providers

The current settings surface supports:

- `OPENROUTER_API_KEY` for OpenRouter-compatible routing
- `QWEN_CODE_API_KEY` for Qwen API/code routing
- `MESHY_API_KEY` as an optional cloud-3D credential slot

Example:

```powershell
setx OPENROUTER_API_KEY "your-key"
setx QWEN_CODE_API_KEY "your-key"
setx MESHY_API_KEY "your-key"
```

Restart Unity after changing persistent environment variables. A saved Meshy
key does not by itself enable a Meshy execution route; the local Hunyuan3D path
is the current implemented 3D provider.

Provider selection in Control Center is explicit:

- **Local Model** uses configured Ollama/ComfyUI/Hunyuan routes.
- **Browser** uses the selected signed-in provider profile.
- **API** reads the selected provider key from the environment.

Never paste an API key into a Unity scene, prompt, JSON committed to Git, or
the protected archive.

## 12. Rigging research environment

Fully automatic rigging is under active development. The current research path
uses WSL2 and UniRig; it is not yet a production requirement.

```powershell
wsl --install -d Ubuntu-22.04
```

Inside Ubuntu:

```bash
mkdir -p ~/AIEngineerTools
cd ~/AIEngineerTools
git clone https://github.com/VAST-AI-Research/UniRig.git
```

The target pipeline is:

```text
3D mesh
  → object/character classification
  → skeleton selection or generation
  → skin weights
  → Unity prefab and Animator wiring
  → motion validation
```

Do not describe arbitrary-mesh rigging as complete until the full acceptance
loop passes.

## 13. Final verification

Confirm:

```powershell
Invoke-RestMethod http://127.0.0.1:8080/ready
Invoke-RestMethod http://127.0.0.1:8188/system_stats
ollama list
py -3.11 .\scripts\sync_vfx_library.py --clean-index
```

In Unity:

1. Open **AI Engineer → Control Center**.
2. Add the Unity project as an approved workspace.
3. Select **Local Model**, **Browser**, or **API**.
4. Submit a read-only project question first.
5. Confirm live workflow progress and manual stop.
6. Run an apply task only after the project context is correct.

## Private and machine-local files

Never commit:

```text
ai_config.json
.venv\
Models\
Tools\ComfyUI\
Tools\Hunyuan3D-2.1\
Tools\Hunyuan3D-2mv\
Tools\ChatGPTBrowser\node_modules\
Tools\VFXLibrary\
Source\Core\
Source\LLM\
UnityPackage\Editor\
*.safetensors
*.ckpt
*.pth
```

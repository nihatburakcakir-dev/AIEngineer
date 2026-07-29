# AI Engineer — Second PC Setup

> Rebuild the development machine without copying model weights into Git.

## Installation map

| Capability | Required component | Installed separately? |
|---|---|---:|
| Unity project automation | Unity 6 + AI Engineer package | Yes |
| Local planning and C# work | Python backend + Ollama | Yes |
| 2D generation and reference editing | ComfyUI + FLUX.2 Klein 4B | Optional |
| Animated fire, wind, magic and explosions | LTX-Video 2B + T5 encoder | Optional |
| Image-to-3D generation | Hunyuan3D 2.1 / 2mv | Optional |
| Browser account provider | Node.js + Playwright | Optional |
| Automatic 3D rigging | WSL2 + UniRig | Optional / experimental |

Large checkpoints, virtual environments, API keys and `ai_config.json` are
machine-local. They must not be committed to GitHub.

## 1. Base software

Install:

- [Git for Windows](https://git-scm.com/download/win)
- [Python 3.11](https://www.python.org/downloads/)
- [Node.js LTS](https://nodejs.org/)
- [Unity Hub](https://unity.com/download) and Unity `6000.3.18f1` or a compatible Unity 6 release
- [Ollama for Windows](https://ollama.com/download/windows)
- NVIDIA Studio/Game Ready driver appropriate for the installed GPU

Enable **Add Python to PATH** during Python installation.

Verify from PowerShell:

```powershell
git --version
py -3.11 --version
node --version
npm --version
ollama --version
```

## 2. Clone AI Engineer

```powershell
git clone https://github.com/nihatburakcakir-dev/AIEngineer.git C:\AIEngineer
Set-Location C:\AIEngineer
git checkout codex/v0.3.0
```

If the protected source package is supplied with the release, extract
`Protected\AIEngineer-Protected-Source.rar` into the repository root before
starting the backend. It restores `Source\Core`, `Source\LLM`, and
`UnityPackage\Editor`. Never commit the extracted files or the archive
password.

## 3. Python backend

```powershell
Set-Location C:\AIEngineer
py -3.11 -m venv .venv
.\.venv\Scripts\python.exe -m pip install --upgrade pip
.\.venv\Scripts\python.exe -m pip install pillow opencv-python-headless
Copy-Item ai_config.example.json ai_config.json
```

Edit `ai_config.json`:

- Set `project_root` to the Unity project.
- Keep API keys in environment variables, not in this file.
- Update absolute workflow paths if AI Engineer is installed somewhere other
  than `C:\AIEngineer`.

Start the service:

```powershell
.\.venv\Scripts\python.exe -m Source.Server.autonomous_server
```

Health check:

```powershell
Invoke-RestMethod http://127.0.0.1:8080/ready
```

## 4. Unity package

Either import the release `.unitypackage`, or copy `UnityPackage` into the
target project as `Assets\AIEngineer`.

Open:

```text
AI Engineer > Control Center
```

In Control Center select:

- Backend folder: `C:\AIEngineer`
- Python executable: `C:\AIEngineer\.venv\Scripts\python.exe`

Wait for Unity compilation to finish before submitting a job.

## 5. Ollama models

Start with the bounded local coding model:

```powershell
ollama pull qwen2.5-coder:14b
```

Install the configured vision/planning models only when enough RAM and disk are
available:

```powershell
ollama pull qwen3-vl:30b
ollama pull qwen3.6:35b
```

Confirm:

```powershell
ollama list
```

Smaller models can be selected in `ai_config.json`; do not download every model
variant by default.

## 6. ComfyUI

Clone ComfyUI and create its isolated environment:

```powershell
Set-Location C:\AIEngineer\Tools
git clone https://github.com/comfyanonymous/ComfyUI.git ComfyUI
py -3.11 -m venv .\ComfyUI\.venv
.\ComfyUI\.venv\Scripts\python.exe -m pip install --upgrade pip
.\ComfyUI\.venv\Scripts\python.exe -m pip install -r .\ComfyUI\requirements.txt
```

Copy the tracked workflow templates:

```powershell
Copy-Item C:\AIEngineer\Tools\Workflows\*.json C:\AIEngineer\Tools\ComfyUI\user\default\workflows\ -Force
```

Start:

```powershell
Set-Location C:\AIEngineer\Tools\ComfyUI
.\.venv\Scripts\python.exe main.py --listen 127.0.0.1 --port 8188
```

Open `http://127.0.0.1:8188`.

## 7. FLUX.2 Klein 4B

Use the Apache-2.0 FLUX.2 Klein 4B checkpoint from the official
[Black Forest Labs repository](https://github.com/black-forest-labs/flux2) or
[Hugging Face model page](https://huggingface.co/black-forest-labs/FLUX.2-klein-4B).

The configured single-file checkpoint name is:

```text
flux-2-klein-4b.safetensors
```

Place it under:

```text
C:\AIEngineer\Tools\ComfyUI\models\checkpoints\
```

Keep these tracked API workflows:

```text
Tools\Workflows\flux2-klein-4b-api.json
Tools\Workflows\flux2-klein-4b-reference-api.json
```

## 8. LTX-Video VFX

Download the official 2B distilled FP8 checkpoint from
[Lightricks/LTX-Video](https://huggingface.co/Lightricks/LTX-Video):

```text
ltxv-2b-0.9.8-distilled-fp8.safetensors
```

Place it under:

```text
C:\AIEngineer\Tools\ComfyUI\models\checkpoints\
```

The configured T5 encoder is:

```text
t5xxl_fp8_e4m3fn.safetensors
```

Place it under:

```text
C:\AIEngineer\Tools\ComfyUI\models\text_encoders\
```

LTX is used for authored animated effects such as fire, smoke, wind, water,
magic and explosions. Simple glow/pulse effects stay Unity-native.

## 9. Hunyuan3D

Clone the official implementation:

```powershell
Set-Location C:\AIEngineer\Tools
git clone https://github.com/Tencent-Hunyuan/Hunyuan3D-2.1.git
py -3.11 -m venv .\Hunyuan3D-2.1\.venv
.\Hunyuan3D-2.1\.venv\Scripts\python.exe -m pip install --upgrade pip
.\Hunyuan3D-2.1\.venv\Scripts\python.exe -m pip install -r .\Hunyuan3D-2.1\requirements.txt
```

Model checkpoints are downloaded from the official model identifiers used by
Hunyuan. Keep them outside Git. For multi-view generation, place the downloaded
model under:

```text
C:\AIEngineer\Models\Hunyuan3D-2mv\
```

The AI Engineer runner is:

```text
scripts\generate_hunyuan3d.py
```

## 10. ChatGPT browser bridge

```powershell
Set-Location C:\AIEngineer\Tools\ChatGPTBrowser
npm install playwright
npx playwright install chromium
```

Start the browser through Control Center and sign in manually. Browser sessions,
cookies and credentials must remain local.

## 11. UniRig (experimental, no Blender required)

UniRig accepts OBJ/FBX/GLB/VRM and can output a skeleton FBX plus a fully
skinned GLB. Blender is optional and is not required for this pipeline.

Enable WSL2:

```powershell
wsl --install -d Ubuntu-22.04
```

Inside Ubuntu:

```bash
mkdir -p ~/AIEngineerTools
git clone https://github.com/VAST-AI-Research/UniRig.git ~/AIEngineerTools/UniRig
curl -LsSf https://astral.sh/uv/install.sh | sh
export PATH="$HOME/.local/bin:$PATH"
cd ~/AIEngineerTools/UniRig
uv python install 3.11
uv venv --python 3.11 .venv
source .venv/bin/activate
```

Install the CUDA/PyTorch dependencies appropriate for the new PC. UniRig
requires an NVIDIA CUDA GPU with at least 8 GB VRAM. The rigging integration is
experimental and should be validated on a test mesh before enabling it in a
production Unity project.

Official examples:

```bash
bash launch/inference/generate_skeleton.sh \
  --input model.glb --output model_skeleton.fbx

bash launch/inference/generate_skin.sh \
  --input model_skeleton.fbx --output model_skin.fbx

bash launch/inference/merge.sh \
  --source model_skin.fbx --target model.glb --output model_rigged.glb
```

## 12. Validation

Run backend tests:

```powershell
Set-Location C:\AIEngineer
.\.venv\Scripts\python.exe -m unittest `
  test_phase5_visual_analysis.py `
  test_autonomous_change_protocol.py `
  test_asset_generation.py
```

Expected local services:

| Service | Address |
|---|---|
| AI Engineer backend | `http://127.0.0.1:8080` |
| Ollama | `http://127.0.0.1:11434` |
| ComfyUI | `http://127.0.0.1:8188` |

## Files that must remain private

- `ai_config.json`
- API keys and environment-variable dumps
- Browser profiles/cookies
- `.venv`, model checkpoints and caches
- Unity `Library`, `Temp`, logs and generated backups
- Any decrypted protected-source directory

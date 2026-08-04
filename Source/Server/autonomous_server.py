"""Local HTTP bridge between Unity and the autonomous AI Engineer backend."""

from dataclasses import asdict
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
from pathlib import Path
import sys
import traceback
import logging
import subprocess
from PIL import Image

logger = logging.getLogger(__name__)

def _dbg(*args, **kwargs):
    try:
        logger.info(" ".join(str(a) for a in args))
    except Exception:
        pass
    print(*args, **kwargs)

try:
    sys.stdout.reconfigure(encoding="utf-8")
    sys.stderr.reconfigure(encoding="utf-8")
except Exception:
    pass

from Source.Core.Config.config_manager import ConfigManager
from Source.Core.AssetGeneration import (
    ChatGptBrowserProvider,
    ComfyUiProvider,
    ComfyUiVfxProvider,
    ImageGenerationRequest,
    ImageGenerationService,
    LocalizedImageEditor,
    ResilientImageProvider,
)
from Source.Core.Vision.vision_client import VisionClient
from Source.Core.Vision.visual_change_validator import VisualChangeValidator
from Source.Core.Models.change_protocol import ALLOWED_KINDS, PROTOCOL, ProtocolError
from Source.Core.Planner.autonomous_change_planner import AutonomousChangePlanner
from Source.Knowledge.importer import Importer
from Source.LLM.ollama_client import LocalModelUnavailable, OllamaClient
from Source.LLM.codex_cli_client import CodexCliClient, CodexCliUnavailable
from Source.LLM.llm_client import AccountProviderUnavailable
from Source.LLM.qwen_code_client import QwenCodeClient, QwenCodeUnavailable
from Source.Project.importer import ProjectImporter


_brain = None
_planner = None
importer = Importer()
project_importer = ProjectImporter()


def planner():
    global _planner
    if _planner is None:
        _planner = AutonomousChangePlanner()
    return _planner


def legacy_brain():
    global _brain
    if _brain is None:
        from Source.Brain.brain import Brain
        _brain = Brain()
    return _brain


class Handler(BaseHTTPRequestHandler):
    server_version = "AIEngineer/1.0"

    def log_message(self, format, *args):
        logger.info("[HTTP] " + (format % args))

    def do_GET(self):
        if self.path == "/ready":
            self._json(200, {"status": "ok"})
            return
        if self.path == "/health":
            self._health()
            return
        if self.path == "/v1/capabilities":
            self._json(200, {
                "protocol": PROTOCOL,
                "operations": sorted(ALLOWED_KINDS),
                "autonomousRepair": True,
                "rollback": "unity-transaction",
                "localFirst": True,
                "modelModes": ["local", "qwen_code", "codex", "cloud-opt-in"],
                "vision": ["local", "qwen-code-uses-local-vision", "codex-uses-local-vision", "cloud-opt-in"],
                "visualValidation": "background-before-after-game-view",
            })
            return
        self._json(404, {"error": "not_found", "message": "Unknown endpoint."})

    def do_POST(self):
        try:
            data = self._request_json()
            if self.path == "/v1/plan":
                self._json(200, planner().plan(data).to_dict())
                return
            if self.path == "/v1/repair":
                self._json(200, planner().repair(data).to_dict())
                return
            if self.path == "/v1/validate-visual":
                result = VisualChangeValidator().validate(
                    data.get("prompt", ""),
                    data.get("beforeImagePath", ""),
                    data.get("afterImagePath", ""),
                    data.get("operations", []),
                )
                self._json(200, result.to_dict())
                return
            if self.path == "/v1/assets/image":
                self._generate_image(data)
                return
            if self.path == "/v1/assets/vfx":
                self._generate_vfx(data)
                return
            if self.path == "/v1/assets/3d":
                self._generate_3d(data)
                return
            if self.path in {"/", "/v1/legacy-plan"}:
                self._legacy_plan(data)
                return
            self._json(404, {"error": "not_found", "message": "Unknown endpoint."})
        except (ProtocolError, ValueError, FileNotFoundError) as error:
            _dbg("[PLAN REJECTED] " + str(error))
            self._json(400, {"error": "invalid_request", "message": str(error)})
        except (LocalModelUnavailable, QwenCodeUnavailable, CodexCliUnavailable, AccountProviderUnavailable) as error:
            _dbg("[MODEL UNAVAILABLE] " + str(error))
            self._json(503, {"error": "model_unavailable", "message": str(error)})
        except Exception as error:
            traceback.print_exc()
            self._json(500, {"error": "internal_error", "message": str(error)})

    def _legacy_plan(self, data):
        if "objects" in data:
            importer.import_scene(data["objects"])
        if "project" in data:
            project_importer.import_project(data["project"])
        tasks = legacy_brain().think(data["prompt"])
        self._json(200, {
            "workflow": "AI Workflow",
            "tasks": [{"action": task.action, "target": task.target} for task in tasks],
        })

    def _generate_image(self, data):
        operation = data.get("operation") if isinstance(data.get("operation"), dict) else data
        project_root = str(data.get("projectPath", "")).strip()
        config = ConfigManager()
        reference = str(operation.get("sourceImagePath", "")).replace("\\", "/").strip()
        reference_path = ""
        if reference:
            if not reference.startswith("Assets/"):
                raise ValueError("generate_image sourceImagePath must be a Unity Assets path.")
            candidate = (Path(project_root) / reference).resolve()
            assets_root = (Path(project_root) / "Assets").resolve()
            if assets_root not in candidate.parents or not candidate.is_file():
                raise ValueError("generate_image reference image was not found under Unity Assets.")
            reference_path = str(candidate)
        edit_strength = operation.get("editStrength", 0.78)
        if isinstance(edit_strength, bool) or not isinstance(edit_strength, (int, float)) or not 0.05 <= float(edit_strength) <= 1.0:
            raise ValueError("generate_image editStrength must be a number from 0.05 to 1.0.")
        request = ImageGenerationRequest(
            prompt=str(operation.get("prompt", "")).strip(),
            output_path=str(operation.get("outputPath", "")).replace("\\", "/"),
            project_root=project_root,
            model=config.comfyui_model_file,
            width=operation.get("width"), height=operation.get("height"),
            transparent=bool(operation.get("transparent", False)), overwrite=bool(operation.get("overwrite", False)),
            reference_image_path=reference_path,
            edit_strength=float(edit_strength),
            preserve_unmasked_pixels=bool(operation.get("preserveUnmaskedPixels", False)),
            target_region=str(operation.get("targetRegion", "")).strip(),
            target_color=str(operation.get("targetColor", "")).strip(),
        )
        if not request.prompt or not request.output_path or not isinstance(request.width, int) or not isinstance(request.height, int):
            raise ValueError("generate_image requires prompt, outputPath, width and height.")
        cached = self._existing_generated_image(request)
        if cached is not None:
            self._json(200, cached)
            return
        if request.preserve_unmasked_pixels:
            if not request.reference_image_path or not request.target_region or not request.target_color:
                raise ValueError("Localized generate_image requires sourceImagePath, targetRegion and targetColor.")
            regions = VisionClient(config.vision_model, config.vision_endpoint).locate_regions(
                request.reference_image_path, request.target_region
            )
            localized = ImageGenerationRequest(
                **{**request.__dict__, "regions": tuple(regions)}
            )
            result = LocalizedImageEditor().recolor(localized)
            self._json(200, {"outputPath": result.output_path, "mediaType": result.media_type, "provider": result.provider, "metadata": result.metadata})
            return
        local_provider = ComfyUiProvider(
            config.comfyui_endpoint, config.comfyui_workflow_path, config.comfyui_timeout,
            reference_workflow_path=config.comfyui_reference_workflow_path,
        )
        if config.chatgpt_browser_enabled:
            online_provider = ChatGptBrowserProvider(
                config.chatgpt_browser_node,
                config.chatgpt_browser_bridge,
                node_modules=config.chatgpt_browser_node_modules,
                profile_dir=config.chatgpt_browser_profile,
                timeout=config.chatgpt_browser_timeout,
            )
            provider = ResilientImageProvider(
                online_provider,
                local_provider,
                online_provider.is_online,
            )
            result = ImageGenerationService(provider).generate(request)
            self._json(200, {
                "outputPath": result.output_path,
                "mediaType": result.media_type,
                "provider": result.provider,
                "metadata": result.metadata,
            })
            return
        if not config.comfyui_workflow_path:
            raise ValueError("comfyui_workflow_path is not configured. Export an API workflow from ComfyUI and set its path in ai_config.json.")
        result = ImageGenerationService(local_provider).generate(request)
        self._json(200, {"outputPath": result.output_path, "mediaType": result.media_type, "provider": result.provider, "metadata": result.metadata})

    def _generate_vfx(self, data):
        operation = data.get("operation") if isinstance(data.get("operation"), dict) else data
        project_root = str(data.get("projectPath", "")).strip()
        output_path = str(operation.get("outputPath", "")).replace("\\", "/").strip()
        if not output_path.casefold().startswith("assets/aiengineergenerated/effects/") or not output_path.casefold().endswith(".png"):
            raise ValueError("generate_vfx outputPath must be a PNG under Assets/AIEngineerGenerated/Effects.")
        reference = str(operation.get("sourceImagePath", "")).replace("\\", "/").strip()
        reference_path = ""
        if reference:
            if not reference.startswith("Assets/"):
                raise ValueError("generate_vfx sourceImagePath must be a Unity Assets path.")
            candidate = (Path(project_root) / reference).resolve()
            assets_root = (Path(project_root) / "Assets").resolve()
            if assets_root not in candidate.parents or not candidate.is_file():
                raise ValueError("generate_vfx reference image was not found under Unity Assets.")
            reference_path = str(candidate)
        config = ConfigManager()
        request = ImageGenerationRequest(
            prompt=str(operation.get("prompt", "")).strip(),
            output_path=output_path,
            project_root=project_root,
            width=int(operation.get("width", 512)),
            height=int(operation.get("height", 512)),
            overwrite=bool(operation.get("overwrite", False)),
            reference_image_path=reference_path,
        )
        if not request.prompt:
            raise ValueError("generate_vfx requires a visual effect prompt.")
        provider = ComfyUiVfxProvider(
            config.comfyui_endpoint,
            config.comfyui_vfx_workflow_path,
            config.comfyui_vfx_timeout,
            config.comfyui_vfx_model_file,
            config.comfyui_vfx_text_encoder,
        )
        result = provider.generate_vfx(
            request,
            frames=int(operation.get("frameCount", 17)),
            fps=int(operation.get("fps", 12)),
            columns=int(operation.get("columns", 4)),
        )
        self._json(200, {
            "outputPath": result.output_path,
            "mediaType": result.media_type,
            "provider": result.provider,
            "metadata": result.metadata,
        })

    def _generate_3d(self, data):
        operation = data.get("operation") if isinstance(data.get("operation"), dict) else data
        project_root = Path(str(data.get("projectPath", "")).strip()).resolve()
        assets_root = (project_root / "Assets").resolve()

        def project_asset(field, suffix):
            relative = str(operation.get(field, "")).replace("\\", "/").strip()
            if not relative.startswith("Assets/") or not relative.casefold().endswith(suffix):
                raise ValueError(f"generate_3d {field} must be a Unity Assets path ending in {suffix}.")
            full = (project_root / relative).resolve()
            if assets_root not in full.parents:
                raise ValueError(f"generate_3d {field} escapes the Unity Assets folder.")
            return relative, full

        source_relative, source = project_asset("sourceImagePath", ".png")
        output_relative, output = project_asset("outputPath", ".obj")
        scene_relative, _ = project_asset("scenePath", ".unity")
        view_fields = (
            ("front", "sourceFrontImagePath"),
            ("left", "sourceLeftImagePath"),
            ("right", "sourceRightImagePath"),
            ("back", "sourceBackImagePath"),
        )
        references = {}
        for view_name, field_name in view_fields:
            if operation.get(field_name):
                relative, full = project_asset(field_name, ".png")
                if not full.is_file():
                    raise ValueError(f"generate_3d {view_name} reference was not found: {relative}")
                references[view_name] = full
        if "front" not in references:
            references["front"] = source
        is_multiview = len(references) >= 2
        if not source.is_file():
            raise ValueError(f"generate_3d source image was not found: {source_relative}")
        if not output_relative.casefold().startswith("assets/aiengineergenerated/models3d/"):
            raise ValueError("generate_3d outputPath must be under Assets/AIEngineerGenerated/Models3D.")
        if not scene_relative.casefold().startswith("assets/aiengineergenerated/scenes/"):
            raise ValueError("generate_3d scenePath must be under Assets/AIEngineerGenerated/Scenes.")
        if output.is_file() and not bool(operation.get("overwrite", False)) and self._valid_3d_obj(output):
            self._json(200, {
                "outputPath": output_relative, "scenePath": scene_relative,
                "mediaType": "model/obj", "provider": "verified-existing-hunyuan3d",
                "metadata": {"reused": True},
            })
            return

        root = Path(__file__).resolve().parents[2]
        python = root / "Tools" / "Hunyuan3D-2.1" / ".venv" / "Scripts" / "python.exe"
        script = root / "scripts" / "generate_hunyuan3d.py"
        if not python.is_file() or not script.is_file():
            raise ValueError("Hunyuan3D 2.1 provider is not installed. Run the AI Engineer Hunyuan3D setup first.")
        command = [
            str(python), str(script), "--image", str(source), "--output", str(output),
            "--scene", scene_relative,
            "--steps", str(int(operation.get("inferenceSteps", 30))),
            "--octree-resolution", str(int(operation.get("octreeResolution", 256))),
            "--progress-file", str(project_root / "Library" / "AIEngineer" / "Jobs" / "3d-progress.json"),
        ]
        if is_multiview:
            command.extend(["--multiview-model-root", str(root / "Models" / "Hunyuan3D-2mv")])
            for view_name in ("front", "left", "right", "back"):
                if view_name in references:
                    command.extend(["--" + view_name, str(references[view_name])])
        completed = subprocess.run(
            command, cwd=str(root / "Tools" / "Hunyuan3D-2.1"),
            capture_output=True, text=True, encoding="utf-8", errors="replace",
            timeout=1800,
        )
        if completed.returncode != 0 or not output.is_file():
            detail = (completed.stderr or completed.stdout or "unknown Hunyuan3D failure")[-4000:]
            raise RuntimeError("Hunyuan3D generation failed: " + detail)
        if not self._valid_3d_obj(output):
            raise RuntimeError(
                "Hunyuan3D generation produced a flat or invalid mesh. "
                "The output was rejected instead of being imported as a plane."
            )
        self._json(200, {
            "outputPath": output_relative, "scenePath": scene_relative,
            "mediaType": "model/obj", "provider": "tencent/Hunyuan3D-2.1",
            "metadata": {"stdout": completed.stdout[-2000:]},
        })

    @staticmethod
    def _valid_3d_obj(path):
        """Reject empty meshes and near-planar reliefs before caching/importing them."""
        minimum = [float("inf")] * 3
        maximum = [float("-inf")] * 3
        vertex_count = 0
        try:
            with Path(path).open("r", encoding="utf-8", errors="ignore") as stream:
                for line in stream:
                    if not line.startswith("v "):
                        continue
                    parts = line.split()
                    if len(parts) < 4:
                        continue
                    coordinates = [float(parts[index]) for index in range(1, 4)]
                    vertex_count += 1
                    for axis, coordinate in enumerate(coordinates):
                        minimum[axis] = min(minimum[axis], coordinate)
                        maximum[axis] = max(maximum[axis], coordinate)
        except (OSError, ValueError):
            return False
        if vertex_count < 100:
            return False
        extents = [maximum[index] - minimum[index] for index in range(3)]
        largest = max(extents)
        return largest > 0 and min(extents) / largest >= 0.05

    @staticmethod
    def _existing_generated_image(request):
        if request.overwrite:
            return None
        root = Path(request.project_root).resolve()
        assets = (root / "Assets").resolve()
        generated = (assets / "AIEngineerGenerated").resolve()
        target = (root / request.output_path).resolve()
        if generated not in target.parents or target.suffix.lower() != ".png" or not target.is_file():
            return None
        try:
            with Image.open(target) as image:
                image.verify()
            with Image.open(target) as image:
                width, height = image.size
                image_format = image.format
        except OSError:
            return None
        if image_format != "PNG" or width < 1 or height < 1:
            return None
        return {
            "outputPath": request.output_path,
            "mediaType": "image/png",
            "provider": "verified-existing-asset",
            "metadata": {
                "route": "idempotent-cache",
                "reused": True,
                "width": width,
                "height": height,
            },
        }

    def _health(self):
        config = ConfigManager()
        client = OllamaClient(model=config.model_for("code_generation"), endpoint=config.ollama_endpoint, timeout=3)
        status = client.status()
        qwen_status = QwenCodeClient(
            executable=config.qwen_code_executable,
            model=config.qwen_code_model,
            base_url=config.qwen_code_base_url,
            auth_type=config.qwen_code_auth_type,
            api_key=config.qwen_code_api_key,
            working_directory=config.project_root,
            timeout=config.qwen_code_timeout,
        ).status()
        codex_status = CodexCliClient(
            executable=config.codex_executable,
            model=config.codex_model,
            working_directory=config.project_root,
            timeout=config.codex_timeout,
        ).status()
        self._json(200, {
            "status": "ok", "protocol": PROTOCOL, "backend": "autonomous-change-set",
            "localModel": asdict(status), "qwenCode": qwen_status.to_dict(),
            "codex": codex_status.to_dict(), "cloudEnabled": config.cloud_enabled,
        })

    def _request_json(self):
        length = int(self.headers.get("Content-Length", "0"))
        if length <= 0 or length > 10_000_000:
            raise ValueError("Request body is empty or too large.")
        data = json.loads(self.rfile.read(length).decode("utf-8"))
        if not isinstance(data, dict):
            raise ValueError("Request JSON must be an object.")
        return data

    def _json(self, status, payload):
        response = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(response)))
        self.end_headers()
        self.wfile.write(response)


def run():
    # A long model inference must not block Control Center health checks or a
    # cancellation/retry request. Request handlers remain local-only.
    server = ThreadingHTTPServer(("127.0.0.1", 8080), Handler)
    _dbg()
    _dbg("=" * 60)
    _dbg("AI ENGINE SERVER")
    _dbg("=" * 60)
    _dbg("Listening : http://127.0.0.1:8080")
    _dbg("Protocol  : " + PROTOCOL)
    _dbg()
    server.serve_forever()


if __name__ == "__main__":
    run()

import unittest
import json
import subprocess
import tempfile
from pathlib import Path
from PIL import Image

from Source.Core.AssetGeneration import (
    AssetGenerationResult,
    AssetProviderError,
    ImageGenerationRequest,
    ImageGenerationService,
    ComfyUiProvider,
    ChatGptBrowserProvider,
    LocalizedImageEditor,
    ResilientImageProvider,
)
from Source.Server.autonomous_server import Handler
from Source.Core.AssetGeneration.comfyui_vfx_provider import ComfyUiVfxProvider


class FakeImageProvider:
    name = "fake"

    def __init__(self, result):
        self.result = result
        self.requests = []

    def generate_image(self, request):
        self.requests.append(request)
        return self.result


class AssetGenerationTests(unittest.TestCase):
    def setUp(self):
        self.request = ImageGenerationRequest(
            prompt="Blue wolf projectile", output_path="Assets/AIEngineerGenerated/Textures/Wolf.png",
            transparent=True,
        )

    def test_existing_generated_vfx_is_reused_idempotently(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            workflow = root / "workflow.json"
            workflow.write_text("{}", encoding="utf-8")
            output = root / "Assets/AIEngineerGenerated/Effects/Pulse.png"
            output.parent.mkdir(parents=True)
            Image.new("RGBA", (64, 64), (0, 128, 255, 128)).save(output, "PNG")
            provider = ComfyUiVfxProvider("http://unused", str(workflow))
            request = ImageGenerationRequest(
                prompt="blue pulse",
                output_path="Assets/AIEngineerGenerated/Effects/Pulse.png",
                project_root=str(root),
            )
            result = provider.generate_vfx(request)
            self.assertEqual(result.provider, "verified-existing-vfx")
            self.assertTrue(result.metadata["reused"])

    def test_image_service_accepts_png_at_the_approved_destination(self):
        provider = FakeImageProvider(AssetGenerationResult(
            output_path=self.request.output_path, media_type="image/png", provider="fake",
        ))

        result = ImageGenerationService(provider).generate(self.request)

        self.assertEqual(result.provider, "fake")
        self.assertEqual(provider.requests, [self.request])

    def test_image_service_rejects_an_unapproved_destination(self):
        provider = FakeImageProvider(AssetGenerationResult(
            output_path="Assets/Elsewhere/Wolf.png", media_type="image/png", provider="fake",
        ))

        with self.assertRaisesRegex(AssetProviderError, "approved change-set output"):
            ImageGenerationService(provider).generate(self.request)

    def test_image_service_rejects_a_non_png_result(self):
        provider = FakeImageProvider(AssetGenerationResult(
            output_path=self.request.output_path, media_type="image/jpeg", provider="fake",
        ))

        with self.assertRaisesRegex(AssetProviderError, "unsupported media type"):
            ImageGenerationService(provider).generate(self.request)

    def test_comfyui_provider_substitutes_workflow_tokens_and_writes_png(self):
        calls = []

        def transport(method, path, data):
            calls.append((method, path, data))
            if path == "/prompt":
                return b'{"prompt_id":"job-1"}'
            if path == "/history/job-1":
                return b'{"job-1":{"outputs":{"9":{"images":[{"filename":"wolf.png","type":"output"}]}}}}'
            if path == "/view?filename=wolf.png&type=output":
                return b"PNG-BYTES"
            self.fail("Unexpected ComfyUI request: " + path)

        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / "Assets").mkdir()
            workflow = root / "workflow.json"
            workflow.write_text(json.dumps({"1": {"inputs": {"text": "$prompt", "model": "$model", "width": "$width", "alpha": "$transparent", "seed": "$seed"}}}), encoding="utf-8")
            request = ImageGenerationRequest(
                prompt="blue wolf", output_path="Assets/AIEngineerGenerated/Wolf.png", project_root=str(root),
                width=768, height=512, transparent=True,
            )

            result = ComfyUiProvider("http://127.0.0.1:8188", str(workflow), transport=transport).generate_image(request)

            submitted = json.loads(calls[0][2].decode("utf-8"))
            self.assertEqual(submitted["prompt"]["1"]["inputs"]["text"], "blue wolf")
            self.assertEqual(submitted["prompt"]["1"]["inputs"]["model"], "FLUX.2-klein-4B")
            self.assertEqual(submitted["prompt"]["1"]["inputs"]["width"], 768)
            self.assertTrue(submitted["prompt"]["1"]["inputs"]["alpha"])
            self.assertIsInstance(submitted["prompt"]["1"]["inputs"]["seed"], int)
            self.assertEqual((root / request.output_path).read_bytes(), b"PNG-BYTES")
            self.assertEqual(result.metadata["prompt_id"], "job-1")

    def test_comfyui_provider_substitutes_reference_workflow_tokens(self):
        request = ImageGenerationRequest(
            prompt="make the wolf yellow", output_path="Assets/AIEngineerGenerated/Wolf.png",
            reference_image_path="C:/reference.png", edit_strength=0.73,
        )
        workflow = ComfyUiProvider._substitute(
            {"image": "$reference_image", "denoise": "$edit_strength"}, request, "uploaded.png"
        )
        self.assertEqual(workflow["image"], "uploaded.png")
        self.assertEqual(workflow["denoise"], 0.73)

    def test_comfyui_failure_summary_omits_tensor_payloads(self):
        status = {"status_str": "error", "messages": [["execution_error", {
            "node_id": "8", "node_type": "KSampler", "exception_type": "OSError",
            "exception_message": "[Errno 22] Invalid argument", "current_inputs": {"latent": "tensor(very large)"},
        }]]}
        summary = ComfyUiProvider._failure_summary(status)
        self.assertEqual(summary, "KSampler: OSError: [Errno 22] Invalid argument")
        self.assertNotIn("tensor", summary)

    def test_localized_recolor_changes_only_chromatic_pixels_inside_vision_region(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            source = root / "Assets/Reference.png"
            source.parent.mkdir(parents=True)
            image = Image.new("RGBA", (10, 10), (80, 80, 80, 255))
            image.putpixel((3, 3), (20, 90, 240, 255))
            image.putpixel((8, 8), (20, 90, 240, 255))
            image.save(source)
            request = ImageGenerationRequest(
                prompt="make only eyes yellow",
                output_path="Assets/AIEngineerGenerated/Localized.png",
                project_root=str(root),
                reference_image_path=str(source),
                preserve_unmasked_pixels=True,
                target_region="eyes",
                target_color="#FFD21F",
                regions=((200, 200, 500, 500),),
            )
            result = LocalizedImageEditor().recolor(request)
            output = Image.open(root / request.output_path).convert("RGBA")
            self.assertNotEqual(output.getpixel((3, 3)), image.getpixel((3, 3)))
            self.assertEqual(output.getpixel((8, 8)), image.getpixel((8, 8)))
            self.assertEqual(result.metadata["outsideMaskChangedPixels"], 0)

    def test_chatgpt_browser_provider_uploads_reference_and_validates_download(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / "Assets").mkdir()
            node = root / "node.exe"
            bridge = root / "bridge.mjs"
            node.write_bytes(b"node")
            bridge.write_text("// bridge", encoding="utf-8")
            reference = root / "Assets" / "reference.png"
            Image.new("RGB", (8, 8), "blue").save(reference)
            captured = {}

            def runner(command, **kwargs):
                payload = json.loads(kwargs["input"])
                captured.update(payload)
                output = Path(payload["outputPath"])
                output.parent.mkdir(parents=True, exist_ok=True)
                Image.new("RGB", (64, 32), "yellow").save(output)
                return subprocess.CompletedProcess(
                    command, 0,
                    stdout=json.dumps({"ok": True, "status": "generated"}),
                    stderr="",
                )

            request = ImageGenerationRequest(
                prompt="yellow wolf",
                output_path="Assets/AIEngineerGenerated/Textures/ChatGptWolf.png",
                project_root=str(root),
                reference_image_path=str(reference),
                width=1280,
                height=720,
            )
            result = ChatGptBrowserProvider(
                str(node), str(bridge), node_modules=str(root), runner=runner, upscale_enabled=False
            ).generate_image(request)

            self.assertEqual(result.provider, "chatgpt-browser-experimental")
            self.assertEqual(result.metadata["width"], 64)
            self.assertEqual(captured["referenceImage"], str(reference))
            self.assertEqual((captured["width"], captured["height"]), (1280, 720))

    def test_chatgpt_browser_provider_reports_login_requirement(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / "Assets").mkdir()
            node = root / "node.exe"
            bridge = root / "bridge.mjs"
            node.write_bytes(b"node")
            bridge.write_text("// bridge", encoding="utf-8")

            def runner(command, **kwargs):
                return subprocess.CompletedProcess(
                    command, 2,
                    stdout=json.dumps({"ok": False, "error": "login_required"}),
                    stderr="",
                )

            request = ImageGenerationRequest(
                prompt="wolf", output_path="Assets/AIEngineerGenerated/Wolf.png",
                project_root=str(root),
            )
            provider = ChatGptBrowserProvider(str(node), str(bridge), runner=runner)
            with self.assertRaisesRegex(AssetProviderError, "login is required"):
                provider.generate_image(request)

    def test_online_first_router_uses_chatgpt_when_reachable(self):
        online = FakeImageProvider(AssetGenerationResult(
            self.request.output_path, "image/png", "chatgpt"
        ))
        local = FakeImageProvider(AssetGenerationResult(
            self.request.output_path, "image/png", "comfyui"
        ))

        result = ResilientImageProvider(online, local, lambda: True).generate_image(self.request)

        self.assertEqual(result.provider, "chatgpt")
        self.assertEqual(result.metadata["route"], "chatgpt-online")
        self.assertEqual(len(online.requests), 1)
        self.assertEqual(local.requests, [])

    def test_online_first_router_uses_local_engine_without_internet(self):
        online = FakeImageProvider(AssetGenerationResult(
            self.request.output_path, "image/png", "chatgpt"
        ))
        local = FakeImageProvider(AssetGenerationResult(
            self.request.output_path, "image/png", "comfyui"
        ))

        result = ResilientImageProvider(online, local, lambda: False).generate_image(self.request)

        self.assertEqual(result.provider, "comfyui")
        self.assertEqual(result.metadata["route"], "local-fallback")
        self.assertEqual(online.requests, [])
        self.assertEqual(len(local.requests), 1)

    def test_online_first_router_falls_back_when_chatgpt_ui_fails(self):
        class FailingProvider:
            name = "chatgpt"

            def generate_image(self, request):
                raise AssetProviderError("login_required")

        local = FakeImageProvider(AssetGenerationResult(
            self.request.output_path, "image/png", "comfyui"
        ))
        result = ResilientImageProvider(FailingProvider(), local, lambda: True).generate_image(self.request)

        self.assertEqual(result.provider, "comfyui")
        self.assertEqual(result.metadata["route"], "local-fallback")
        self.assertIn("login_required", result.metadata["onlineFallbackReason"])

    def test_existing_generated_png_is_reused_idempotently(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            target = root / "Assets/AIEngineerGenerated/Textures/Wolf.png"
            target.parent.mkdir(parents=True)
            Image.new("RGB", (32, 24), "blue").save(target)
            request = ImageGenerationRequest(
                prompt="wolf", output_path="Assets/AIEngineerGenerated/Textures/Wolf.png",
                project_root=str(root),
            )

            cached = Handler._existing_generated_image(request)

            self.assertEqual(cached["provider"], "verified-existing-asset")
            self.assertTrue(cached["metadata"]["reused"])
            self.assertEqual((cached["metadata"]["width"], cached["metadata"]["height"]), (32, 24))

    def test_existing_cache_rejects_png_outside_generated_assets(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            target = root / "Assets/UserContent/Wolf.png"
            target.parent.mkdir(parents=True)
            Image.new("RGB", (8, 8), "blue").save(target)
            request = ImageGenerationRequest(
                prompt="wolf", output_path="Assets/UserContent/Wolf.png",
                project_root=str(root),
            )

            self.assertIsNone(Handler._existing_generated_image(request))


if __name__ == "__main__":
    unittest.main()

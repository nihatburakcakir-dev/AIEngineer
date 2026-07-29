import json
import sys
import tempfile
import unittest
from pathlib import Path

from Source.Core.Knowledge.unity_project_context import UnityProjectContext
from Source.Core.Models.change_protocol import ChangeSetParser, ProtocolError
from Source.Core.Planner.autonomous_change_planner import AutonomousChangePlanner
from Source.LLM.codex_cli_client import CodexCliClient, CodexCliUnavailable
from Source.LLM.llm_client import AccountFailoverClient
from Source.LLM.qwen_code_client import QwenCodeClient
from Source.Knowledge.document_knowledge import DocumentKnowledge
from Source.Core.Vision.image_parser import ImageParseError, ImageParser


def valid_response():
    return json.dumps({
        "protocol": "ai-engineer.change-set/v1",
        "requestId": "test-job",
        "summary": "Create a tested score component.",
        "risk": "MEDIUM",
        "requiresConfirmation": True,
        "operations": [{
            "id": "op1", "kind": "write_text",
            "path": "Assets/AIEngineerGenerated/ScoreCounter.cs",
            "content": "using UnityEngine; public sealed class ScoreCounter : MonoBehaviour {}",
            "overwrite": False,
        }],
        "validation": {"compile": True, "playMode": False, "checks": ["ScoreCounter compiles"]},
        "explanation": ["Adds a separate component."], "warnings": [],
    })


class FakeConfig:
    project_root = ""
    vision_model = "llava:test"
    vision_endpoint = "http://local"
    qwen_code_model = "qwen3:test"
    codex_model = ""

    def model_for(self, task):
        return "qwen:test"

    def cloud_model_for(self, task):
        return "cloud:test"


class OrchestrationConfig(FakeConfig):
    orchestration_enabled = True


class FakeRouter:
    def __init__(self, responses):
        self.responses = list(responses)
        self.calls = []

    def generate(self, prompt, task, system, mode):
        self.calls.append({"prompt": prompt, "task": task, "system": system, "mode": mode})
        return self.responses.pop(0)


class FakeContext:
    def build(self, project_root, request, prompt):
        return {"project_root": project_root, "active_scene": "Assets/Scenes/Main.unity", "relevant_scripts": []}

    @staticmethod
    def as_prompt(context):
        return json.dumps(context)


class AutonomousChangeProtocolTests(unittest.TestCase):
    def test_vision_parser_keeps_ui_evidence_when_kind_is_omitted(self):
        response = {
            "ui": [{"label": "MACERAYA BAŞLA"}],
            "scene": {}, "assets": {}, "camera": {}, "lighting": {},
        }
        with tempfile.TemporaryDirectory() as directory:
            image = Path(directory) / "test.png"
            image.write_bytes(b"")
            analysis = ImageParser().parse(image, response)
        self.assertEqual(analysis.ui[0].kind, "other")
        self.assertEqual(analysis.ui[0].label, "MACERAYA BAŞLA")

    def test_turkish_document_terms_find_english_unity_manual_without_model_call(self):
        knowledge = DocumentKnowledge.__new__(DocumentKnowledge)
        knowledge.docs_root = Path(".")
        knowledge.parser = None
        knowledge._index = [
            {"name": "UI.Button", "path": Path("UI.Button.html"), "section": "ScriptReference"},
            {"name": "class-CanvasScaler", "path": Path("class-CanvasScaler.html"), "section": "Manual"},
        ]
        results = knowledge.search("Butonu ekranima sigdir", limit=2)
        self.assertTrue(any("Button" in item["name"] for item in results))
        self.assertTrue(any("CanvasScaler" in item["name"] for item in results))

    def test_parser_accepts_bounded_project_relative_change_set(self):
        change_set = ChangeSetParser().parse(valid_response(), model="qwen:test")
        self.assertEqual(change_set.protocol, "ai-engineer.change-set/v1")
        self.assertEqual(change_set.operations[0].payload["path"], "Assets/AIEngineerGenerated/ScoreCounter.cs")
        self.assertEqual(change_set.model, "qwen:test")

    def test_parser_rejects_path_traversal_and_unknown_operations(self):
        unsafe = json.loads(valid_response())
        unsafe["operations"][0]["path"] = "../ProjectSettings/ProjectSettings.asset"
        with self.assertRaises(ProtocolError):
            ChangeSetParser().parse(unsafe)
        unknown = json.loads(valid_response())
        unknown["operations"][0]["kind"] = "run_shell"
        with self.assertRaises(ProtocolError):
            ChangeSetParser().parse(unknown)

    def test_parser_merges_duplicate_unity_asset_creation(self):
        response = json.loads(valid_response())
        response["operations"] = [
            {
                "id": "first", "kind": "create_prefab", "name": "Wolf",
                "assetPath": "Assets/AIEngineerGenerated/Wolf.prefab",
                "components": [{"type": "SpriteRenderer"}],
            },
            {
                "id": "second", "kind": "create_prefab", "name": "WolfAgain",
                "assetPath": "Assets/AIEngineerGenerated/Wolf.prefab",
                "components": [{"type": "Animator"}],
            },
        ]
        change_set = ChangeSetParser().parse(response)
        self.assertEqual(len(change_set.operations), 1)
        self.assertEqual(
            [component["type"] for component in change_set.operations[0].payload["components"]],
            ["SpriteRenderer", "Animator"],
        )
        self.assertTrue(any("merged safely" in warning for warning in change_set.warnings))

    def test_reference_image_plan_must_route_the_reference_to_an_asset_operation(self):
        change_set = ChangeSetParser().parse(valid_response())
        context = {"script_api": [], "scene_objects": [], "assets": {}, "reference_image_path": "Assets/AIEngineerGenerated/References/Wolf.png"}
        with self.assertRaisesRegex(ProtocolError, "reference image was supplied"):
            AutonomousChangePlanner._validate_project_grounding(change_set, context, "Kurdu sarı yap")

    def test_parser_accepts_bounded_generate_image_operation(self):
        response = json.loads(valid_response())
        response["operations"] = [{
            "id": "image", "kind": "generate_image", "prompt": "blue wolf projectile",
            "outputPath": "Assets/AIEngineerGenerated/Textures/Wolf.png",
            "width": 1024, "height": 1024, "transparent": True, "importType": "Sprite",
        }]

        operation = ChangeSetParser().parse(response).operations[0]

        self.assertEqual(operation.payload["outputPath"], "Assets/AIEngineerGenerated/Textures/Wolf.png")
        self.assertEqual(operation.payload["importType"], "Sprite")

    def test_parser_rejects_unsafe_or_invalid_generated_image_settings(self):
        response = json.loads(valid_response())
        response["operations"] = [{
            "id": "image", "kind": "generate_image", "prompt": "blue wolf",
            "outputPath": "Assets/Textures/Wolf.jpg", "width": 32, "height": "1024",
        }]

        with self.assertRaisesRegex(ProtocolError, "outputPath"):
            ChangeSetParser().parse(response)

    def test_legacy_generated_paths_are_routed_outside_the_protected_package(self):
        response = json.loads(valid_response())
        response["operations"][0]["path"] = "Assets/AIEngineer/GeneratedGames/ZumaPrototype/ZumaPrototype.cs"
        change_set = ChangeSetParser().parse(response)
        self.assertEqual(
            change_set.operations[0].payload["path"],
            "Assets/AIEngineerGenerated/Games/ZumaPrototype/ZumaPrototype.cs",
        )

    def test_parser_rejects_raw_unity_prefab_yaml_writes(self):
        prefab = json.loads(valid_response())
        prefab["operations"][0]["path"] = "Assets/UI/StartMenu.prefab"
        prefab["operations"][0]["content"] = "%YAML 1.1\nGameObject:"
        with self.assertRaisesRegex(ProtocolError, "serialized asset YAML"):
            ChangeSetParser().parse(prefab)

    def test_ui_scene_target_is_mapped_to_runtime_scene_path_and_child_mutation_is_rejected(self):
        response = json.loads(valid_response())
        response["operations"] = [{
            "id": "ui", "kind": "create_ui_screen", "name": "StartScreen", "title": "Start",
            "gameplayTarget": "Assets/Scenes/Gameplay.unity",
        }]
        change_set = ChangeSetParser().parse(response)
        self.assertEqual(change_set.operations[0].payload["gameplayTarget"], "")
        self.assertEqual(change_set.operations[0].payload["gameplayScenePath"], "Assets/Scenes/Gameplay.unity")
        response["operations"].append({
            "id": "button", "kind": "add_component", "targetPath": "StartScreen/Primary Action - START", "component": "Button",
        })
        with self.assertRaisesRegex(ProtocolError, "newly created UI"):
            ChangeSetParser().parse(response)

    def test_ui_asset_path_with_scene_extension_is_mapped_to_scene_path(self):
        response = json.loads(valid_response())
        response["operations"] = [{
            "id": "ui", "kind": "create_ui_screen", "name": "StartScreen", "title": "Start",
            "assetPath": "Assets/UI/StartScreen.unity",
        }]
        change_set = ChangeSetParser().parse(response)
        self.assertEqual(change_set.operations[0].payload["assetPath"], "")
        self.assertEqual(change_set.operations[0].payload["scenePath"], "Assets/UI/StartScreen.unity")

    def test_ui_layout_choices_are_reviewable_model_parameters(self):
        response = json.loads(valid_response())
        response["operations"] = [{
            "id": "ui", "kind": "create_ui_screen", "name": "StartScreen", "title": "Start",
            "referenceLayout": "background", "imageFit": "cover", "ctaAnchor": "bottom_center",
        }]
        change_set = ChangeSetParser().parse(response)
        payload = change_set.operations[0].payload
        self.assertEqual(payload["referenceLayout"], "background")
        self.assertEqual(payload["imageFit"], "cover")
        self.assertEqual(payload["ctaAnchor"], "bottom_center")

    def test_parser_rejects_component_targets_that_are_asset_files(self):
        response = json.loads(valid_response())
        response["operations"] = [{
            "id": "component", "kind": "add_component",
            "targetPath": "Assets/Scenes/Gameplay.unity", "component": "Camera",
        }]
        with self.assertRaisesRegex(ProtocolError, "scene GameObject path"):
            ChangeSetParser().parse(response)

    def test_parser_rejects_component_targets_that_are_csharp_files(self):
        response = json.loads(valid_response())
        response["operations"] = [{
            "id": "component", "kind": "add_component",
            "targetPath": "Assets/Scripts/BallChainManager.cs", "component": "BombBall",
        }]
        with self.assertRaisesRegex(ProtocolError, "scene GameObject path"):
            ChangeSetParser().parse(response)

    def test_grounding_rejects_invented_project_api_and_missing_asset(self):
        response = json.loads(valid_response())
        response["operations"] = [{
            "id": "code", "kind": "write_text", "path": "Assets/AIEngineerGenerated/Scripts/Bomb.cs",
            "content": "class Bomb { void X(){ BallChainManager.Instance.RemoveBall(); } }",
        }]
        change_set = ChangeSetParser().parse(response)
        context = {"script_api": [{"class": "BallChainManager", "public_methods": ["AddBall"]}], "scene_objects": [], "assets": {}}
        with self.assertRaisesRegex(ProtocolError, "missing project API"):
            AutonomousChangePlanner._validate_project_grounding(change_set, context)

    def test_ui_plan_omits_impossible_component_operation_targeting_scene_asset(self):
        response = json.loads(valid_response())
        response["operations"] = [
            {"id": "ui", "kind": "create_ui_screen", "name": "StartScreen", "title": "Start"},
            {"id": "bad", "kind": "add_component", "targetPath": "Assets/Scenes/MainMenu.unity", "component": "Button"},
        ]
        change_set = ChangeSetParser().parse(response)
        self.assertEqual([operation.kind for operation in change_set.operations], ["create_ui_screen"])
        self.assertTrue(any("UI operation was simplified" in warning for warning in change_set.warnings))

    def test_ui_plan_merges_related_prefab_scene_and_material_operations(self):
        response = json.loads(valid_response())
        response["operations"] = [
            {"id": "ui", "kind": "create_ui_screen", "name": "GokKutAtesYolu", "title": "Gök Kurt"},
            {"id": "prefab", "kind": "create_prefab", "name": "GokKutAtesYolu", "assetPath": "Assets/UI/GokKutAtesYolu.prefab"},
            {"id": "scene", "kind": "create_scene", "path": "Assets/UI/GokKutAtesYolu.unity"},
            {"id": "material", "kind": "create_material", "name": "GokKutAtesYolu", "assetPath": "Assets/UI/GokKutAtesYolu.mat"},
        ]
        change_set = ChangeSetParser().parse(response)
        self.assertEqual([operation.kind for operation in change_set.operations], ["create_ui_screen"])
        self.assertEqual(change_set.operations[0].payload["assetPath"], "Assets/UI/GokKutAtesYolu.prefab")
        self.assertTrue(any("UI operation was simplified" in warning for warning in change_set.warnings))

    def test_repair_salvage_still_enforces_original_scope(self):
        previous = json.loads(valid_response())
        previous["operations"].append({"id": "scene", "kind": "create_scene", "path": "Assets/AIEngineerGenerated/Main.unity"})
        truncated_drift = (
            '{"responseType":"change_set","summary":"Drift","risk":"LOW","requiresConfirmation":true,'
            '"operations":[{"id":"replacement","kind":"create_game_object","name":"Wrong"}],'
            '"validation":{"compile":false,"playMode":false,"checks":[]},"explanation":["cut'
        )
        router = FakeRouter([truncated_drift, json.dumps(previous)])
        planner = AutonomousChangePlanner(config=FakeConfig(), router=router, context_builder=FakeContext(), retries=1)
        result = planner.repair({
            "prompt": "Repair the scene", "projectPath": "C:/Unity", "modelMode": "local",
            "changeSet": previous, "diagnostics": ["scene error"],
        })
        self.assertEqual(result.operations[-1].kind, "create_scene")
        self.assertEqual(len(router.calls), 2)

    def test_destructive_or_overwrite_operations_are_elevated_to_high_risk(self):
        overwrite = json.loads(valid_response())
        overwrite["risk"] = "LOW"
        overwrite["operations"][0]["overwrite"] = True
        self.assertEqual(ChangeSetParser().parse(overwrite).risk, "HIGH")

    def test_parser_accepts_mobile_game_entrance_ui_prefab(self):
        response = json.loads(valid_response())
        response["operations"] = [{
            "id": "start-ui", "kind": "create_ui_screen", "name": "Mythic Start UI",
            "title": "Kurtların Yolu", "subtitle": "Mavi ateşi topla ve ormanı koru.",
            "buttonLabel": "MACERAYA BAŞLA", "color": "#48D7C4",
            "assetPath": "Assets/AIEngineerGenerated/UI/MythicStartUI.prefab",
        }]
        change_set = ChangeSetParser().parse(response)
        self.assertEqual(change_set.operations[0].kind, "create_ui_screen")
        self.assertEqual(change_set.operations[0].payload["assetPath"], "Assets/AIEngineerGenerated/UI/MythicStartUI.prefab")

    def test_planner_repairs_invalid_model_json_before_returning(self):
        router = FakeRouter(["not json", valid_response()])
        planner = AutonomousChangePlanner(config=FakeConfig(), router=router, context_builder=FakeContext(), retries=1)
        result = planner.plan({"prompt": "Add a score counter", "projectPath": "C:/Unity", "modelMode": "local"})
        self.assertEqual(result.operations[0].kind, "write_text")
        self.assertEqual(len(router.calls), 2)
        self.assertIn("failed protocol/project validation", router.calls[1]["prompt"])

    def test_local_orchestrator_hands_one_request_from_planner_to_code_specialist(self):
        brief = json.dumps({"behavior": ["Create a wolf prefab"], "distribution": ["Flux image asset", "Qwen Coder Unity wiring"], "feedback": [], "integration": [], "acceptance": []})
        router = FakeRouter([brief, valid_response()])
        planner = AutonomousChangePlanner(config=OrchestrationConfig(), router=router, context_builder=FakeContext())
        result = planner.plan({"prompt": "Create a wolf prefab with a yellow visual", "projectPath": "C:/Unity", "modelMode": "local"})
        self.assertEqual(result.operations[0].kind, "write_text")
        self.assertEqual([call["task"] for call in router.calls], ["feature_analysis", "code_generation"])
        self.assertIn("Flux image asset", router.calls[1]["prompt"])

    def test_default_planner_allows_two_grounding_retries_for_feature_code(self):
        planner = AutonomousChangePlanner(config=FakeConfig(), router=FakeRouter([valid_response()]), context_builder=FakeContext())
        self.assertEqual(planner.retries, 2)

    def test_entrance_ui_request_is_interpreted_by_the_local_model_not_a_keyword_script(self):
        router = FakeRouter([valid_response()])
        planner = AutonomousChangePlanner(config=FakeConfig(), router=router, context_builder=FakeContext())
        result = planner.plan({
            "prompt": "Oyunun temasini ve amacini anlatan mobil giris UI prefab'i olustur",
            "projectPath": "C:/Unity", "activeScene": "Assets/Scenes/WolfPath.unity", "modelMode": "local",
        })
        self.assertEqual(result.operations[0].kind, "write_text")
        self.assertEqual(len(router.calls), 1)

    def test_reference_image_request_instructs_the_local_model_to_make_an_editable_scene_aware_ui(self):
        router = FakeRouter([valid_response()])
        planner = AutonomousChangePlanner(config=FakeConfig(), router=router, context_builder=FakeContext())
        result = planner.plan({
            "prompt": "Referans görselin aynısını istiyorum",
            "projectPath": "C:/Unity", "imagePath": "", "targetOrientation": "landscape", "modelMode": "local",
        })
        self.assertEqual(result.operations[0].kind, "write_text")
        self.assertEqual(len(router.calls), 1)

    def test_reference_image_edit_is_not_blocked_when_vision_json_is_unusable(self):
        class FailingVision:
            def analyze(self, image_path, mode):
                raise ImageParseError("camera section was a string")

        with tempfile.TemporaryDirectory() as directory:
            image = Path(directory) / "reference.png"
            image.write_bytes(b"image")
            planner = AutonomousChangePlanner(config=FakeConfig(), router=FakeRouter([valid_response()]), context_builder=FakeContext(), vision_router=FailingVision())
            visual = planner._visual_context(str(image), "local")
        self.assertFalse(visual["analysisAvailable"])
        self.assertIn("Reference-image analysis was unavailable", visual["warning"])

    def test_reference_prefab_request_bypasses_unreliable_code_manifest_and_wires_flux_sprite(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            image = root / "Assets/AIEngineerGenerated/References/Wolf.png"
            image.parent.mkdir(parents=True)
            image.write_bytes(b"not-a-real-png")
            router = FakeRouter([])
            planner = AutonomousChangePlanner(config=FakeConfig(), router=router, context_builder=FakeContext())
            result = planner.plan({
                "prompt": "Kurdun gozlerini sari yapip prefab olarak ver", "projectPath": str(root),
                "imagePath": "Assets/AIEngineerGenerated/References/Wolf.png", "modelMode": "local",
            })
        self.assertEqual(router.calls, [])
        self.assertEqual([operation.kind for operation in result.operations], ["generate_image", "create_prefab"])
        self.assertEqual(result.operations[0].payload["sourceImagePath"], "Assets/AIEngineerGenerated/References/Wolf.png")
        self.assertEqual(result.operations[1].payload["sourceImagePath"], result.operations[0].payload["outputPath"])
        self.assertIn("Preserve the complete stone wolf", result.operations[0].payload["prompt"])
        self.assertIn("eyes yellow", result.operations[0].payload["prompt"])
        self.assertLess(result.operations[0].payload["editStrength"], 0.3)
        properties = result.operations[1].payload["components"][0]["properties"]
        self.assertEqual(properties[0]["objectPath"], result.operations[0].payload["outputPath"])

    def test_2d_reference_prefab_is_resolved_to_its_bound_sprite_image(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            image = root / "Assets/AIEngineerGenerated/Textures/Wolf.png"
            prefab = root / "Assets/AIEngineerGenerated/Prefabs/Wolf.prefab"
            image.parent.mkdir(parents=True)
            prefab.parent.mkdir(parents=True)
            image.write_bytes(b"not-a-real-png")
            image.with_suffix(".png.meta").write_text(
                "fileFormatVersion: 2\nguid: 0123456789abcdef0123456789abcdef\n",
                encoding="utf-8",
            )
            prefab.write_text(
                "SpriteRenderer:\n  m_Sprite: {fileID: 21300000, guid: 0123456789abcdef0123456789abcdef, type: 3}\n",
                encoding="utf-8",
            )
            planner = AutonomousChangePlanner(
                config=FakeConfig(), router=FakeRouter([]), context_builder=FakeContext(),
            )

            result = planner.plan({
                "prompt": "Bunun on, sol, sag ve arka gorunumlerini sprite olarak ver",
                "projectPath": str(root),
                "imagePath": "Assets/AIEngineerGenerated/Prefabs/Wolf.prefab",
                "assetMode": "2d",
                "modelMode": "local",
            })

        self.assertEqual(
            result.operations[0].payload["sourceImagePath"],
            "Assets/AIEngineerGenerated/Textures/Wolf.png",
        )
        self.assertIn("exactly four legs total", result.operations[0].payload["prompt"])
        self.assertIn("FRONT, LEFT, RIGHT, BACK", result.operations[0].payload["prompt"])

    def test_eye_only_color_edit_routes_through_pixel_preserving_local_vision_mask(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            image = root / "Assets/AIEngineerGenerated/References/Wolf.png"
            image.parent.mkdir(parents=True)
            image.write_bytes(b"not-a-real-png")
            planner = AutonomousChangePlanner(config=FakeConfig(), router=FakeRouter([]), context_builder=FakeContext())
            result = planner.plan({
                "prompt": "Referans gorselindeki kurdun sadece gozlerini sari yapip sprite olarak ver",
                "projectPath": str(root), "imagePath": "Assets/AIEngineerGenerated/References/Wolf.png",
                "modelMode": "local",
            })
        operation = result.operations[0].payload
        self.assertTrue(operation["preserveUnmaskedPixels"])
        self.assertEqual(operation["targetRegion"], "the wolf's two eyes")
        self.assertEqual(operation["targetColor"], "#FFD21F")

    def test_context_includes_selected_real_script_content(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / "Assets/Scripts").mkdir(parents=True)
            (root / "ProjectSettings").mkdir()
            (root / "ProjectSettings/ProjectVersion.txt").write_text("m_EditorVersion: 6000.3.18f1", encoding="utf-8")
            script = root / "Assets/Scripts/Inventory.cs"
            script.write_text("public sealed class Inventory {}", encoding="utf-8")
            documentation = root / "Assets/Documentation/ParticleEffects.md"
            documentation.parent.mkdir(parents=True)
            documentation.write_text("ParticleSystem supports startLifetime and startColor.", encoding="utf-8")
            context = UnityProjectContext().build(root, {
                "selectedAssets": ["Assets/Scripts/Inventory.cs"],
                "project": {"scenes": ["Assets/Scenes/Gameplay.unity"]},
            }, "envanteri düzelt")
        self.assertEqual(context["unity_version"], "6000.3.18f1")
        self.assertEqual(context["relevant_scripts"][0]["path"], "Assets/Scripts/Inventory.cs")
        self.assertIn("sealed class Inventory", context["relevant_scripts"][0]["content"])
        self.assertTrue(context["unity_documentation"])
        self.assertIn("ParticleSystem", context["unity_documentation"][0]["content"])
        self.assertEqual(context["assets"]["scenes"], ["Assets/Scenes/Gameplay.unity"])

    def test_repair_cannot_escape_original_files_or_drop_scene_behavior(self):
        previous = json.loads(valid_response())
        previous["operations"].append({"id": "op2", "kind": "create_game_object", "name": "Score Host", "primitive": "Cube"})
        escaped = json.loads(valid_response())
        escaped["operations"][0]["path"] = "Assets/Scripts/Unrelated.cs"
        repaired = json.loads(valid_response())
        repaired["operations"][0]["overwrite"] = True
        repaired["operations"].append({"id": "op2", "kind": "create_game_object", "name": "Score Host", "primitive": "Cube"})
        router = FakeRouter([json.dumps(escaped), json.dumps(repaired)])
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            target = root / "Assets/AIEngineerGenerated/ScoreCounter.cs"
            target.parent.mkdir(parents=True)
            target.write_text("broken", encoding="utf-8")
            planner = AutonomousChangePlanner(config=FakeConfig(), router=router, context_builder=FakeContext(), retries=1)
            result = planner.repair({
                "prompt": "Fix score counter", "projectPath": str(root), "modelMode": "local",
                "changeSet": previous, "diagnostics": ["ScoreCounter.cs(1): ; expected"],
            })
        self.assertEqual(result.operations[0].payload["path"], "Assets/AIEngineerGenerated/ScoreCounter.cs")
        self.assertEqual(len(router.calls), 2)
        self.assertIn("escaped original path scope", router.calls[1]["prompt"])

    def test_common_semicolon_error_is_repaired_without_model_drift(self):
        previous = json.loads(valid_response())
        previous["operations"][0]["path"] = "Assets/AIEngineerGenerated/AutoRepairProbe.cs"
        previous["operations"][0]["content"] = "using UnityEngine;\npublic class AutoRepairProbe : MonoBehaviour\n{\n    void Update()\n    {\n        transform.Rotate(Vector3.up)\n    }\n}\n"
        router = FakeRouter([])
        planner = AutonomousChangePlanner(config=FakeConfig(), router=router, context_builder=FakeContext())
        result = planner.repair({
            "prompt": "Fix AutoRepairProbe", "projectPath": "C:/Unity", "modelMode": "local",
            "changeSet": previous,
            "diagnostics": [r"Assets\AIEngineerGenerated\AutoRepairProbe.cs(6,37): error CS1002: ; expected"],
        })
        self.assertIn("transform.Rotate(Vector3.up);", result.operations[0].payload["content"])
        self.assertEqual(result.model, "compiler-rule-engine")
        self.assertEqual(router.calls, [])

    def test_qwen_code_is_read_only_agent_and_returns_manifest_text(self):
        captured = {}

        def runner(args, input_text, cwd, timeout, environment):
            captured.update(args=args, input=input_text, cwd=cwd, timeout=timeout, environment=environment)
            return 0, json.dumps([
                {"type": "system", "subtype": "session_start"},
                {"type": "result", "subtype": "success", "result": valid_response()},
            ]), ""

        client = QwenCodeClient(
            executable=sys.executable, model="qwen3:test", base_url="http://127.0.0.1:11434/v1",
            working_directory=".", prefer_account=False, runner=runner,
        )
        self.assertEqual(json.loads(client.generate("Create score", system="JSON only"))["protocol"], "ai-engineer.change-set/v1")
        self.assertIn("--safe-mode", captured["args"])
        self.assertIn("shell,write,edit,agent,web_fetch,web_search", captured["args"])
        self.assertEqual(captured["args"][captured["args"].index("--max-tool-calls") + 1], "25")
        self.assertEqual(captured["environment"]["OPENAI_BASE_URL"], "http://127.0.0.1:11434/v1")
        self.assertEqual(captured["environment"]["OPENAI_API_KEY"], "ollama")

    def test_codex_plus_provider_can_inspect_but_cannot_write_directly(self):
        captured = {}

        def runner(args, input_text, cwd, timeout, environment):
            captured.update(args=args, input=input_text, cwd=cwd, timeout=timeout)
            return 0, valid_response(), ""

        client = CodexCliClient(executable=sys.executable, working_directory=".", network_checker=lambda: True, runner=runner)
        self.assertEqual(json.loads(client.generate("Create score", system="JSON only"))["protocol"], "ai-engineer.change-set/v1")
        self.assertIn("exec", captured["args"])
        self.assertEqual(captured["args"][captured["args"].index("--sandbox") + 1], "read-only")
        self.assertEqual(captured["args"][captured["args"].index("--ask-for-approval") + 1], "never")
        self.assertIn("do not edit files", captured["args"][-1])

    def test_planner_accepts_qwen_code_and_codex_modes(self):
        for mode, expected_model in (("qwen_code", "qwen-code/qwen3:test"), ("codex", "codex-cli/chatgpt-default")):
            router = FakeRouter([valid_response()])
            planner = AutonomousChangePlanner(config=FakeConfig(), router=router, context_builder=FakeContext())
            result = planner.plan({"prompt": "Add a score counter", "projectPath": "C:/Unity", "modelMode": mode})
            self.assertEqual(result.model, expected_model)
            self.assertEqual(router.calls[0]["mode"], mode)

    def test_account_provider_failure_tries_the_other_account_not_local_model(self):
        class UnavailableQwen:
            @staticmethod
            def generate(prompt, task="chat", system=""):
                raise CodexCliUnavailable("offline")

        class CodexAccount:
            @staticmethod
            def generate(prompt, task="chat", system=""):
                return valid_response()

        client = AccountFailoverClient(UnavailableQwen(), CodexAccount())
        self.assertEqual(json.loads(client.generate("Create score"))["protocol"], "ai-engineer.change-set/v1")
        self.assertEqual(client.last_provider, "CodexAccount")

    def test_local_plans_have_a_bounded_generation_budget(self):
        captured = {}

        def transport(endpoint, payload):
            captured.update(payload)
            return {"message": {"content": valid_response()}}

        from Source.LLM.ollama_client import OllamaClient
        OllamaClient(model="qwen3:test", transport=transport).generate("Create UI", task="code_generation")
        self.assertEqual(captured["options"]["num_predict"], 6144)
        self.assertIsInstance(captured["format"], dict)
        self.assertIn("change_set", captured["format"]["properties"]["responseType"]["enum"])
        self.assertNotIn("role", captured["format"]["properties"])
        operation_variants = captured["format"]["properties"]["operations"]["items"]["oneOf"]
        variants_by_kind = {
            variant["properties"]["kind"]["enum"][0]: variant
            for variant in operation_variants
        }
        self.assertEqual(
            variants_by_kind["add_component"]["required"],
            ["id", "kind", "targetPath", "component"],
        )
        self.assertEqual(
            variants_by_kind["replace_text"]["required"],
            ["id", "kind", "path", "search", "replacement"],
        )

    def test_chatgpt_handoff_schema_hard_limits_verbose_local_json(self):
        captured = {}

        def transport(endpoint, payload):
            captured.update(payload)
            return {"message": {"content": valid_response()}}

        from Source.LLM.ollama_client import OllamaClient
        OllamaClient(model="qwen3:test", transport=transport).generate(
            "Validate a ChatGPT brief", task="orchestration_validation"
        )
        schema = captured["format"]["properties"]
        self.assertNotIn("summary", schema)
        self.assertNotIn("answer", schema)
        self.assertNotIn("explanation", schema)
        self.assertNotIn("warnings", schema)
        self.assertEqual(schema["operations"]["maxItems"], 3)
        operation_variants = schema["operations"]["items"]["oneOf"]
        variants_by_kind = {
            variant["properties"]["kind"]["enum"][0]: variant
            for variant in operation_variants
        }
        self.assertEqual(
            variants_by_kind["add_component"]["required"],
            ["id", "kind", "targetPath", "component"],
        )
        self.assertEqual(
            variants_by_kind["replace_text"]["required"],
            ["id", "kind", "path", "search", "replacement"],
        )

    def test_legacy_script_edit_aliases_are_normalized_and_redundant_component_is_removed(self):
        response = json.dumps({
            "protocol": "ai-engineer.change-set/v1",
            "responseType": "change_set",
            "requestId": "line-edit-test",
            "summary": "Top araligi duzeltilecek.",
            "answer": "",
            "risk": "MEDIUM",
            "requiresConfirmation": True,
            "operations": [
                {
                    "id": "op-001",
                    "kind": "add_component",
                    "targetPath": "Assets/Scripts/Managers/BallChainManager.cs",
                    "componentType": "RepositionAllBalls",
                },
                {
                    "id": "op-002",
                    "kind": "replace_text",
                    "targetPath": "Assets/Scripts/Managers/BallChainManager.cs",
                    "searchText": "public void AddBall(BallChain ball)",
                    "replacementText": "public void AddBall(BallChain ball) { }",
                },
            ],
            "validation": {"compile": True, "playMode": True, "checks": []},
        })
        normalized = json.loads(
            AutonomousChangePlanner._normalize_scene_operation_aliases(
                response,
                {"scene_objects": [{"name": "BallChainManager"}]},
            )
        )
        self.assertEqual(len(normalized["operations"]), 1)
        operation = normalized["operations"][0]
        self.assertEqual(operation["kind"], "replace_text")
        self.assertEqual(operation["path"], "Assets/Scripts/Managers/BallChainManager.cs")
        self.assertEqual(operation["search"], "public void AddBall(BallChain ball)")
        self.assertEqual(operation["replacement"], "public void AddBall(BallChain ball) { }")
        self.assertNotIn("targetPath", operation)
        self.assertNotIn("searchText", operation)
        self.assertNotIn("replacementText", operation)

    def test_line_range_script_edit_is_compiled_to_exact_method_replacement(self):
        source = """public class BallChainManager
{
    void Update()
    {
        InitializeSpacingFromCollider();
    }

    void InitializeSpacingFromCollider()
    {
        if (spacingInitialized)
            return;
        spacingInitialized = true;
    }

    public void AddBall(BallChain ball)
    {
        balls.Add(ball);
    }
}
"""
        replacement = """void InitializeSpacingFromCollider()
{
    if (spacingInitialized || balls.Count == 0)
        return;
    spacingInitialized = true;
}"""
        response = json.dumps({
            "protocol": "ai-engineer.change-set/v1",
            "responseType": "change_set",
            "requestId": "line-edit-test",
            "summary": "Top araligi duzeltilecek.",
            "answer": "",
            "risk": "MEDIUM",
            "requiresConfirmation": True,
            "operations": [{
                "id": "modify-script",
                "kind": "replace_text",
                "path": "Assets/Scripts/Managers/BallChainManager.cs",
                "startLine": 104,
                "endLine": 123,
                "text": replacement,
            }],
            "validation": {"compile": True, "playMode": True, "checks": []},
            "explanation": [],
            "warnings": [],
        })
        normalized = json.loads(
            AutonomousChangePlanner._normalize_scene_operation_aliases(
                response,
                {"relevant_scripts": [{
                    "path": "Assets/Scripts/Managers/BallChainManager.cs",
                    "content": source,
                }]},
            )
        )
        operation = normalized["operations"][0]
        self.assertEqual(operation["replacement"], replacement)
        self.assertIn("if (spacingInitialized)", operation["search"])
        self.assertNotIn("public void AddBall", operation["search"])
        self.assertNotIn("startLine", operation)
        self.assertNotIn("endLine", operation)
        ChangeSetParser().parse(normalized)

    def test_full_csharp_content_on_replace_text_is_compiled_to_exact_safe_rewrite(self):
        source = """using UnityEngine;
public class BallChainManager : MonoBehaviour
{
    public float spacing = 0.65f;
    void Update()
    {
        InitializeSpacingFromCollider();
    }
    void InitializeSpacingFromCollider()
    {
        spacing = 0.65f;
    }
}
"""
        candidate = source.replace("spacing = 0.65f;", "spacing = 0.8f;")
        response = json.dumps({
            "protocol": "ai-engineer.change-set/v1",
            "responseType": "change_set",
            "requestId": "full-file-test",
            "summary": "Top araligi duzeltilecek.",
            "answer": "",
            "risk": "MEDIUM",
            "requiresConfirmation": True,
            "operations": [{
                "id": "op-001",
                "kind": "replace_text",
                "path": "Assets/Scripts/Managers/BallChainManager.cs",
                "content": candidate,
            }],
            "validation": {"compile": True, "playMode": True, "checks": []},
            "explanation": [],
            "warnings": [],
        })
        normalized = json.loads(
            AutonomousChangePlanner._normalize_scene_operation_aliases(
                response,
                {"relevant_scripts": [{
                    "path": "Assets/Scripts/Managers/BallChainManager.cs",
                    "content": source,
                }]},
            )
        )
        operation = normalized["operations"][0]
        self.assertEqual(operation["search"], source)
        self.assertEqual(operation["replacement"], candidate)
        self.assertNotIn("content", operation)
        ChangeSetParser().parse(normalized)

    def test_truncated_full_csharp_content_is_not_accepted_as_safe_rewrite(self):
        source = """using UnityEngine;
public class BallChainManager : MonoBehaviour
{
    void Update() { InitializeSpacingFromCollider(); }
    void InitializeSpacingFromCollider() { }
}
"""
        truncated = """using UnityEngine;
public class BallChainManager : MonoBehaviour
{
    void Update() { InitializeSpacingFromCollider(); }
"""
        self.assertFalse(
            AutonomousChangePlanner._is_safe_complete_csharp_rewrite(
                source,
                truncated,
                "Assets/Scripts/Managers/BallChainManager.cs",
            )
        )

    def test_scene_asset_aliases_are_compiled_to_component_and_active_operations(self):
        response = json.dumps({
            "protocol": "ai-engineer.change-set/v1",
            "responseType": "change_set",
            "requestId": "effect-cleanup",
            "summary": "Gereksiz efektler kapatilacak.",
            "answer": "",
            "risk": "MEDIUM",
            "requiresConfirmation": True,
            "operations": [
                {
                    "id": "disable-observer",
                    "kind": "set_property",
                    "targetPath": "Assets/Scenes/SampleScene.unity",
                    "property": "AI Feature - Ball Pop Lightning/BallPopLightningObserver/enabled",
                    "value": False,
                },
                {
                    "id": "disable-lightning",
                    "kind": "delete_asset",
                    "path": "Assets/Scenes/SampleScene.unity/WolfMouth/Lightning Hit Blue(Clone)",
                },
                {
                    "id": "disable-smoke",
                    "kind": "delete_asset",
                    "path": "Assets/Scenes/SampleScene.unity/WolfMouth/Smoke puff(Clone)",
                },
            ],
            "validation": {"compile": False, "playMode": True, "checks": []},
            "explanation": [],
            "warnings": [],
        })
        normalized = json.loads(
            AutonomousChangePlanner._normalize_scene_operation_aliases(
                response,
                {"scene_objects": [
                    {"name": "AI Feature - Ball Pop Lightning"},
                    {"name": "WolfMouth", "children": [
                        {"name": "Lightning Hit Blue(Clone)", "path": "WolfMouth/Lightning Hit Blue(Clone)"},
                        {"name": "Smoke puff(Clone)", "path": "WolfMouth/Smoke puff(Clone)"},
                    ]},
                ]},
            )
        )
        observer, lightning, smoke = normalized["operations"]
        self.assertEqual(observer["targetPath"], "AI Feature - Ball Pop Lightning")
        self.assertEqual(observer["component"], "BallPopLightningObserver")
        self.assertEqual(observer["property"], "enabled")
        self.assertEqual(observer["value"], "false")
        self.assertEqual(observer["valueType"], "bool")
        self.assertEqual(lightning["kind"], "set_game_object_active")
        self.assertEqual(lightning["targetPath"], "WolfMouth/Lightning Hit Blue(Clone)")
        self.assertFalse(lightning["active"])
        self.assertEqual(smoke["targetPath"], "WolfMouth/Smoke puff(Clone)")
        ChangeSetParser().parse(normalized)

    def test_scene_prefixed_set_property_active_alias_becomes_game_object_operation(self):
        response = json.dumps({
            "protocol": "ai-engineer.change-set/v1",
            "responseType": "change_set",
            "requestId": "active-alias",
            "summary": "Efektler kapatilacak.",
            "answer": "",
            "risk": "MEDIUM",
            "requiresConfirmation": True,
            "operations": [
                {
                    "id": "set_active_0",
                    "kind": "set_property",
                    "targetPath": "Assets/Scenes/SampleScene.unity/WolfMouth/Smoke puff(Clone)",
                    "property": "active",
                    "value": False,
                },
                {
                    "id": "set_active_1",
                    "kind": "set_property",
                    "targetPath": "Assets/Scenes/SampleScene.unity/WolfMouth/Lightning Hit Blue(Clone)",
                    "property": "active",
                    "value": "false",
                },
            ],
            "validation": {"compile": False, "playMode": True, "checks": []},
            "explanation": [],
            "warnings": [],
        })
        normalized = json.loads(
            AutonomousChangePlanner._normalize_scene_operation_aliases(response, {})
        )
        self.assertEqual(
            [operation["kind"] for operation in normalized["operations"]],
            ["set_game_object_active", "set_game_object_active"],
        )
        self.assertEqual(
            normalized["operations"][0]["targetPath"],
            "WolfMouth/Smoke puff(Clone)",
        )
        self.assertFalse(normalized["operations"][0]["active"])
        self.assertFalse(normalized["operations"][1]["active"])
        ChangeSetParser().parse(normalized)

    def test_scene_deletion_collapse_is_recovered_from_chatgpt_candidate_operations(self):
        response = json.dumps({
            "protocol": "ai-engineer.change-set/v1",
            "responseType": "change_set",
            "requestId": "collapsed-scene-delete",
            "summary": "Efektler kaldirilacak.",
            "answer": "",
            "risk": "HIGH",
            "requiresConfirmation": True,
            "operations": [
                {"id": "bad-1", "kind": "delete_asset", "path": "Assets/Scenes/SampleScene.unity"},
                {"id": "bad-2", "kind": "delete_asset", "path": "Assets/Scenes/SampleScene.unity"},
                {"id": "bad-3", "kind": "delete_asset", "path": "Assets/Scenes/SampleScene.unity"},
            ],
            "validation": {"compile": False, "playMode": True, "checks": []},
            "explanation": [],
            "warnings": [],
        })
        brief = """CANDIDATE OPERATIONS
1. destroy_game_object
   scene: Assets/Scenes/SampleScene.unity
   object_path: WolfMouth/Smoke puff(Clone)
2. destroy_game_object
   scene: Assets/Scenes/SampleScene.unity
   object_path: WolfMouth/Lightning Hit Blue(Clone)
3. remove_component
   scene: Assets/Scenes/SampleScene.unity
   object_path: AI Feature - Ball Pop Lightning
   component_type: BallPopLightningObserver
"""
        normalized = json.loads(
            AutonomousChangePlanner._normalize_scene_operation_aliases(
                response,
                {},
                brief,
            )
        )
        self.assertEqual(normalized["risk"], "MEDIUM")
        self.assertEqual(
            [operation["kind"] for operation in normalized["operations"]],
            ["set_game_object_active", "set_game_object_active", "set_property"],
        )
        self.assertEqual(
            normalized["operations"][0]["targetPath"],
            "WolfMouth/Smoke puff(Clone)",
        )
        self.assertEqual(
            normalized["operations"][2]["component"],
            "BallPopLightningObserver",
        )
        self.assertEqual(normalized["operations"][2]["value"], "false")
        ChangeSetParser().parse(normalized)

    def test_repair_scene_delete_with_target_path_is_normalized_before_deletion_guard(self):
        response = json.dumps({
            "protocol": "ai-engineer.change-set/v1",
            "responseType": "change_set",
            "requestId": "repair-scene-alias",
            "summary": "Efekt kapatilacak.",
            "answer": "",
            "risk": "LOW",
            "requiresConfirmation": True,
            "operations": [
                {
                    "id": "destroy-smoke",
                    "kind": "delete_asset",
                    "path": "Assets/Scenes/SampleScene.unity",
                    "targetPath": "WolfMouth/Smoke puff(Clone)",
                },
                {
                    "id": "destroy-observer",
                    "kind": "delete_asset",
                    "path": "Assets/Scenes/SampleScene.unity",
                    "name": "AI Feature - Ball Pop Lightning",
                },
            ],
            "validation": {"compile": False, "playMode": True, "checks": []},
            "explanation": [],
            "warnings": [],
        })
        normalized = json.loads(
            AutonomousChangePlanner._normalize_scene_operation_aliases(response, {})
        )
        self.assertEqual(
            [operation["kind"] for operation in normalized["operations"]],
            ["set_game_object_active", "set_game_object_active"],
        )
        self.assertEqual(
            normalized["operations"][0]["targetPath"],
            "WolfMouth/Smoke puff(Clone)",
        )
        self.assertEqual(
            normalized["operations"][1]["targetPath"],
            "AI Feature - Ball Pop Lightning",
        )
        self.assertFalse(normalized["operations"][0]["active"])
        ChangeSetParser().parse(normalized)

    def test_parser_itself_canonicalizes_scene_object_delete_alias(self):
        response = json.loads(valid_response())
        response["operations"] = [{
            "id": "destroy_scene_object",
            "kind": "delete_asset",
            "path": "Assets/Scenes/SampleScene.unity",
            "assetPath": "",
            "scenePath": "",
            "targetPath": "WolfMouth/Smoke puff(Clone)",
            "name": "",
            "content": "",
        }]
        parsed = ChangeSetParser().parse(response)
        self.assertEqual(parsed.operations[0].kind, "set_game_object_active")
        self.assertEqual(
            parsed.operations[0].payload["targetPath"],
            "WolfMouth/Smoke puff(Clone)",
        )
        self.assertFalse(parsed.operations[0].payload["active"])
        self.assertNotEqual(parsed.risk, "HIGH")

    def test_set_active_scene_target_uses_object_path_in_normalizer_and_parser(self):
        response = json.loads(valid_response())
        response["operations"] = [{
            "id": "set_game_object_active",
            "kind": "set_game_object_active",
            "targetPath": "Assets/Scenes/SampleScene.unity",
            "active": False,
            "objectPath": "WolfMouth/Smoke puff(Clone)",
        }]
        normalized = json.loads(
            AutonomousChangePlanner._normalize_scene_operation_aliases(
                json.dumps(response),
                {},
            )
        )
        self.assertEqual(
            normalized["operations"][0]["targetPath"],
            "WolfMouth/Smoke puff(Clone)",
        )
        self.assertNotIn("objectPath", normalized["operations"][0])
        parsed_normalized = ChangeSetParser().parse(normalized)
        self.assertEqual(
            parsed_normalized.operations[0].payload["targetPath"],
            "WolfMouth/Smoke puff(Clone)",
        )
        parsed_direct = ChangeSetParser().parse(response)
        self.assertEqual(
            parsed_direct.operations[0].payload["targetPath"],
            "WolfMouth/Smoke puff(Clone)",
        )

    def test_set_property_scene_target_with_active_self_path_is_canonicalized(self):
        response = json.loads(valid_response())
        response["operations"] = [
            {
                "id": "op1",
                "kind": "set_property",
                "targetPath": "Assets/Scenes/SampleScene.unity",
                "property": "WolfMouth/Smoke puff(Clone).activeSelf",
                "value": False,
            },
            {
                "id": "op2",
                "kind": "set_property",
                "targetPath": "Assets/Scenes/SampleScene.unity",
                "property": "WolfMouth/Lightning Hit Blue(Clone).activeSelf",
                "value": "false",
            },
        ]
        normalized = json.loads(
            AutonomousChangePlanner._normalize_scene_operation_aliases(
                json.dumps(response),
                {},
            )
        )
        self.assertEqual(
            [operation["kind"] for operation in normalized["operations"]],
            ["set_game_object_active", "set_game_object_active"],
        )
        self.assertEqual(
            normalized["operations"][0]["targetPath"],
            "WolfMouth/Smoke puff(Clone)",
        )
        self.assertFalse(normalized["operations"][0]["active"])
        parsed_direct = ChangeSetParser().parse(response)
        self.assertEqual(
            parsed_direct.operations[1].payload["targetPath"],
            "WolfMouth/Lightning Hit Blue(Clone)",
        )
        self.assertFalse(parsed_direct.operations[1].payload["active"])

    def test_normal_answer_uses_one_model_call_without_a_second_review(self):
        response = json.dumps({
            "protocol": "ai-engineer.change-set/v1", "responseType": "answer",
            "answer": "Canvas Scaler arayuzu hedef cozunurluge uyarlar.", "operations": [],
            "risk": "LOW", "requiresConfirmation": False,
            "validation": {"compile": False, "playMode": False, "checks": []},
        })
        router = FakeRouter([response])
        planner = AutonomousChangePlanner(config=FakeConfig(), router=router, context_builder=FakeContext())
        result = planner.plan({"prompt": "Canvas Scaler nedir?", "projectPath": "C:/Unity", "modelMode": "local"})
        self.assertEqual(result.responseType, "answer")
        self.assertEqual(len(router.calls), 1)

    def test_parser_accepts_grounded_answer_without_fake_operations(self):
        response = {
            "protocol": "ai-engineer.change-set/v1", "responseType": "answer",
            "answer": "Canvas Scaler ekran boyutuna göre UI ölçekler.", "operations": [],
            "risk": "LOW", "requiresConfirmation": False,
            "validation": {"compile": False, "playMode": False, "checks": []},
        }
        result = ChangeSetParser().parse(response, model="qwen3:test")
        self.assertEqual(result.responseType, "answer")
        self.assertEqual(result.operations, [])

    def test_parser_accepts_complete_unity_animation_workflow(self):
        response = json.loads(valid_response())
        response["operations"] = [
            {"id": "clip", "kind": "create_animation_clip", "name": "WolfRun",
             "assetPath": "Assets/AIEngineerGenerated/Animations/WolfRun.anim", "property": "localPosition.x",
             "fromValue": 0.0, "toValue": 3.0, "duration": 0.6, "loop": True},
            {"id": "controller", "kind": "create_animator_controller", "name": "Wolf",
             "assetPath": "Assets/AIEngineerGenerated/Animations/Wolf.controller"},
            {"id": "idle", "kind": "create_animator_state", "controllerPath": "Assets/AIEngineerGenerated/Animations/Wolf.controller", "state": "Idle"},
            {"id": "run", "kind": "create_animator_state", "controllerPath": "Assets/AIEngineerGenerated/Animations/Wolf.controller", "state": "Run",
             "clipPath": "Assets/AIEngineerGenerated/Animations/WolfRun.anim"},
            {"id": "transition", "kind": "create_animator_transition", "controllerPath": "Assets/AIEngineerGenerated/Animations/Wolf.controller",
             "fromState": "Idle", "toState": "Run", "duration": 0.15, "hasExitTime": False},
            {"id": "assign", "kind": "assign_animation", "targetPath": "Wolf", "controllerPath": "Assets/AIEngineerGenerated/Animations/Wolf.controller"},
        ]
        result = ChangeSetParser().parse(response)
        self.assertEqual([operation.kind for operation in result.operations][-1], "assign_animation")
        self.assertEqual(result.operations[0].payload["assetPath"], "Assets/AIEngineerGenerated/Animations/WolfRun.anim")

    def test_parser_rejects_animation_assets_with_wrong_extensions(self):
        response = json.loads(valid_response())
        response["operations"] = [{"id": "clip", "kind": "create_animation_clip", "name": "Bad", "assetPath": "Assets/Bad.controller"}]
        with self.assertRaisesRegex(ProtocolError, "must end in .anim"):
            ChangeSetParser().parse(response)

    def test_parser_rejects_animation_curve_outside_supported_transform_fields(self):
        response = json.loads(valid_response())
        response["operations"] = [{
            "id": "clip", "kind": "create_animation_clip", "name": "BadCurve",
            "assetPath": "Assets/AIEngineerGenerated/Animations/BadCurve.anim",
            "property": "m_UnsafeSerializedValue",
        }]
        with self.assertRaisesRegex(ProtocolError, "supported Transform float property"):
            ChangeSetParser().parse(response)

    def test_parser_accepts_audio_assignment(self):
        response = json.loads(valid_response())
        response["operations"] = [{
            "id": "audio", "kind": "assign_audio", "targetPath": "WolfMouth",
            "audioClipPath": "Assets/Audio/WolfBlast.wav", "volume": 0.8,
            "spatialBlend": 0.5, "loop": False, "playOnAwake": False,
        }]
        result = ChangeSetParser().parse(response)
        self.assertEqual(result.operations[0].kind, "assign_audio")
        self.assertEqual(result.operations[0].payload["audioClipPath"], "Assets/Audio/WolfBlast.wav")

    def test_parser_rejects_invalid_audio_assignment(self):
        response = json.loads(valid_response())
        response["operations"] = [{
            "id": "audio", "kind": "assign_audio", "targetPath": "WolfMouth",
            "audioClipPath": "Assets/Audio/WolfBlast.txt", "volume": 1.4,
        }]
        with self.assertRaisesRegex(ProtocolError, "supported Unity audio asset"):
            ChangeSetParser().parse(response)

    def test_audio_alias_normalizer_omits_invented_clip_without_failing_other_work(self):
        response = json.dumps({
            "protocol": "ai-engineer.change-set/v1", "responseType": "change_set",
            "summary": "Efekt ve ses eklenecek.", "risk": "MEDIUM",
            "requiresConfirmation": True,
            "operations": [
                {"id": "effect", "kind": "create_effect", "name": "Explosion"},
                {"id": "audio", "kind": "assign_audio", "targetPath": "WolfMouth",
                 "audioClipPath": "Assets/Audio/patlama-dosyasi"},
            ],
            "validation": {"compile": False, "playMode": False, "checks": []},
            "warnings": [],
        })
        normalized = json.loads(
            AutonomousChangePlanner._normalize_scene_operation_aliases(
                response, {"assets": {"audio": ["Assets/Combo.wav"]}},
            )
        )
        self.assertEqual([item["kind"] for item in normalized["operations"]], ["create_effect"])
        self.assertIn("projede bulunamadığı", normalized["warnings"][0])
        ChangeSetParser().parse(normalized)

    def test_audio_alias_normalizer_keeps_real_project_clip(self):
        response = json.dumps({
            "protocol": "ai-engineer.change-set/v1", "responseType": "change_set",
            "summary": "Ses eklenecek.", "risk": "MEDIUM", "requiresConfirmation": True,
            "operations": [{
                "id": "audio", "kind": "assign_audio", "targetPath": "WolfMouth",
                "clipPath": "Assets/Combo.wav",
            }],
            "validation": {"compile": False, "playMode": False, "checks": []},
            "warnings": [],
        })
        normalized = json.loads(
            AutonomousChangePlanner._normalize_scene_operation_aliases(
                response, {"assets": {"audio": ["Assets/Combo.wav"]}},
            )
        )
        self.assertEqual(normalized["operations"][0]["audioClipPath"], "Assets/Combo.wav")
        self.assertNotIn("clipPath", normalized["operations"][0])
        ChangeSetParser().parse(normalized)

    def test_prefab_audio_component_dialect_collapses_to_assign_audio(self):
        prefab = "Assets/Effects/Lightning.prefab"
        response = json.dumps({
            "protocol": "ai-engineer.change-set/v1", "responseType": "change_set",
            "summary": "Prefab sesi bağlanacak.", "risk": "MEDIUM", "requiresConfirmation": True,
            "operations": [
                {"id": "component", "kind": "add_component", "targetPath": prefab,
                 "component": "UnityEngine.AudioSource"},
                {"id": "clip", "kind": "set_property", "targetPath": prefab,
                 "property": "m_audioClip", "value": "Assets/Combo.wav"},
                {"id": "volume", "kind": "set_property", "targetPath": prefab,
                 "property": "m_volume", "value": 0.75},
            ],
            "validation": {"compile": False, "playMode": False, "checks": []},
            "warnings": [],
        })
        normalized = json.loads(
            AutonomousChangePlanner._normalize_scene_operation_aliases(
                response,
                {"assets": {"audio": ["Assets/Combo.wav"], "prefabs": [prefab]}},
            )
        )
        self.assertEqual(len(normalized["operations"]), 1)
        operation = normalized["operations"][0]
        self.assertEqual(operation["kind"], "assign_audio")
        self.assertEqual(operation["targetPath"], prefab)
        self.assertEqual(operation["audioClipPath"], "Assets/Combo.wav")
        self.assertEqual(operation["volume"], 0.75)
        ChangeSetParser().parse(normalized)

    def test_scene_asset_dotted_properties_map_to_real_objects_and_components(self):
        response = json.dumps({
            "protocol": "ai-engineer.change-set/v1", "responseType": "change_set",
            "summary": "Ses ve efekt referansları bağlanacak.", "risk": "MEDIUM",
            "requiresConfirmation": True,
            "operations": [
                {"id": "sound", "kind": "set_property",
                 "targetPath": "Assets/Scenes/SampleScene.unity",
                 "property": "BallChainManager.comboSound", "value": "Assets/Combo.wav"},
                {"id": "effect", "kind": "set_property",
                 "targetPath": "Assets/Scenes/SampleScene.unity",
                 "property": "AI Feature - Ball Pop Lightning.BallPopLightningObserver.lightningPrefab",
                 "value": "Assets/Effects/Lightning.prefab"},
            ],
            "validation": {"compile": False, "playMode": False, "checks": []},
            "warnings": [],
        })
        normalized = json.loads(
            AutonomousChangePlanner._normalize_scene_operation_aliases(
                response,
                {
                    "scene_objects": [
                        {"name": "BallChainManager"},
                        {"name": "AI Feature - Ball Pop Lightning"},
                    ],
                    "assets": {
                        "audio": ["Assets/Combo.wav"],
                        "prefabs": ["Assets/Effects/Lightning.prefab"],
                    },
                },
            )
        )
        sound, effect = normalized["operations"]
        self.assertEqual(sound["targetPath"], "BallChainManager")
        self.assertEqual(sound["component"], "BallChainManager")
        self.assertEqual(sound["property"], "comboSound")
        self.assertEqual(sound["objectPath"], "Assets/Combo.wav")
        self.assertEqual(effect["targetPath"], "AI Feature - Ball Pop Lightning")
        self.assertEqual(effect["component"], "BallPopLightningObserver")
        self.assertEqual(effect["property"], "lightningPrefab")
        self.assertEqual(effect["objectPath"], "Assets/Effects/Lightning.prefab")
        ChangeSetParser().parse(normalized)

    def test_prefab_audio_alias_recovers_clip_from_unity_user_prompt(self):
        prefab = "Assets/Effects/Lightning.prefab"
        response = json.dumps({
            "protocol": "ai-engineer.change-set/v1", "responseType": "change_set",
            "summary": "Prefab sesi ayarlanacak.", "risk": "MEDIUM", "requiresConfirmation": True,
            "operations": [
                {"id": "component", "kind": "add_component", "targetPath": prefab,
                 "component": "UnityEngine.AudioSource"},
                {"id": "awake", "kind": "set_property", "targetPath": prefab,
                 "property": "m_PlayOnAwake", "value": True},
                {"id": "loop", "kind": "set_property", "targetPath": prefab,
                 "property": "m_Loop", "value": False},
            ],
            "validation": {"compile": False, "playMode": False, "checks": []},
            "warnings": [],
        })
        normalized = json.loads(
            AutonomousChangePlanner._normalize_scene_operation_aliases(
                response,
                {"assets": {"audio": ["Assets/Combo.wav"], "prefabs": [prefab]}},
                "",
                "Yıldırım efektine Assets/Combo.wav sesini bağla.",
            )
        )
        self.assertEqual(len(normalized["operations"]), 1)
        operation = normalized["operations"][0]
        self.assertEqual(operation["kind"], "assign_audio")
        self.assertEqual(operation["audioClipPath"], "Assets/Combo.wav")
        self.assertTrue(operation["playOnAwake"])
        self.assertFalse(operation["loop"])
        ChangeSetParser().parse(normalized)

    def test_grounding_accepts_safe_answer_for_unavailable_effect_dependency(self):
        answer = ChangeSetParser().parse({
            "protocol": "ai-engineer.change-set/v1", "responseType": "answer",
            "summary": "Ses dosyası bulunamadı.", "answer": "Ses dosyası bulunamadı.",
            "risk": "LOW", "requiresConfirmation": False, "operations": [],
            "validation": {"compile": False, "playMode": False, "checks": []},
        })
        AutonomousChangePlanner._validate_project_grounding(
            answer, {"scene_objects": [], "assets": {}}, "patlama efekti ekle",
        )

    def test_runtime_reference_fields_are_wired_from_grounded_specialist_assets(self):
        response = json.dumps({
            "protocol": "ai-engineer.change-set/v1", "responseType": "change_set",
            "summary": "Patlama geri bildirimi eklenecek.", "risk": "MEDIUM",
            "requiresConfirmation": True,
            "operations": [{
                "id": "fields", "kind": "replace_text",
                "path": "Assets/Scripts/Managers/BallChainManager.cs",
                "search": "public AudioClip popSound;",
                "replacement": (
                    "public GameObject lightningHitEffect;\n"
                    "public AudioClip lightningSound;\n"
                    "public AudioClip popSound;"
                ),
            }],
            "validation": {"compile": True, "playMode": True, "checks": []},
            "warnings": [],
        })
        context = {
            "scene_objects": [{"name": "BallChainManager"}],
            "assets": {
                "audio": ["Assets/Combo.wav"],
                "prefabs": ["Assets/Effects/Lightning.prefab"],
            },
        }
        brief = (
            "Use Assets/Effects/Lightning.prefab and Assets/Combo.wav. "
            "Inspector: BallChainManager.lightningHitEffect and lightningSound."
        )
        normalized = json.loads(
            AutonomousChangePlanner._normalize_scene_operation_aliases(
                response, context, brief,
                "Top patladığında yıldırım ve Assets/Combo.wav sesini kullan.",
            )
        )
        self.assertEqual(len(normalized["operations"]), 3)
        wires = {
            operation["property"]: operation
            for operation in normalized["operations"]
            if operation["kind"] == "set_property"
        }
        self.assertEqual(wires["lightningHitEffect"]["objectPath"], "Assets/Effects/Lightning.prefab")
        self.assertEqual(wires["lightningSound"]["objectPath"], "Assets/Combo.wav")
        ChangeSetParser().parse(normalized)

    def test_grounded_lightning_audio_request_uses_existing_observer_and_prefab(self):
        planner = AutonomousChangePlanner(
            config=FakeConfig(), router=FakeRouter([]), context_builder=FakeContext(),
        )
        context = {
            "scene_objects": [{
                "name": "AI Feature - Ball Pop Lightning",
                "path": "AI Feature - Ball Pop Lightning",
                "components": ["Transform", "BallPopLightningObserver"],
            }],
            "assets": {
                "audio": ["Assets/Combo.wav", "Assets/normal.wav"],
                "prefabs": [
                    "Assets/Matthew Guz/Hits Effects FREE/Prefab/Lightning Hit Blue.prefab",
                ],
            },
        }
        result = planner._effect_audio_change_set(
            "Top patladığında yıldırım efekti oluştur ve Assets/Combo.wav sesini aynı noktadan çal.",
            context,
        )
        self.assertIsNotNone(result)
        self.assertEqual(
            [operation.kind for operation in result.operations],
            ["assign_audio", "set_property", "set_property"],
        )
        self.assertEqual(result.operations[0].payload["audioClipPath"], "Assets/Combo.wav")
        self.assertEqual(result.operations[1].payload["property"], "lightningPrefab")
        self.assertEqual(result.operations[2].payload["value"], "true")

    def test_scene_effect_specialist_attaches_glow_to_grounded_target(self):
        planner = AutonomousChangePlanner(
            config=FakeConfig(), router=FakeRouter([]), context_builder=FakeContext(),
        )
        result = planner._scene_effect_change_set(
            "MaviTop nesnesinin üzerinde sürekli mavi parlama efekti oluştur.",
            {
                "scene_objects": [
                    {"name": "Main Camera", "path": "Main Camera"},
                    {
                        "name": "MaviTop",
                        "path": "Gameplay/Collectibles/MaviTop",
                        "components": ["Transform", "SpriteRenderer"],
                        "boundsCenter": {"x": 2.0, "y": 1.0, "z": 0.0},
                        "boundsSize": {"x": 0.8, "y": 0.8, "z": 0.1},
                    },
                ],
            },
        )
        self.assertIsNotNone(result)
        self.assertEqual(len(result.operations), 1)
        self.assertEqual(result.operations[0].kind, "create_effect")
        self.assertEqual(result.operations[0].payload["targetPath"], "Gameplay/Collectibles/MaviTop")
        self.assertTrue(result.operations[0].payload["loop"])

    def test_visual_background_effect_never_falls_back_to_same_color_game_object(self):
        planner = AutonomousChangePlanner(
            config=FakeConfig(), router=FakeRouter([]), context_builder=FakeContext(),
        )
        with tempfile.TemporaryDirectory() as directory:
            result = planner._scene_effect_change_set(
                "Ekranın arka planındaki mavi elmas görselinin üstüne parlama efekti ekle.",
                {
                    "project_root": directory,
                    "scene_objects": [
                        {"name": "MaviTop", "path": "Gameplay/MaviTop", "components": ["SpriteRenderer"]},
                    ],
                },
            )
        self.assertIsNotNone(result)
        self.assertTrue(result.IsAnswer if hasattr(result, "IsAnswer") else result.responseType == "answer")
        self.assertEqual(result.operations, [])
        self.assertNotIn("MaviTop", result.answer)

    def test_effect_specialist_never_creates_particles_for_removal_intent(self):
        planner = AutonomousChangePlanner(
            config=FakeConfig(), router=FakeRouter([]), context_builder=FakeContext(),
        )
        result = planner._scene_effect_change_set(
            "MaviTop üzerindeki gereksiz efekti kaldır, parçacık olmasın.",
            {
                "scene_objects": [
                    {"name": "MaviTop", "path": "Gameplay/MaviTop", "components": ["SpriteRenderer"]},
                ],
            },
        )
        self.assertIsNone(result)

    def test_scene_effect_specialist_keeps_shape_and_pulse_independent(self):
        planner = AutonomousChangePlanner(
            config=FakeConfig(), router=FakeRouter([]), context_builder=FakeContext(),
        )
        result = planner._scene_effect_change_set(
            "Kristal nesnesinin üzerinde beş köşeli yıldız biçimli, yanıp sönen bir parlama oluştur.",
            {
                "scene_objects": [
                    {"name": "Kristal", "path": "Gameplay/Kristal", "components": ["SpriteRenderer"]},
                ],
            },
        )
        self.assertEqual(result.operations[0].payload["textureStyle"], "Star")
        self.assertEqual(result.operations[0].payload["animationStyle"], "Pulse")
        self.assertTrue(result.operations[0].payload["loop"])
        self.assertEqual(result.operations[0].payload["maxParticles"], 1)
        self.assertEqual(result.operations[0].payload["startSpeed"], 0.0)

    def test_blinking_request_does_not_force_star_texture(self):
        config = FakeConfig()
        # Installing the LTX workflow must not turn a simple breathing glow
        # into an opaque generated flipbook.
        config.comfyui_vfx_workflow_path = "Tools/ComfyUI/ltx-vfx-i2v-api.json"
        planner = AutonomousChangePlanner(
            config=config, router=FakeRouter([]), context_builder=FakeContext(),
        )
        result = planner._scene_effect_change_set(
            "Kristal nesnesi yıldız gibi sürekli parlayıp sönsün.",
            {
                "scene_objects": [
                    {"name": "Kristal", "path": "Gameplay/Kristal", "components": ["SpriteRenderer"]},
                ],
            },
        )
        self.assertEqual(result.operations[0].kind, "create_effect")
        payload = result.operations[0].payload
        self.assertEqual(payload["animationStyle"], "Pulse")
        self.assertNotIn("textureStyle", payload)
        self.assertEqual(payload["name"], "Kristal AI VFX")

    def test_visual_region_selection_requires_location_when_matches_are_ambiguous(self):
        regions = [(50.0, 50.0, 100.0, 100.0), (800.0, 800.0, 900.0, 900.0)]
        self.assertIsNone(AutonomousChangePlanner._select_visual_region(regions, "referanstaki kristal"))
        self.assertEqual(
            AutonomousChangePlanner._select_visual_region(regions, "sol üstteki kristal"),
            regions[0],
        )

    def test_all_reference_matches_create_one_effect_per_position(self):
        planner = AutonomousChangePlanner(
            config=FakeConfig(), router=FakeRouter([]), context_builder=FakeContext(),
        )
        background = {
            "name": "Background",
            "path": "Background",
            "components": ["SpriteRenderer"],
        }
        planner._locate_visual_scene_target = lambda *args, **kwargs: (
            background,
            [[-2.0, 1.0, 0.0], [2.0, -1.0, 0.0]],
        )
        result = planner._scene_effect_change_set(
            "Referanstaki bütün kristallerin hepsine yıldız efekti ekle.",
            {
                "reference_image_path": "Assets/Reference.png",
                "scene_objects": [background],
            },
        )
        self.assertEqual(len(result.operations), 2)
        self.assertEqual(result.operations[0].payload["position"], [-2.0, 1.0, 0.0])
        self.assertEqual(result.operations[1].payload["position"], [2.0, -1.0, 0.0])

    def test_reference_pulse_uses_the_subject_as_a_glowing_texture(self):
        config = FakeConfig()
        config.comfyui_vfx_workflow_path = "Tools/ComfyUI/ltx-vfx-i2v-api.json"
        planner = AutonomousChangePlanner(
            config=config, router=FakeRouter([]), context_builder=FakeContext(),
        )
        background = {
            "name": "Background", "path": "Background", "components": ["SpriteRenderer"],
        }
        planner._locate_visual_scene_target = lambda *args, **kwargs: (
            background, [[1.0, 2.0, -0.1, 1.4]],
        )
        result = planner._scene_effect_change_set(
            "Referanstaki kristalin tamamı mavi bir ışık kaynağı gibi yanıp sönsün.",
            {
                "reference_image_path": "Assets/Reference.png",
                "scene_objects": [background],
            },
        )
        operation = result.operations[0]
        self.assertEqual(operation.kind, "create_effect")
        self.assertEqual(operation.payload["textureStyle"], "ReferenceGlow")
        self.assertEqual(operation.payload["animationStyle"], "Pulse")
        self.assertEqual(operation.payload["sourceImagePath"], "Assets/Reference.png")
        self.assertEqual(operation.payload["position"], [1.0, 2.0, -0.1])
        self.assertAlmostEqual(operation.payload["startSize"], 1.512)

    def test_animation_clip_with_script_path_is_normalized(self):
        response = json.loads(valid_response())
        response["operations"] = [{
            "id": "clip", "kind": "create_animation_clip", "name": "Glow",
            "assetPath": "Assets/Generated/GlowController.cs",
        }]
        change_set = ChangeSetParser().parse(response)
        self.assertEqual(change_set.operations[0].kind, "create_animation_clip")
        self.assertEqual(change_set.operations[0].payload["assetPath"], "Assets/Generated/GlowController.anim")

    def test_grounding_rejects_replace_text_search_absent_from_real_context(self):
        change_set = ChangeSetParser().parse({
            "protocol": "ai-engineer.change-set/v1", "responseType": "change_set",
            "summary": "Kod değişecek.", "risk": "MEDIUM", "requiresConfirmation": True,
            "operations": [{
                "id": "bad-search", "kind": "replace_text",
                "path": "Assets/Scripts/Test.cs",
                "search": "// TODO does not exist",
                "replacement": "void Run() {}",
            }],
            "validation": {"compile": True, "playMode": False, "checks": []},
        })
        with self.assertRaisesRegex(ProtocolError, "search is not present exactly"):
            AutonomousChangePlanner._validate_project_grounding(
                change_set,
                {
                    "scene_objects": [],
                    "assets": {"scripts": ["Assets/Scripts/Test.cs"]},
                    "relevant_scripts": [{
                        "path": "Assets/Scripts/Test.cs",
                        "content": "public class Test { }",
                    }],
                    "script_api": [],
                },
                "test kodunu değiştir",
            )

    def test_parser_salvages_complete_answer_but_never_partial_actions(self):
        parser = ChangeSetParser()
        truncated_answer = '{"protocol":"ai-engineer.change-set/v1","responseType":"answer","answer":"Tam cevap metni","operations":'
        recovered = parser.salvage_complete_answer(truncated_answer, model="qwen3:test")
        self.assertEqual(recovered.answer, "Tam cevap metni")
        self.assertIsNone(parser.salvage_complete_answer('{"responseType":"change_set","operations":[{', model="qwen3:test"))

    def test_parser_accepts_bounded_hunyuan3d_generation(self):
        parsed = ChangeSetParser().parse({
            "protocol": "ai-engineer.change-set/v1", "responseType": "change_set",
            "summary": "Create a 3D model.", "risk": "MEDIUM", "requiresConfirmation": True,
            "operations": [{
                "id": "mesh", "kind": "generate_3d",
                "sourceImagePath": "Assets/AIEngineerGenerated/Textures/reference.png",
                "outputPath": "Assets/AIEngineerGenerated/Models3D/reference.obj",
                "scenePath": "Assets/AIEngineerGenerated/Scenes/reference_3D.unity",
                "inferenceSteps": 30, "octreeResolution": 256,
            }],
            "validation": {"compile": True, "playMode": False, "checks": []},
        })
        self.assertEqual(parsed.operations[0].kind, "generate_3d")
        self.assertEqual(parsed.operations[0].payload["octreeResolution"], 256)

    def test_explicit_3d_mode_routes_multiple_views_to_standard_hunyuan2mv(self):
        with tempfile.TemporaryDirectory() as directory:
            project = Path(directory)
            front = project / "Assets" / "References" / "front.png"
            left = project / "Assets" / "References" / "left.png"
            front.parent.mkdir(parents=True)
            front.write_bytes(b"front")
            left.write_bytes(b"left")
            router = FakeRouter([])
            planner = AutonomousChangePlanner(
                config=FakeConfig(), router=router, context_builder=FakeContext(),
            )

            result = planner.plan({
                "prompt": "Bu karakteri 3D modele cevir.",
                "projectRoot": str(project),
                "imagePath": "Assets/References/front.png",
                "referenceViews": [
                    "Assets/References/front.png",
                    "Assets/References/left.png",
                    "",
                    "",
                ],
                "assetMode": "3d",
            })

        self.assertEqual(result.model, "local-hunyuan3d-2mv-standard-router")
        self.assertEqual(len(router.calls), 0)
        operation = result.operations[0]
        self.assertEqual(operation.kind, "generate_3d")
        self.assertEqual(operation.payload["sourceFrontImagePath"], "Assets/References/front.png")
        self.assertEqual(operation.payload["sourceLeftImagePath"], "Assets/References/left.png")
        self.assertNotIn("sourceRightImagePath", operation.payload)
        self.assertEqual(operation.payload["octreeResolution"], 380)

    def test_parser_rejects_hunyuan3d_output_outside_generated_folders(self):
        payload = {
            "protocol": "ai-engineer.change-set/v1", "responseType": "change_set",
            "summary": "Create a 3D model.", "risk": "MEDIUM", "requiresConfirmation": True,
            "operations": [{
                "id": "mesh", "kind": "generate_3d",
                "sourceImagePath": "Assets/reference.png",
                "outputPath": "Assets/Models/reference.obj",
                "scenePath": "Assets/Scenes/reference.unity",
            }],
            "validation": {"compile": True, "playMode": False, "checks": []},
        }
        with self.assertRaisesRegex(ProtocolError, "Models3D"):
            ChangeSetParser().parse(payload)

    def test_parser_salvages_only_a_fully_closed_operation_array(self):
        parser = ChangeSetParser()
        response = '{"responseType":"change_set","summary":"Create probe","risk":"LOW","requiresConfirmation":true,"operations":[{"id":"op1","kind":"create_game_object","name":"Probe"}],"validation":{"compile":false,"playMode":false,"checks":[]},"explanation":["truncated'
        recovered = parser.salvage_complete_change_set(response, model="qwen3:test")
        self.assertEqual(recovered.operations[0].kind, "create_game_object")
        self.assertIsNone(parser.salvage_complete_change_set('{"responseType":"change_set","summary":"x","operations":[{"kind":"create_game_object"', model="qwen3:test"))


if __name__ == "__main__":
    unittest.main()

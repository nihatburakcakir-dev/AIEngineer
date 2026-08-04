import unittest

from Source.Core.Knowledge.unity_project_context import UnityProjectContext
from Source.Core.Models.change_protocol import ChangeSetParser, ProtocolError
from Source.Core.Planner.autonomous_change_planner import AutonomousChangePlanner
from Source.Core.VFX.vfx_recipe_composer import VFXRecipeComposer
from Source.Knowledge.document_knowledge import DocumentKnowledge


PREFAB = "Assets/AIEngineerGenerated/Effects/ButtonVFX_e6b2042980c1.prefab"
BUTTON = "Canvas/MenuPanel/Start"
BUTTON_TEXT = "Canvas/MenuPanel/Start/Text (TMP)"


def context():
    return {
        "reference_image_path": "",
        "render_pipeline": "Built-in",
        "assets": {
            "prefabs": [PREFAB],
            "audio": [],
            "scenes": ["Assets/Scenes/SampleScene.unity"],
        },
        "scene_objects": [
            {"name": "Text (TMP)", "path": BUTTON_TEXT, "components": ["TextMeshProUGUI"]},
            {"name": "Start", "path": BUTTON, "components": ["UnityEngine.UI.Button", "Image"]},
        ],
        "script_api": {},
        "relevant_scripts": [],
        "vfx_recipe": {
            "name": "Electric Frost Storm",
            "combinedStyles": ["lightning", "wind", "frost"],
            "excludedStyles": ["smoke", "fire"],
            "color": "#A855F7FF",
            "duration": 2.0,
            "layers": [{
                "effectStyle": "lightning",
                "duration": 2.0,
                "startSpeed": 1.2,
                "startSize": 0.18,
                "maxParticles": 90,
                "shape": "Sphere",
                "textureStyle": "Soft",
            }],
        },
    }


class PromptIntentRegressionTests(unittest.TestCase):
    def setUp(self):
        self.planner = AutonomousChangePlanner()

    def test_real_button_component_wins_over_text_child(self):
        self.assertEqual(self.planner._find_live_button_target(context()), BUTTON)

    def test_large_scene_prioritizes_button(self):
        objects = [
            {"path": f"Decoration/{index}", "components": ["Transform"]}
            for index in range(180)
        ]
        objects.append({"path": BUTTON, "components": ["UnityEngine.UI.Button"]})
        chosen = UnityProjectContext()._prioritize_scene_objects(
            objects,
            "Başlat butonuna basınca efekti çalıştır",
        )
        self.assertEqual(chosen[0]["path"], BUTTON)
        self.assertEqual(len(chosen), UnityProjectContext.MAX_SCENE_OBJECTS)

    def test_existing_prefab_center_placement_never_generates(self):
        prompts = (
            "ButtonVFX_e6b2042980c1 efektini referans görselimin tam ortasına ekle",
            "ButtonVFX_e6b2042980c1 prefabını ekranın ortasına yerleştir",
            "Place ButtonVFX_e6b2042980c1 at the screen center",
        )
        for prompt in prompts:
            with self.subTest(prompt=prompt):
                result = self.planner._existing_prefab_placement_change_set(prompt, context())
                self.assertIsNotNone(result)
                self.assertEqual([item.kind for item in result.operations], ["instantiate_prefab"])
                self.assertEqual(result.operations[0].payload["targetRegion"], "screen_center")

    def test_existing_prefab_button_fix_never_regenerates(self):
        prompts = (
            "ButtonVFX_e6b2042980c1 Start butonuna basınca çalışsın",
            "ButtonVFX_e6b2042980c1 efekti butona tıklayınca başlamıyor, düzelt",
            "Start button click should play ButtonVFX_e6b2042980c1 once",
        )
        for prompt in prompts:
            with self.subTest(prompt=prompt):
                result = self.planner._existing_prefab_button_trigger_change_set(prompt, context())
                self.assertIsNotNone(result)
                self.assertEqual(
                    [item.kind for item in result.operations],
                    ["write_text", "add_component", "set_property"],
                )
                self.assertNotIn("generate_vfx", [item.kind for item in result.operations])
                self.assertEqual(result.operations[1].payload["targetPath"], BUTTON)
                self.assertEqual(result.operations[2].payload["objectPath"], PREFAB)

    def test_new_button_vfx_compiles_to_four_operations(self):
        prompt = (
            "Başlat butonuna basıldığında ekranın ortasında tek seferlik, mor "
            "elektriklerle çevrili buz kasırgası oluştur. Önce enerji çekirdeği "
            "belirsin, sonra buz parçaları yayılsın. Duman veya ateş ekleme."
        )
        result = self.planner._button_triggered_recipe_change_set(prompt, context())
        self.assertIsNotNone(result)
        self.assertEqual(
            [item.kind for item in result.operations],
            ["create_effect", "write_text", "add_component", "set_property"],
        )
        effect = result.operations[0].payload
        self.assertEqual(effect["systems"], ["lightning", "wind", "frost"])
        self.assertFalse(effect["loop"])
        self.assertFalse(effect["playOnAwake"])

    def test_button_word_inside_prefab_name_is_not_click_intent(self):
        prompt = "ButtonVFX_e6b2042980c1 efektini referansın tam ortasına ekle"
        result = self.planner._existing_prefab_button_trigger_change_set(prompt, context())
        self.assertIsNone(result)

    def test_vfx_intent_does_not_capture_ice_themed_ui(self):
        self.assertFalse(self.planner._is_vfx_intent("buz temali ana menu olustur"))
        self.assertFalse(self.planner._is_vfx_intent("buz oyunu icin mobil uygulama arayuzu yap"))
        self.assertTrue(self.planner._is_vfx_intent("mor elektriklerle cevrili buz kasirgasi olustur"))
        self.assertTrue(self.planner._is_vfx_intent("kristale yanip sonen mavi parlama efekti ekle"))

    def test_surekli_glow_is_not_misread_as_water(self):
        result = self.planner._scene_effect_change_set(
            "MaviTop nesnesinin üzerinde sürekli yumuşak mavi parlama efekti oluştur",
            {
                **context(),
                "scene_objects": [
                    {"name": "MaviTop", "path": "MaviTop", "components": ["SpriteRenderer"]},
                ],
            },
        )
        self.assertIsNotNone(result)
        self.assertEqual([item.kind for item in result.operations], ["create_effect"])
        self.assertEqual(result.operations[0].payload["effectStyle"], "Glow")
        self.assertTrue(result.operations[0].payload["loop"])

    def test_negated_effect_creation_routes_to_safe_removal(self):
        safe_context = {
            **context(),
            "scene_objects": [
                {"name": "MaviTop", "path": "MaviTop", "components": ["SpriteRenderer"]},
            ],
        }
        result = self.planner._effect_removal_change_set(
            "MaviTop üzerindeki parçacık efektini kaldır; yeni efekt oluşturma",
            safe_context,
        )
        self.assertIsNotNone(result)
        self.assertEqual(result.responseType, "answer")
        self.assertEqual(result.model, "deterministic-effect-removal")
        self.assertEqual(result.operations, [])

    def test_effect_removal_disables_only_particle_children(self):
        safe_context = {
            **context(),
            "scene_objects": [
                {"name": "MaviTop", "path": "MaviTop", "components": ["SpriteRenderer"]},
                {
                    "name": "Glow",
                    "path": "MaviTop/Glow",
                    "components": ["Transform", "UnityEngine.ParticleSystem"],
                },
                {
                    "name": "Collider",
                    "path": "MaviTop/Collider",
                    "components": ["CircleCollider2D"],
                },
            ],
        }
        result = self.planner._effect_removal_change_set(
            "MaviTop üzerindeki parçacık efektini kaldır",
            safe_context,
        )
        self.assertEqual([item.kind for item in result.operations], ["set_game_object_active"])
        self.assertEqual(result.operations[0].payload["targetPath"], "MaviTop/Glow")

    def test_named_scene_object_removal_never_deletes_scene_asset(self):
        safe_context = {
            **context(),
            "scene_objects": [
                {
                    "name": "AI Feature - Ball Pop Lightning",
                    "path": "AI Feature - Ball Pop Lightning",
                    "components": ["BallPopLightningObserver"],
                },
            ],
        }
        result = self.planner._scene_object_removal_change_set(
            "Sahnedeki AI Feature - Ball Pop Lightning nesnesini kaldır",
            safe_context,
        )
        self.assertEqual(result.model, "deterministic-scene-object-removal")
        self.assertEqual([item.kind for item in result.operations], ["set_game_object_active"])
        self.assertEqual(
            result.operations[0].payload["targetPath"],
            "AI Feature - Ball Pop Lightning",
        )

    def test_mobile_screen_fit_uses_existing_canvas_scaler_without_model(self):
        mobile_context = {
            **context(),
            "target_orientation": "landscape",
            "scene_objects": [
                {
                    "name": "Canvas",
                    "path": "Canvas",
                    "components": ["Canvas", "CanvasScaler", "GraphicRaycaster"],
                },
            ],
        }
        result = self.planner._responsive_mobile_canvas_change_set(
            "Mevcut sahneyi tüm mobil telefon ekranlarında taşmadan ekranı kaplayacak şekilde ayarla",
            mobile_context,
        )
        self.assertEqual(result.model, "deterministic-responsive-canvas")
        self.assertEqual(len(result.operations), 4)
        self.assertTrue(all(item.kind == "set_property" for item in result.operations))
        values = {
            item.payload["property"]: item.payload["value"]
            for item in result.operations
        }
        self.assertEqual(values["uiScaleMode"], "ScaleWithScreenSize")
        self.assertEqual(values["referenceResolution"], "1920,1080")
        self.assertEqual(values["screenMatchMode"], "MatchWidthOrHeight")
        self.assertEqual(values["matchWidthOrHeight"], "0.5")

    def test_score_and_hearts_fit_uses_real_rect_transform_targets(self):
        hud_context = {
            **context(),
            "scene_objects": [
                {"name": "Canvas", "path": "ScoreManager/Canvas", "components": ["RectTransform", "Canvas", "CanvasScaler"]},
                {"name": "ScoreManager", "path": "ScoreManager", "components": ["Transform", "ScoreManager"]},
                {"name": "Skor", "path": "ScoreManager/Canvas/Skor", "components": ["RectTransform", "TextMeshProUGUI"]},
                {"name": "HealthManager", "path": "HealthManager", "components": ["RectTransform", "Canvas", "CanvasScaler", "HealthManager"]},
                {"name": "can1", "path": "HealthManager/can1", "components": ["RectTransform", "Image"]},
                {"name": "can2", "path": "HealthManager/can2", "components": ["RectTransform", "Image"]},
            ],
        }
        result = self.planner._hud_screen_fit_change_set(
            "score yazısı ve kalp can göstergeleri ekranı sığmıyor onları sığdır",
            hud_context,
        )
        self.assertEqual(result.model, "deterministic-hud-layout")
        targets = {operation.payload.get("targetPath") for operation in result.operations}
        self.assertIn("ScoreManager/Canvas/Skor", targets)
        self.assertIn("HealthManager/can1", targets)
        self.assertIn("HealthManager/can2", targets)
        self.assertFalse(any(
            operation.payload.get("targetPath") == "HealthManager"
            and operation.payload.get("component") == "RectTransform"
            for operation in result.operations
        ))
        self.assertNotIn("Canvas/RectTransform", targets)
        self.assertTrue(all(
            operation.payload.get("component") in {"CanvasScaler", "RectTransform"}
            for operation in result.operations
        ))

    def test_component_suffix_is_not_treated_as_scene_object_path(self):
        raw = '{"operations":[{"id":"op1","kind":"set_property","targetPath":"Canvas/RectTransform","property":"anchorMax","valueType":"vector2","value":"1,1"}]}'
        normalized = self.planner._normalize_scene_operation_aliases(
            raw,
            {"scene_objects": [{"name": "Canvas", "path": "Canvas", "components": ["Canvas", "RectTransform"]}], "assets": {}},
        )
        operation = __import__("json").loads(normalized)["operations"][0]
        self.assertEqual(operation["targetPath"], "Canvas")
        self.assertEqual(operation["component"], "RectTransform")

    def test_button_visual_layout_never_routes_to_image_generation(self):
        result = self.planner._button_visual_layout_change_set(
            "scene ekranındaki buton tasarımını daha güzel hale getir ve biraz yukarı kaydır",
            context(),
        )
        self.assertIsNotNone(result)
        self.assertEqual(result.model, "deterministic-button-layout")
        self.assertNotIn("generate_image", [operation.kind for operation in result.operations])
        self.assertTrue(all(operation.payload.get("targetPath") == BUTTON for operation in result.operations))
        self.assertIn("anchoredPosition", [operation.payload.get("property") for operation in result.operations])

    def test_full_menu_request_is_not_collapsed_to_one_button(self):
        prompt = "Türk mitolojisine uygun arayüz tasarımı yap; Oyna, Ayarlar, Türkçe İngilizce dil desteği, ses ve görsel kalite ayarları olsun; benzer buton tasarımları ver."
        prompt += " Referans temasini kurt mitolojisine cevir, resmi yeniden uret; butonlari referanstan al ama aynisini yapma."
        self.assertIsNone(self.planner._button_visual_layout_change_set(prompt, context()))
        full_context = {**context(), "reference_image_path": "Assets/Reference.png", "active_scene": "Assets/Scenes/SampleScene.unity"}
        result = self.planner._full_interface_change_set(prompt, full_context)
        self.assertEqual(result.model, "deterministic-complete-ui")
        self.assertEqual([operation.kind for operation in result.operations], ["generate_image", "create_ui_screen"])
        background = result.operations[0].payload
        operation = result.operations[1].payload
        self.assertEqual(background["sourceImagePath"], "Assets/Reference.png")
        self.assertIn("do not copy pixels", background["prompt"])
        self.assertEqual(operation["sourceImagePath"], background["outputPath"])
        self.assertEqual(operation["buttonImagePath"], "")
        self.assertEqual(operation["buttonStyle"], "gokturk_runic_plaque")
        self.assertEqual(operation["secondaryButtonLabel"], "AYARLAR")
        self.assertEqual(operation["tertiaryButtonLabel"], "KAPAT")
        self.assertEqual(operation["buttonLabel"], "BAŞLA")
        self.assertTrue(operation["minimalOverlay"])
        self.assertTrue(operation["isolateGameplayUi"])
        self.assertFalse(operation["pulseAccent"])
        self.assertEqual(operation["gameplayScenePath"], "Assets/Scenes/SampleScene.unity")
        self.assertIn("Remove every existing HUD element", background["prompt"])
        self.assertIn("plaque containing GOKTURK", background["prompt"])
        self.assertEqual(len(operation["settingsOptions"]), 3)

    def test_generated_menu_revision_keeps_real_gameplay_scene(self):
        prompt = "Mevcut ana menu arayuzunu yeniden tasarim yap; temiz arka plan ve gercek butonlar olustur."
        full_context = {
            **context(),
            "reference_image_path": "Assets/MenuScreenshot.png",
            "active_scene": "Assets/AIEngineerGenerated/Scenes/TurkMitolojisiAnaMenu.unity",
            "assets": {
                **context()["assets"],
                "scenes": [
                    "Assets/AIEngineerGenerated/Scenes/TurkMitolojisiAnaMenu.unity",
                    "Assets/Scenes/SampleScene.unity",
                ],
                "audio": ["Assets/Casual Game Sounds U6/CasualGameSounds/DM-CGS-20.wav"],
            },
        }
        result = self.planner._full_interface_change_set(prompt, full_context)
        ui = result.operations[-1].payload
        self.assertEqual(ui["gameplayScenePath"], "Assets/Scenes/SampleScene.unity")
        self.assertEqual(ui["buttonClickAudioPath"], "Assets/Casual Game Sounds U6/CasualGameSounds/DM-CGS-20.wav")
        self.assertEqual(ui["legacyStartButtonPath"], BUTTON)
        self.assertNotEqual(ui["gameplayScenePath"], ui["scenePath"])

    def test_focused_button_restyle_does_not_rebuild_menu(self):
        prompt = (
            "Arka plani degistirmeden mevcut menudeki tum dugmeleri Gokturk oyma "
            "metal levha stilinde yap. Yazilar ayri Unity metni kalsin."
        )
        existing = {
            **context(),
            "scene_objects": [
                {"name": "Canvas", "path": "Canvas", "components": ["Canvas", "RectTransform"]},
                {"name": "Start", "path": BUTTON, "components": ["UnityEngine.UI.Button", "Image"]},
            ],
        }
        self.assertIsNone(self.planner._full_interface_change_set(prompt, existing))
        result = self.planner._generated_ui_button_restyle_change_set(prompt, existing)
        self.assertIsNotNone(result)
        self.assertEqual(result.model, "deterministic-ui-style-specialist")
        self.assertEqual([operation.kind for operation in result.operations], ["restyle_ui_buttons"])

    def test_all_visual_matches_create_one_pulse_per_region(self):
        backdrop = {
            "name": "Background",
            "path": "Canvas/Background",
            "components": ["RectTransform", "Image"],
            "spriteAssetPath": "Assets/Background.png",
        }
        visual_context = {
            **context(),
            "reference_image_path": "Assets/CrystalReference.png",
            "scene_objects": [backdrop, *context()["scene_objects"]],
        }
        original = self.planner._locate_visual_scene_target
        self.planner._locate_visual_scene_target = lambda *args, **kwargs: (
            backdrop,
            [[-3.0, 1.0, 0.0, 0.8], [0.0, 0.5, 0.0, 0.8], [3.0, -1.0, 0.0, 0.8]],
        )
        try:
            result = self.planner._scene_effect_change_set(
                "Arka plandaki tum mavi kristaller parlayip sonsun. MaviTop nesnesine uygulama.",
                visual_context,
            )
        finally:
            self.planner._locate_visual_scene_target = original
        self.assertEqual(len(result.operations), 3)
        self.assertTrue(all(operation.kind == "create_effect" for operation in result.operations))
        self.assertTrue(all(operation.payload["targetPath"] == "Canvas/Background" for operation in result.operations))
        self.assertTrue(all(operation.payload["animationStyle"] == "Pulse" for operation in result.operations))
        self.assertTrue(all(operation.payload["textureStyle"] == "ReferenceGlow" for operation in result.operations))

    def test_complete_menu_redesign_phrase_does_not_fall_back_to_button_restyle(self):
        prompt = (
            "Mevcut ana menuyu eksiksiz yeniden tasarla. Referanstaki kurt ve manzarayi koru; "
            "eski HUD, skor, can, siyah START ve GOKTURK yazili levhayi arka plandan temizle. "
            "BASLA, AYARLAR ve KAPAT gercek Unity butonlari olsun."
        )
        full_context = {
            **context(),
            "reference_image_path": "Assets/MenuScreenshot.png",
            "active_scene": "Assets/AIEngineerGenerated/Scenes/TurkMitolojisiAnaMenu.unity",
        }
        result = self.planner._full_interface_change_set(prompt, full_context)
        self.assertIsNotNone(result)
        self.assertEqual(result.model, "deterministic-complete-ui")
        self.assertEqual([operation.kind for operation in result.operations], ["generate_image", "create_ui_screen"])

    def test_gokturk_title_plaque_request_uses_scalable_unity_button(self):
        prompt = (
            "Turk mitolojisine uygun ana menu olustur, arka plani yeniden uret; "
            "butonlar arka plandaki GOKTURK yazisinin oyma metal levhasi gibi olsun "
            "ama aynisi olmasin."
        )
        full_context = {
            **context(),
            "reference_image_path": "Assets/Reference.png",
            "active_scene": "Assets/Scenes/SampleScene.unity",
        }
        result = self.planner._full_interface_change_set(prompt, full_context)
        self.assertIsNotNone(result)
        self.assertEqual([operation.kind for operation in result.operations], ["generate_image", "create_ui_screen"])
        ui = result.operations[-1].payload
        self.assertEqual(ui["buttonStyle"], "gokturk_runic_plaque")
        self.assertEqual(ui["buttonImagePath"], "")

    def test_existing_generated_menu_restyles_every_button_without_regenerating_art(self):
        existing = {
            **context(),
            "scene_objects": [
                {
                    "name": "TurkMitolojisiAnaMenu",
                    "path": "TurkMitolojisiAnaMenu",
                    "components": ["Canvas", "RectTransform"],
                },
                {
                    "name": "Primary Action - OYNA",
                    "path": "TurkMitolojisiAnaMenu/Safe Area/Game Brief Card/Primary Action - OYNA",
                    "components": ["UnityEngine.UI.Button", "RawImage"],
                },
            ],
        }
        result = self.planner._generated_ui_button_restyle_change_set(
            "Butonlari arka plandaki GOKTURK yazisindaki oyma metal levha gibi yap.",
            existing,
        )
        self.assertIsNotNone(result)
        self.assertEqual(result.model, "deterministic-ui-style-specialist")
        self.assertEqual([operation.kind for operation in result.operations], ["restyle_ui_buttons"])
        operation = result.operations[0].payload
        self.assertEqual(operation["targetPath"], "TurkMitolojisiAnaMenu")
        self.assertEqual(operation["buttonStyle"], "gokturk_runic_plaque")

    def test_generated_scene_name_routes_restyle_when_canvas_snapshot_is_truncated(self):
        truncated = {
            **context(),
            "active_scene": "Assets/AIEngineerGenerated/Scenes/TurkMitolojisiAnaMenu.unity",
            "scene_objects": [],
        }
        result = self.planner._generated_ui_button_restyle_change_set(
            "Mevcut menudeki tum butonlari arka plandaki GOKTURK yazisinin oyma metal levhasi gibi stillendir.",
            truncated,
        )
        self.assertIsNotNone(result)
        self.assertEqual(result.operations[0].kind, "restyle_ui_buttons")
        self.assertEqual(result.operations[0].payload["targetPath"], "TurkMitolojisiAnaMenu")

    def test_vfx_recipe_preserves_negations_and_color(self):
        recipe = VFXRecipeComposer.compose(
            "Mor elektrikli buz kasırgası oluştur; duman veya ateş ekleme.",
            "Built-in",
            [],
        )
        self.assertIn("smoke", recipe["excludedStyles"])
        self.assertIn("fire", recipe["excludedStyles"])
        self.assertEqual(recipe["color"], "#A855F7FF")

    def test_vfx_drift_blocks_ui_and_missing_effect(self):
        operations = [{"kind": "create_ui_screen"} for _ in range(20)]
        with self.assertRaisesRegex(ProtocolError, "Focused VFX intent drift"):
            self.planner._enforce_vfx_intent_isolation(
                operations,
                context(),
                "Mor elektrikli buz kasırgası efekti oluştur",
                [],
            )

    def test_ui_theme_drops_unrequested_vfx_and_3d(self):
        warnings = []
        operations = self.planner._enforce_ui_intent_isolation(
            [
                {"kind": "generate_vfx"},
                {"kind": "create_ui_screen"},
                {"kind": "generate_3d"},
            ],
            "Buz temalı mobil ana menü oluştur; Başlat ve Ayarlar butonları olsun",
            warnings,
        )
        self.assertEqual([item["kind"] for item in operations], ["create_ui_screen"])
        self.assertTrue(warnings)

    def test_ui_explicit_effect_is_preserved(self):
        operations = self.planner._enforce_ui_intent_isolation(
            [{"kind": "create_ui_screen"}, {"kind": "create_effect"}],
            "Ana menü oluştur ve Başlat butonuna parlama efekti ekle",
            [],
        )
        self.assertEqual(
            [item["kind"] for item in operations],
            ["create_ui_screen", "create_effect"],
        )

    def test_unrequested_audio_is_rejected(self):
        operations = [
            {"kind": "create_effect"},
            {"kind": "assign_audio"},
        ]
        with self.assertRaisesRegex(ProtocolError, "ses işlemi"):
            self.planner._enforce_vfx_intent_isolation(
                operations,
                context(),
                "Mor elektrik efekti oluştur",
                [],
            )

    def test_scene_asset_cannot_be_component_target(self):
        parser = ChangeSetParser()
        payload = {
            "protocol": "ai-engineer.change-set/v1",
            "responseType": "change_set",
            "summary": "invalid",
            "operations": [{
                "id": "bad",
                "kind": "add_component",
                "targetPath": "Assets/Scenes/SampleScene.unity",
                "component": "Example",
            }],
        }
        with self.assertRaises(ProtocolError):
            parser.parse(payload)

    def test_offline_unity_docs_produce_task_operation_guidance(self):
        guidance = DocumentKnowledge().task_guidance(
            "Mevcut Canvas tüm mobil ekranlara taşmadan sığsın ve butona basınca efekt oynasın"
        )
        tasks = {item["task"]: item for item in guidance}
        self.assertIn("responsive_ui", tasks)
        self.assertIn("runtime_button", tasks)
        self.assertIn("set_property", tasks["responsive_ui"]["recommended_operations"])
        self.assertTrue(tasks["responsive_ui"]["documentation_sources"])


if __name__ == "__main__":
    unittest.main()

import json
import unittest

from Source.Core.Planner.semantic_intent_resolver import SemanticIntentResolver


class FakeRouter:
    def __init__(self, response=None, error=None):
        self.response = response
        self.error = error
        self.calls = 0

    def generate(self, *args, **kwargs):
        self.calls += 1
        if self.error:
            raise self.error
        return json.dumps(self.response, ensure_ascii=False)


def semantic(**overrides):
    result = {
        "action": "modify", "domains": ["ui"], "targets": ["Start button"],
        "requestedChanges": ["change colour"], "preserve": ["background"],
        "exclusions": [], "colors": ["blue"], "scope": "only",
        "temporal": "unspecified", "referenceRole": "style",
        "requiresVisibleResult": True, "requiresRuntimeWiring": False,
        "confidence": 0.96, "ambiguities": [],
        "successCriteria": ["button is blue", "background is unchanged"],
    }
    result.update(overrides)
    return result


class SemanticIntentResolverTests(unittest.TestCase):
    def test_local_model_extracts_structured_intent(self):
        router = FakeRouter(semantic())
        result = SemanticIntentResolver(router).resolve(
            "Yalnızca Start butonunu mavi yap, arka planı değiştirme", True, "2d")
        self.assertEqual("local-semantic-model", result.source)
        self.assertEqual(["Start button"], result.targets)
        self.assertIn("background", result.preserve)
        self.assertIn("blue", result.requested_colors)
        self.assertEqual("only", result.scope)

    def test_deterministic_constraints_cannot_be_erased(self):
        router = FakeRouter(semantic(colors=[], exclusions=[], scope="bounded"))
        result = SemanticIntentResolver(router).resolve(
            "Yalnızca mor efekt oluştur; duman veya ateş ekleme", False, "2d")
        self.assertIn("purple", result.requested_colors)
        self.assertTrue({"smoke", "fire"}.issubset(set(result.exclusions)))
        self.assertEqual("only", result.scope)

    def test_local_failure_uses_safe_fallback(self):
        router = FakeRouter(error=RuntimeError("offline"))
        result = SemanticIntentResolver(router).resolve("Butonu mavi yap", False, "2d")
        self.assertEqual("deterministic-fallback", result.source)
        self.assertIn("ui", result.domains)
        self.assertIn("blue", result.requested_colors)
        self.assertTrue(result.ambiguities)

    def test_identical_prompt_is_cached(self):
        router = FakeRouter(semantic())
        resolver = SemanticIntentResolver(router)
        resolver.resolve("Butonu mavi yap", False, "2d")
        resolver.resolve("Butonu mavi yap", False, "2d")
        self.assertEqual(1, router.calls)

    def test_named_target_exclusion_survives_semantic_merge(self):
        router = FakeRouter(semantic(
            action="create", domains=["vfx"], targets=["crystals"],
            preserve=[], scope="all", temporal="loop",
            referenceRole="style_or_target",
        ))
        result = SemanticIntentResolver(router).resolve(
            "Sahnedeki tum kristallere mavi parlama ekle ama MaviTop'a uygulama.",
            True,
            "2d",
        )
        self.assertIn("mavitop", result.preserve)

    def test_compound_reference_edit_preserves_subject_and_excludes_negated_domains(self):
        router = FakeRouter(semantic(
            action="remove",
            domains=["ui", "image2d", "audio", "model3d"],
            requestedChanges=[
                "Arka planı Türk mitolojisine göre yeniden üret",
                "Kurdu koru",
                "Sahte butonları kaldır",
                "Unity butonlarını mavi metal levha stilinde yap",
            ],
            preserve=[],
            exclusions=["audio", "3d"],
            temporal="one_shot",
            referenceRole="style",
        ))
        result = SemanticIntentResolver(router).resolve(
            "Referans görseldeki arka planı Türk mitolojisine göre yeniden üret; "
            "kurdu koru, üzerindeki yazı ve sahte butonları kaldır. Ardından mevcut "
            "Unity butonlarını mavi metal levha stilinde yap, ses veya 3D ekleme.",
            True,
            "2d",
        )
        self.assertEqual("modify", result.action)
        self.assertTrue({"ui", "image2d"}.issubset(set(result.domains)))
        self.assertNotIn("audio", result.domains)
        self.assertNotIn("model3d", result.domains)
        self.assertEqual("unspecified", result.temporal)
        self.assertEqual("edit", result.reference_role)
        self.assertIn("blue", result.requested_colors)
        self.assertTrue(any("koru" in item.casefold() for item in result.preserve))


if __name__ == "__main__":
    unittest.main()

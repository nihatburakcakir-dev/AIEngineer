import unittest

from Source.Core.Planner.intent_contract import IntentContractResolver


class IntentContractMatrixTests(unittest.TestCase):
    CASES = [
        ("Butonları mavi yap", "modify", {"ui"}, {"blue"}),
        ("Yeni Türk mitolojisi ana menüsü oluştur", "create", {"ui"}, set()),
        ("Arka planı yeniden üret", "create", {"image2d"}, set()),
        ("Referans görselde yalnızca gözleri sarı yap", "modify", {"image2d"}, {"yellow"}),
        ("Bu görseli 3D modele çevir", "modify", {"image2d", "model3d"}, set()),
        ("MaviTop üzerinde sürekli mavi parlama efekti oluştur", "create", {"vfx"}, {"blue"}),
        ("Efekti kaldır, yenisini oluşturma", "remove", {"vfx"}, set()),
        ("Başlat düğmesine basıldığında bir kez yıldırım çalsın", "modify", {"vfx"}, set()),
        ("Patlama sesini Assets/Boom.wav dosyasına bağla", "modify", {"vfx", "audio"}, set()),
        ("BallSpawner kodundaki NullReferenceException hatasını düzelt", "repair", {"code", "gameplay"}, set()),
        ("Topların spawn hızını artır", "modify", {"gameplay"}, set()),
        ("Sahnedeki Smoke nesnesini sil", "remove", {"scene"}, set()),
        ("Karakteri rigle ve yürüme animasyonu ekle", "create", {"animation"}, set()),
        ("Mobil ekranlarda Canvas taşmasını düzelt", "repair", {"ui"}, set()),
        ("Bu prefabı sahnenin ortasına yerleştir", "modify", {"scene"}, set()),
        ("Rüzgâr efekti nasıl yapılır?", "query", {"vfx"}, set()),
    ]

    def test_domain_action_and_color_matrix(self):
        for prompt, action, domains, colors in self.CASES:
            with self.subTest(prompt=prompt):
                result = IntentContractResolver.resolve(prompt, "referans" in prompt.casefold())
                self.assertEqual(action, result.action)
                self.assertTrue(domains.issubset(set(result.domains)), result.to_dict())
                self.assertTrue(colors.issubset(set(result.requested_colors)), result.to_dict())

    def test_coordinated_negations_are_preserved(self):
        result = IntentContractResolver.resolve(
            "Mor elektrikli buz kasırgası oluştur. Duman veya ateş ekleme. Ses kullanma.")
        self.assertEqual("create", result.action)
        self.assertTrue({"smoke", "fire", "audio"}.issubset(set(result.exclusions)))
        self.assertIn("purple", result.requested_colors)

    def test_temporal_scope_and_reference_role(self):
        result = IntentContractResolver.resolve(
            "Referans görselde yalnızca gözleri sarı yap ve başka yeri değiştirme", True)
        self.assertEqual("only", result.scope)
        self.assertEqual("edit", result.reference_role)
        result = IntentContractResolver.resolve("Efekt bir kez çalışsın")
        self.assertEqual("one_shot", result.temporal)
        result = IntentContractResolver.resolve("Efekt sürekli yanıp sönsün")
        self.assertEqual("loop", result.temporal)
        result = IntentContractResolver.resolve("Make the crystal glow continuously")
        self.assertEqual("loop", result.temporal)

    def test_negated_generation_does_not_override_removal(self):
        result = IntentContractResolver.resolve(
            "Remove the ParticleSystem from MaviTop and do not generate a replacement."
        )
        self.assertEqual("remove", result.action)

    def test_turkish_neden_is_a_query(self):
        result = IntentContractResolver.resolve(
            "Particle System neden pembe görünüyor, açıklar mısın?"
        )
        self.assertEqual("query", result.action)

    def test_color_and_domain_terms_require_word_boundaries(self):
        result = IntentContractResolver.resolve(
            "Verilen çoklu referansları dokulu bir 3D modele dönüştür."
        )
        self.assertNotIn("red", result.requested_colors)
        self.assertNotIn("ui", result.domains)

        result = IntentContractResolver.resolve(
            "Canvas düzenini farklı telefon oranlarına uyarla."
        )
        self.assertNotIn("yellow", result.requested_colors)

    def test_named_object_exclusions_become_preserve_constraints(self):
        result = IntentContractResolver.resolve(
            "Kristallere mavi parlama ekle ama MaviTop'a uygulama."
        )
        self.assertIn("mavitop", result.preserve)

        result = IntentContractResolver.resolve(
            "Add a blue glow to every crystal, but do not modify MaviTop."
        )
        self.assertIn("mavitop", result.preserve)


if __name__ == "__main__":
    unittest.main()

import unittest

from Source.Core.Knowledge.unity_project_context import UnityProjectContext
from Source.Core.Planner.intent_contract import IntentContractResolver


class ResponseLanguageTests(unittest.TestCase):
    def test_turkish_prompt_uses_turkish(self):
        prompt = "Sahnedeki bütün mavi kristallere parlama efekti ekle ama MaviTop'a dokunma."
        self.assertEqual(UnityProjectContext.detect_response_language(prompt, "English"), "Turkish")

    def test_english_prompt_uses_english_despite_turkish_editor(self):
        prompt = "Add a blue glow to every crystal in the scene, but do not modify MaviTop."
        self.assertEqual(UnityProjectContext.detect_response_language(prompt, "Turkish"), "English")

    def test_explicit_language_instruction_wins(self):
        self.assertEqual(
            UnityProjectContext.detect_response_language("Fix the Canvas and answer in English.", "Turkish"),
            "English",
        )

    def test_same_intent_may_be_expressed_in_both_languages(self):
        tr_prompt = "Başlat butonunu mavi yap; arka planı değiştirme."
        en_prompt = "Make the Start button blue; do not change the background."
        self.assertEqual(
            (UnityProjectContext.detect_response_language(tr_prompt), UnityProjectContext.detect_response_language(en_prompt)),
            ("Turkish", "English"),
        )
        tr_intent = IntentContractResolver.resolve(tr_prompt).to_dict()
        en_intent = IntentContractResolver.resolve(en_prompt).to_dict()
        for field in ("action", "requested_colors", "exclusions", "scope", "temporal"):
            self.assertEqual(tr_intent[field], en_intent[field], field)


if __name__ == "__main__":
    unittest.main()

import json
from pathlib import Path
import unittest


DATASET_ROOT = Path(__file__).resolve().parents[1] / "Data" / "IntentTraining" / "sft"


class BilingualIntentDatasetTests(unittest.TestCase):
    EXPECTED_CORE = {
        "ui_recolour_only": ("modify", ["ui"], "bounded", "unspecified", False),
        "reference_background_redesign": ("modify", ["image2d"], "bounded", "unspecified", False),
        "looping_crystal_glow": ("create", ["scene", "vfx"], "all", "loop", False),
        "button_one_shot_vfx": ("create", ["ui", "vfx"], "bounded", "one_shot", True),
        "remove_existing_effect": ("remove", ["vfx"], "bounded", "unspecified", False),
        "code_null_repair": ("repair", ["code"], "bounded", "unspecified", False),
        "gameplay_parameter_change": ("modify", ["gameplay"], "bounded", "unspecified", True),
        "mobile_canvas_fit": ("repair", ["ui"], "all", "unspecified", False),
        "prefab_placement": ("create", ["scene", "vfx"], "bounded", "unspecified", False),
        "reference_to_3d": ("create", ["image2d", "model3d", "scene"], "bounded", "unspecified", False),
        "audio_assignment": ("modify", ["audio", "vfx"], "bounded", "one_shot", True),
    }

    def test_each_split_group_has_both_languages_and_one_semantic_label(self):
        for split in ("train", "validation", "test"):
            path = DATASET_ROOT / f"gold_{split}.jsonl"
            rows = [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line]
            groups = {}
            for row in rows:
                groups.setdefault(row["metadata"]["split_group"], []).append(row)

            for group_name, group_rows in groups.items():
                with self.subTest(split=split, group=group_name):
                    languages = {row["metadata"]["language"] for row in group_rows}
                    labels = {row["messages"][2]["content"] for row in group_rows}
                    self.assertEqual({"Turkish", "English"}, languages)
                    self.assertEqual(1, len(labels))

    def test_split_groups_do_not_leak(self):
        split_groups = {}
        for split in ("train", "validation", "test"):
            path = DATASET_ROOT / f"gold_{split}.jsonl"
            rows = [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line]
            split_groups[split] = {row["metadata"]["split_group"] for row in rows}

        self.assertFalse(split_groups["train"] & split_groups["validation"])
        self.assertFalse(split_groups["train"] & split_groups["test"])
        self.assertFalse(split_groups["validation"] & split_groups["test"])

    def test_scenario_core_labels_are_stable(self):
        for split in ("train", "validation", "test"):
            path = DATASET_ROOT / f"gold_{split}.jsonl"
            rows = [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line]
            for row in rows:
                scenario = row["metadata"]["scenario_id"]
                if scenario not in self.EXPECTED_CORE:
                    continue
                action, domains, scope, temporal, wiring = self.EXPECTED_CORE[scenario]
                contract = json.loads(row["messages"][2]["content"])
                with self.subTest(split=split, scenario=scenario, language=row["metadata"]["language"]):
                    self.assertEqual(action, contract["action"])
                    self.assertEqual(domains, contract["domains"])
                    self.assertEqual(scope, contract["scope"])
                    self.assertEqual(temporal, contract["temporal"])
                    self.assertEqual(wiring, contract["requiresRuntimeWiring"])

    def test_reviewed_labels_do_not_contain_known_heuristic_false_positives(self):
        for split in ("train", "validation", "test"):
            path = DATASET_ROOT / f"gold_{split}.jsonl"
            rows = [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line]
            for row in rows:
                contract = json.loads(row["messages"][2]["content"])
                scenario = row["metadata"]["scenario_id"]
                with self.subTest(split=split, scenario=scenario):
                    if scenario == "reference_to_3d":
                        self.assertEqual([], contract["colors"])
                    if scenario == "mobile_canvas_fit":
                        self.assertNotIn("yellow", contract["colors"])
                    if scenario == "button_one_shot_vfx":
                        self.assertNotIn("vfx", contract["exclusions"])
                    if scenario == "audio_assignment":
                        self.assertNotIn("audio", contract["exclusions"])


if __name__ == "__main__":
    unittest.main()

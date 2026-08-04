import tempfile
import unittest
from pathlib import Path

from PIL import Image, ImageDraw

from Source.Core.Vision.visual_change_validator import VisualChangeValidator


class VisualChangeValidatorTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)
        self.validator = VisualChangeValidator()

    def tearDown(self):
        self.temp.cleanup()

    def save(self, name, image):
        path = self.root / name
        image.save(path)
        return path

    def test_visible_request_rejects_identical_frames(self):
        frame = Image.new("RGB", (320, 180), "#222222")
        result = self.validator.validate(
            "Butonu mavi yap", self.save("before.png", frame), self.save("after.png", frame))
        self.assertFalse(result.passed)
        self.assertTrue(result.conclusive)

    def test_small_blue_button_change_passes(self):
        before = Image.new("RGB", (320, 180), "#222222")
        after = before.copy()
        ImageDraw.Draw(after).rectangle((130, 75, 190, 105), fill="#1678d4")
        result = self.validator.validate(
            "Butonu mavi yap", self.save("before.png", before), self.save("after.png", after))
        self.assertTrue(result.passed)
        self.assertTrue(result.conclusive)

    def test_new_magenta_material_error_fails(self):
        before = Image.new("RGB", (320, 180), "#222222")
        after = before.copy()
        ImageDraw.Draw(after).rectangle((80, 40, 240, 140), fill="#ff00ff")
        result = self.validator.validate(
            "Efekti ekle", self.save("before.png", before), self.save("after.png", after))
        self.assertFalse(result.passed)
        self.assertIn("magenta", result.summary.lower())

    def test_code_only_identical_frame_is_inconclusive_success(self):
        frame = Image.new("RGB", (320, 180), "#222222")
        result = self.validator.validate(
            "NullReferenceException hatasını düzelt",
            self.save("before.png", frame), self.save("after.png", frame),
            [{"kind": "replace_text"}],
        )
        self.assertTrue(result.passed)
        self.assertFalse(result.conclusive)


if __name__ == "__main__":
    unittest.main()

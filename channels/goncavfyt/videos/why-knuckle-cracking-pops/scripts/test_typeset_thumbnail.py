import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parent))
import typeset_thumbnail as T


class ThumbnailTypesetting(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name).resolve()
        (self.root / "manifest").mkdir()
        (self.root / "candidates/T001").mkdir(parents=True)
        self.background = self.root / "candidates/T001/T001-v02.jpg"
        Image.new("RGB", (768, 1376), (245, 238, 221)).save(self.background)
        (self.root / "manifest/video.json").write_text(json.dumps({
            "thumbnails": [{"id": "T001", "title_text": "Why Your Voice Sounds Different"}]
        }), encoding="utf-8")
        self.font = Path(r"C:\Windows\Fonts\ariblk.ttf")

    def test_typesets_exact_manifest_title_to_portrait_rgb_without_overwrite(self):
        output = self.root / "thumbnails/T001.png"
        with patch.object(T, "WORKSPACE", self.root), patch.object(T, "FONT_PATHS", [self.font]):
            result = T.typeset("T001", self.background, output)
        self.assertEqual(result["title"], "Why Your Voice Sounds Different")
        with Image.open(output) as image:
            self.assertEqual((image.size, image.mode), ((1080, 1920), "RGB"))
        original = output.read_bytes()
        with patch.object(T, "WORKSPACE", self.root), patch.object(T, "FONT_PATHS", [self.font]):
            with self.assertRaises(FileExistsError):
                T.typeset("T001", self.background, output)
        self.assertEqual(output.read_bytes(), original)

    def test_brain_freeze_title_panel_fits_the_center_crop_windows(self):
        (self.root / "manifest/video.json").write_text(json.dumps({
            "thumbnails": [{"id": "T001", "title_text": "WHY BRAIN FREEZE?"}]
        }), encoding="utf-8")
        output = self.root / "thumbnails/T001-crop-aware.png"
        with patch.object(T, "WORKSPACE", self.root), patch.object(T, "FONT_PATHS", [self.font]):
            result = T.typeset("T001", self.background, output)

        top, bottom = result["title_bounds"][1], result["title_bounds"][3]
        crop_windows = {"9:16": (0, 1920), "2:3": (150, 1770),
                        "3:4": (240, 1680), "1:1": (420, 1500)}
        for ratio, (crop_top, crop_bottom) in crop_windows.items():
            with self.subTest(ratio=ratio):
                self.assertGreaterEqual(top, crop_top)
                self.assertLessEqual(bottom, crop_bottom)
        with Image.open(output) as image:
            self.assertEqual((image.size, image.mode), ((1080, 1920), "RGB"))

    def test_rejects_inputs_and_outputs_outside_video_workspace(self):
        outside = self.root.parent / "outside.jpg"
        Image.new("RGB", (768, 1376)).save(outside)
        self.addCleanup(lambda: outside.unlink(missing_ok=True))
        output = self.root / "thumbnails/T001.png"
        with patch.object(T, "WORKSPACE", self.root), patch.object(T, "FONT_PATHS", [self.font]):
            with self.assertRaises(ValueError):
                T.typeset("T001", outside, output)
            with self.assertRaises(ValueError):
                T.typeset("T001", self.background, self.root.parent / "outside.png")

    def test_rejects_missing_background_and_unlisted_title(self):
        missing = self.root / "candidates/T001/missing.jpg"
        output = self.root / "thumbnails/T001.png"
        with patch.object(T, "WORKSPACE", self.root), patch.object(T, "FONT_PATHS", [self.font]):
            with self.assertRaises(FileNotFoundError):
                T.typeset("T001", missing, output)
            with self.assertRaises(ValueError):
                T.typeset("T999", self.background, output)

    def test_title_lines_keep_inset_inside_phone_safe_panel(self):
        with patch.object(T, "FONT_PATHS", [self.font]):
            font, lines = T.fit_title("Why Your Voice Sounds Different")
        safe_width = T.WIDTH - 2 * (T.MARGIN + 28)
        self.assertTrue(all(font.getlength(line) <= safe_width for line in lines))

    def test_title_split_keeps_ice_cream_together(self):
        with patch.object(T, "FONT_PATHS", [self.font]):
            _, lines = T.fit_title("ICE CREAM PAIN")
        self.assertEqual(lines, ["ICE CREAM", "PAIN"])

    def test_T002_title_panel_uses_lower_third_safe_space(self):
        (self.root / "manifest/video.json").write_text(json.dumps({
            "thumbnails": [
                {"id": "T001", "title_text": "WHY BRAIN FREEZE?"},
                {"id": "T002", "title_text": "ICE CREAM PAIN"},
            ]
        }), encoding="utf-8")
        output = self.root / "thumbnails/T002.png"
        with patch.object(T, "WORKSPACE", self.root), patch.object(T, "FONT_PATHS", [self.font]):
            T.typeset("T002", self.background, output)
            font, lines = T.fit_title("ICE CREAM PAIN")
        line_height = max(font.getbbox(line)[3] - font.getbbox(line)[1] for line in lines)
        box_height = line_height * len(lines) + 10 * (len(lines) - 1) + 44
        expected_top = T.HEIGHT - T.MARGIN - box_height
        with Image.open(output) as image:
            self.assertEqual(image.getpixel((T.WIDTH // 2, expected_top)), (104, 91, 69))


if __name__ == "__main__":
    unittest.main()

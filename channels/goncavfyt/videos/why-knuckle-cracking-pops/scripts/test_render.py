import json
import hashlib
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parent))
import render as R


class ConcatDuration(unittest.TestCase):
    def test_concat_duration_matches_the_six_timed_frames(self):
        frames = [
            {"id": "F001", "start": 0.066, "end": 9.546},
            {"id": "F002", "start": 9.546, "end": 21.966},
            {"id": "F003", "start": 21.966, "end": 30.046},
            {"id": "F004", "start": 30.046, "end": 34.226},
            {"id": "F005", "start": 34.226, "end": 37.946},
            {"id": "F006", "start": 37.946, "end": 48.588},
        ]

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            paths = []
            for i, frame in enumerate(frames):
                path = root / f"{frame['id']}.png"
                Image.new("RGB", (2, 2), (i * 30, 0, 0)).save(path)
                paths.append(path)
            concat = root / "frames.txt"
            R.build_concat(paths, {"frames": frames}, concat)

            probe = subprocess.run(
                [R.find_ffprobe(), "-v", "error", "-f", "concat", "-safe", "0",
                 "-i", str(concat), "-show_packets", "-show_entries",
                 "format=duration:packet=pts_time,duration_time", "-of", "json"],
                check=True, capture_output=True, text=True,
            )

        info = json.loads(probe.stdout)
        duration = info.get("format", {}).get("duration")
        if duration in (None, "N/A"):
            duration = max(float(p["pts_time"]) + float(p["duration_time"])
                           for p in info["packets"])
        self.assertLessEqual(abs(float(duration) - 48.588), 0.1)


class ImageCompatibility(unittest.TestCase):
    def test_concat_images_require_identical_dimensions_and_pixel_mode(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            first, second = root / "F001.png", root / "F002.png"
            Image.new("RGB", (768, 1376)).save(first)
            for mode, size in (("RGB", (720, 1280)), ("RGBA", (768, 1376))):
                with self.subTest(mode=mode, size=size):
                    Image.new(mode, size).save(second)
                    self.assertTrue(R.check_images([first, second], 1080, 1920))
            Image.new("RGB", (768, 1376)).save(second)
            self.assertEqual(R.check_images([first, second], 1080, 1920), [])


class RenderCommand(unittest.TestCase):
    def test_main_caps_output_and_converts_fps_before_ass(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            frames = root / "frames"
            frames.mkdir()
            Image.new("RGB", (768, 1376), "white").save(frames / "F001.png")
            audio = root / "voice.mp3"
            audio.touch()
            cfg = {
                "paths": {
                    "manifest": "video.json", "timing": "timing.json", "frames_dir": "frames",
                    "final_mp4": "render/final.mp4",
                    "render_dir": "render", "captions_ass": "captions.ass",
                    "qa_report": "logs/qa_report.md",
                },
                "video": {
                    "width": 1080, "height": 1920, "fps": 30,
                    "vcodec": "libx264", "preset": "medium", "crf": 18,
                    "acodec": "aac", "abitrate": "192k",
                },
            }
            timing = {
                "audio": str(audio), "duration": 48.588,
                "frames": [{"id": "F001", "start": 0.0, "end": 48.588}],
            }
            with (patch.object(R, "ROOT", root),
                  patch.object(R, "load_config", return_value=cfg),
                  patch.object(R, "read_json", return_value=timing),
                  patch.object(R, "rp", side_effect=lambda config, key: root / config["paths"][key]),
                  patch.object(R, "run", return_value=(True, "")) as run,
                  patch.object(R, "qa", return_value=True),
                  patch.object(R, "visual_gate_errors", return_value=[]),
                  patch.object(R.sys, "argv", ["render.py"])):
                self.assertEqual(R.main(), 0)

        cmd = run.call_args.args[0]
        self.assertIn("-t", cmd)
        self.assertEqual(cmd[cmd.index("-t") + 1], "48.588")
        vf = cmd[cmd.index("-vf") + 1]
        self.assertLess(vf.index("fps=30"), vf.index("ass=captions.ass"))
        self.assertIn("scale=1080:1920:force_original_aspect_ratio=increase", vf)
        self.assertIn("crop=1080:1920", vf)
        self.assertNotIn("pad=", vf)


class VisualApproval(unittest.TestCase):
    def test_real_render_stops_before_writing_without_approval(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            cfg = R.load_config()
            with (patch.object(R, "ROOT", root),
                  patch.object(R, "load_config", return_value=cfg),
                  patch.object(R, "rp", side_effect=lambda c, k: root / c["paths"][k]),
                  patch.object(R, "run") as run,
                  patch.object(R.sys, "argv", ["render.py"])):
                self.assertEqual(R.main(), 7)
                run.assert_not_called()
            self.assertEqual(list(root.iterdir()), [])

    def test_visual_gate_requires_current_approval_and_four_distinct_images(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "logs").mkdir()
            variants = []
            for i in range(4):
                name = f"v{i}.png"
                Image.new("RGB", (9, 16), (i * 50, 0, 0)).save(root / name)
                variants.append(name)
            manifest = root / "video.json"
            data = {"frames": [{"id": "F001", "refs": ["dude"],
                                "character_required": True, "variant_files": variants}]}
            manifest.write_text(json.dumps(data), encoding="utf-8")
            Image.new("RGB", (10, 10)).save(root / "evidence.png")
            approval = {"pilot_user_message": "Approve pilot", "final_user_message": "Approve frames",
                        "manifest_sha256": hashlib.sha256(manifest.read_bytes()).hexdigest(),
                        "flow_collection": {"url": "https://flow.google.com/project/mars",
                                            "independent_project": True, "evidence_file": "evidence.png"}}
            path = root / "logs/visual_approval.json"
            path.write_text(json.dumps(approval), encoding="utf-8")
            self.assertEqual(R.visual_gate_errors(root, manifest), [])
            for bad in (
                {**data["frames"][0], "refs": [], "character_required": False},
                {**data["frames"][0], "variant_files": variants[:1]},
                {**data["frames"][0], "variant_files": [variants[0]] * 4},
                {**data["frames"][0], "variant_files": variants[:3] + ["../escape.png"]},
            ):
                with self.subTest(frame=bad):
                    manifest.write_text(json.dumps({"frames": [bad]}), encoding="utf-8")
                    approval["manifest_sha256"] = hashlib.sha256(manifest.read_bytes()).hexdigest()
                    path.write_text(json.dumps(approval), encoding="utf-8")
                    self.assertTrue(R.visual_gate_errors(root, manifest))
            manifest.write_text(json.dumps(data), encoding="utf-8")
            approval["manifest_sha256"] = "stale"
            path.write_text(json.dumps(approval), encoding="utf-8")
            self.assertTrue(R.visual_gate_errors(root, manifest))


if __name__ == "__main__":
    unittest.main()

import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import voice_align as V


class PyAVCompatibility(unittest.TestCase):
    def test_open_wrapper_drops_only_unsupported_metadata_errors(self):
        received = {}

        def open_file(*args, **kwargs):
            received.update(args=args, kwargs=kwargs)
            return "container"

        wrapped = V._compatible_av_open(open_file)
        self.assertEqual(wrapped("audio.mp3", mode="r", metadata_errors="ignore",
                                 timeout=3), "container")
        self.assertEqual(received, {
            "args": ("audio.mp3",),
            "kwargs": {"mode": "r", "timeout": 3},
        })

    def test_external_audio_path_is_absolute_for_render(self):
        self.assertTrue(V._external_audio_path("narration/voice.mp3").is_absolute())

    def test_caption_cues_use_short_word_chunks_by_default(self):
        words = [
            {"w": "A", "t0": 0.0, "t1": 0.1},
            {"w": "B", "t0": 0.1, "t1": 0.2},
            {"w": "C", "t0": 0.2, "t1": 0.3},
            {"w": "D", "t0": 0.3, "t1": 0.4},
            {"w": "E", "t0": 0.4, "t1": 0.5},
            {"w": "F", "t0": 0.5, "t1": 0.6},
            {"w": "G", "t0": 0.6, "t1": 0.7},
            {"w": "H", "t0": 0.7, "t1": 0.8},
        ]

        cues = V.caption_cues(words, max_chars=12)

        self.assertEqual([cue["text"] for cue in cues], ["A B C", "D E F", "G H"])
        self.assertEqual((cues[0]["start"], cues[0]["end"]), (0.0, 0.3))
        self.assertEqual((cues[-1]["start"], cues[-1]["end"]), (0.6, 0.8))

    def test_caption_cues_preserve_every_word_and_use_word_times(self):
        words = [
            {"w": "On", "t0": 0.0, "t1": 0.1},
            {"w": "Earth,", "t0": 0.1, "t1": 0.4},
            {"w": "sunsets", "t0": 0.4, "t1": 0.7},
            {"w": "turn", "t0": 0.7, "t1": 1.0},
            {"w": "red.", "t0": 1.0, "t1": 1.3},
        ]
        cues = V.caption_cues(words, max_chars=12, max_words=3)
        self.assertEqual([cue["text"] for cue in cues], ["On Earth, sunsets", "turn red."])
        self.assertEqual((cues[0]["start"], cues[0]["end"]), (0.0, 0.7))
        self.assertEqual((cues[1]["start"], cues[1]["end"]), (0.7, 1.3))

    def test_ass_style_uses_valid_colors_and_readable_normal_weight(self):
        cfg = V.load_config()
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp) / "captions.ass"
            V.write_ass([{"text": "Mars blue sunsets", "start": 0.0, "end": 1.0}],
                        out, cfg, cfg["video"]["width"], cfg["video"]["height"])
            style = next(line for line in out.read_text(encoding="utf-8").splitlines()
                         if line.startswith("Style: Cap,"))

        cf = cfg["captions"]
        expected = "Style: Cap,{0},{1},{2},{2},{3},&H00000000,0,0,1,{4},{5},2,".format(
            cf["font"], cf["font_size"], cf["primary"], cf["outline_color"],
            cf["outline"], cf["shadow"],
        )
        self.assertIn(expected, style)


if __name__ == "__main__":
    unittest.main()

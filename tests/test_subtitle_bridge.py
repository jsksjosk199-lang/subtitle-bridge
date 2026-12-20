import importlib
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
SCRIPT = REPO / "skills/subtitle-bridge/scripts/subtitle_bridge.py"
sys.path.insert(0, str(SCRIPT.parent))
app = importlib.import_module("subtitle_bridge")


class SubtitleTests(unittest.TestCase):
    def test_embedded_timing_cannot_pass_as_one_caption_on_either_side(self):
        with tempfile.TemporaryDirectory() as directory:
            first = "1\r\n00:00:00,000 --> 00:00:02,000\r\nHello\r\n"
            second = "2\r\n00:00:03.000 --> 00:00:05.000 X1:1 X2:2\r\nNext\r\n"
            one = Path(directory) / "one.srt"
            merged = Path(directory) / "merged.srt"
            one.write_bytes(first.encode("utf-8-sig"))
            merged.write_bytes((first + second).encode("utf-8-sig"))
            original = merged.read_bytes()
            for source, target in ((one, merged), (merged, one), (merged, merged)):
                for mode in ("id", "order"):
                    with self.subTest(source=source, target=target, mode=mode):
                        run = subprocess.run(
                            [sys.executable, str(SCRIPT), str(source), str(target),
                             "--format", "json", "--match", mode],
                            capture_output=True, text=True, encoding="utf-8",
                        )
                        self.assertEqual(run.returncode, 2)
                        self.assertFalse(run.stdout)
                        self.assertIn("merged.srt:5:", run.stderr)
                        self.assertIn("missing blank line", run.stderr)
            self.assertEqual(merged.read_bytes(), original)

    def test_arrow_dialogue_and_multiline_numbers_are_not_timing_lines(self):
        with tempfile.TemporaryDirectory() as directory:
            p = Path(directory) / "arrows.srt"
            p.write_text("1\n00:00:00,000 --> 00:00:01,800\nA --> B\n2\n"
                         "Meet at 00:00:01,000 --> 00:00:02,000\n\n"
                         "2\n00:00:02,000 --> 00:00:03,000\nGo\n", encoding="utf-8")
            self.assertEqual(list(app.read_srt(p)), [1, 2])

    def test_missing_separator_without_an_id_reports_the_timing_line(self):
        with tempfile.TemporaryDirectory() as directory:
            p = Path(directory) / "unnumbered.srt"
            p.write_text("1\n00:00:00,000 --> 00:00:01,000\nFirst\n"
                         "00:00:01,000 --> 00:00:02,000\nSecond\n", encoding="utf-8")
            with self.assertRaisesRegex(ValueError, r"unnumbered.srt:4: .*cue 1"):
                app.read_srt(p)

    def test_text_report_includes_paired_ids_lines_and_overlap_duration(self):
        with tempfile.TemporaryDirectory() as directory:
            reference = Path(directory) / "reference.srt"
            localized = Path(directory) / "localized.srt"
            reference.write_text("1\n00:00:00,000 --> 00:00:01,000\nA\n\n"
                                 "2\n00:00:01,000 --> 00:00:02,000\nB\n", encoding="utf-8")
            localized.write_text("7\n00:00:00,000 --> 00:00:01,000\nOne\n\n"
                                 "8\n00:00:00,750 --> 00:00:02,000\nTwo\n", encoding="utf-8")
            run = subprocess.run([sys.executable, str(SCRIPT), str(reference), str(localized),
                                  "--match", "order"], capture_output=True, text=True)
            self.assertEqual(run.returncode, 1, run.stderr)
            self.assertIn("localized cue 8 (line 5): overlap with cue 7 (250 ms)", run.stdout)
            self.assertIn("source cue 2 (line 5) -> localized cue 8 (line 5): start -250 ms", run.stdout)

    def test_cli_demo_shows_localized_line_and_missing_cue(self):
        run = subprocess.run(
            [sys.executable, str(SCRIPT), "examples/source.srt", "examples/localized.srt", "--format", "json"],
            cwd=REPO, text=True, capture_output=True, check=False,
        )
        self.assertEqual(run.returncode, 1, run.stderr)
        drift, missing = json.loads(run.stdout)["findings"]
        self.assertEqual((drift["localized_line"], drift["start_delta_ms"]), (5, 250))
        self.assertEqual((missing["kind"], missing["cue"], missing["line"]), ("missing_cue", 3, 9))

    def test_renumbered_uniform_shift_and_inclusive_tolerance(self):
        before = {1: app.Cue(1, 1, 0, 1000), 2: app.Cue(2, 5, 1500, 2000)}
        after = {5: app.Cue(5, 1, 80, 1080), 6: app.Cue(6, 5, 1580, 2080)}
        report = app.compare(before, after, 80, "order")
        self.assertTrue(report["passed"])
        self.assertEqual(report["uniform_shift_ms"], 80)
        self.assertFalse(app.compare(before, after, 79, "order")["passed"])

    def test_overlap_detects_nonconsecutive_interval(self):
        cues = {1: app.Cue(1, 1, 0, 300), 2: app.Cue(2, 5, 10, 90), 3: app.Cue(3, 9, 95, 150)}
        overlaps = app.timeline_findings(cues, "source")
        self.assertEqual([item["other_cue"] for item in overlaps], [1, 1])
        self.assertEqual([item["overlap_ms"] for item in overlaps], [80, 55])

    def test_duplicate_ids_are_invalid_with_crlf_and_bom(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "duplicate.srt"
            data = "1\r\n00:00:01,000 --> 00:00:02,000\r\nHello\r\n"
            path.write_bytes((data + "\r\n" + data).encode("utf-8-sig"))
            with self.assertRaisesRegex(ValueError, r":5: duplicate cue ID"):
                app.read_srt(path)

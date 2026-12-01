import json
from pathlib import Path
import struct
import subprocess
import sys
import tempfile
import unittest
import zlib

from PIL import Image


SCRIPTS = Path(__file__).resolve().parents[1] / ".agents/skills/design-proof-review/scripts"


def rgb16_pixel(red):
    def chunk(kind, data):
        return struct.pack(">I", len(data)) + kind + data + struct.pack(">I", zlib.crc32(kind + data))

    header = struct.pack(">IIBBBBB", 1, 1, 16, 2, 0, 0, 0)
    scanline = b"\0" + struct.pack(">HHH", red, 0, 0)
    return (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", header)
            + chunk(b"IDAT", zlib.compress(scanline)) + chunk(b"IEND", b""))


class ProofReviewTests(unittest.TestCase):
    def test_sub_byte_difference_in_high_depth_png_cannot_be_certified_as_identical(self):
        with tempfile.TemporaryDirectory() as tmp:
            baseline, candidate = (Path(tmp) / name for name in ("a.png", "b.png"))
            baseline.write_bytes(rgb16_pixel(256))
            candidate.write_bytes(rgb16_pixel(257))
            run = subprocess.run([sys.executable, SCRIPTS / "check_edit_scope.py", baseline, candidate],
                                 capture_output=True, text=True)
            self.assertEqual(run.returncode, 2, run.stdout)
            self.assertIn("8-bit", run.stderr)

    def test_coverage_requires_an_identifiable_reviewer(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)
            art = folder / "proof.png"
            Image.new("RGB", (8, 8)).save(art)
            command = [sys.executable, SCRIPTS / "detail_review.py", art]
            subprocess.run([*command, "--tiles", folder], check=True)
            digest = json.loads((folder / "manifest.json").read_text())["sha256"]
            record = {"sha256": digest, "reviewer": [None], "observations": {"r1c1": "Black field."},
                      "zoom_checks": [{"box": [0, 0, 8, 8], "scale": 2, "finding": "Uniform edges."}]}
            path = folder / "review.json"
            path.write_text(json.dumps(record))
            run = subprocess.run([*command, "--record", path], capture_output=True, text=True)
            self.assertEqual(run.returncode, 1, run.stdout)
            self.assertIn("reviewer", run.stderr)


class AlignmentCheckTests(unittest.TestCase):
    def run_check(self, size, plan):
        folder = Path(self.enterContext(tempfile.TemporaryDirectory()))
        Image.new("RGB", size, "white").save(folder / "proof.png")
        (folder / "plan.json").write_text(json.dumps(plan))
        return subprocess.run([sys.executable, SCRIPTS / "alignment_check.py", folder / "proof.png",
                               folder / "plan.json", "--overlay", folder / "overlay.png"],
                              capture_output=True, text=True), folder

    def test_bracket_plans_flag_the_bot_coordinates_and_pass_the_poster_anchors(self):
        examples = Path(__file__).resolve().parents[1] / "examples/alignment"
        bot = json.loads((examples / "bracket-bot.json").read_text())
        run, folder = self.run_check((1672, 941), bot)
        self.assertEqual(run.returncode, 1, run.stderr)
        self.assertIn("MISS 9. Champion sits between the finalists: -34 px", run.stdout)
        self.assertIn("6 of 9", run.stdout)
        with Image.open(folder / "overlay.png") as overlay:
            self.assertEqual(overlay.size, (1672, 941))
        full = json.loads((examples / "bracket-full.json").read_text())
        run, _ = self.run_check((3236, 2000), full)
        self.assertEqual(run.returncode, 0, run.stdout)

    def test_declared_pitch_passes_while_a_bent_tool_axis_fails(self):
        # Housing pitched up 12°; one bit continues its axis, the other bends 27°, inside the 26–29° of drafts Z and AA.
        plan = {"tolerance_deg": 1.5,
                "points": {"rear": [100, 300], "collar": [300, 257.5], "tip": [400, 236.3], "bent": [400, 176.5]},
                "checks": [{"name": "Drill pitch", "angle": ["rear", "collar"], "expect": 12},
                           {"name": "Bit follows housing", "parallel": [["rear", "collar"], ["collar", "tip"]]},
                           {"name": "Bent bit follows housing", "parallel": [["rear", "collar"], ["collar", "bent"]]}]}
        run, _ = self.run_check((500, 400), plan)
        self.assertEqual(run.returncode, 1, run.stderr)
        self.assertIn("ok   1.", run.stdout)
        self.assertIn("ok   2.", run.stdout)
        self.assertIn("MISS 3.", run.stdout)

    def test_measurements_at_their_edge_cases(self):
        plan = {"tolerance_px": 1, "tolerance_deg": 1,
                "points": {"left_top": [100, 10], "left_bottom": [101, 200], "right_top": [301, 10],
                           "right_bottom": [300, 200], "a": [50, 300], "b": [52, 320], "c": [51, 340],
                           "row1": [200, 300], "row2": [200, 310], "row3": [200, 320], "row4": [200, 333],
                           "top": [250, 250], "bottom": [250, 350], "title": [250, 297]},
                "checks": [
                    {"name": "Near-vertical lines leaning 0.3° each way", "parallel":
                        [["left_top", "left_bottom"], ["right_top", "right_bottom"]]},
                    {"name": "Plumb", "angle": ["left_top", "left_bottom"], "expect": 90},
                    {"name": "Spread of 2 px", "same": ["a", "b"], "axis": "x"},
                    {"name": "Spread equal to tolerance", "same": ["a", "c"], "axis": "x"},
                    {"name": "Last row 3 px late", "even": ["row1", "row2", "row3", "row4"], "axis": "y"},
                    {"name": "Optically raised title", "between": ["top", "bottom"], "point": "title",
                     "axis": "y", "offset": -3}]}
        run, _ = self.run_check((400, 400), plan)
        expected = ["ok   1.", "ok   2.", "MISS 3.", "ok   4.", "MISS 5.", "ok   6."]
        self.assertEqual([line[:7] for line in run.stdout.splitlines()[:6]], expected, run.stdout + run.stderr)

    def test_malformed_plans_are_rejected_not_measured(self):
        points = {"a": [1, 1], "b": [5, 1], "c": [6, 2]}
        cases = {
            "missing tolerance": {"tolerance_deg": 1, "checks": [{"name": "Base", "same": ["a", "b"], "axis": "y"}]},
            "names as a string": {"tolerance_px": 1, "checks": [{"name": "Base", "same": "ab", "axis": "y"}]},
            "three-name between": {"tolerance_px": 1, "checks": [
                {"name": "Mid", "between": ["a", "b", "c"], "point": "c", "axis": "x"}]},
            "zero-length line": {"tolerance_deg": 1, "checks": [{"name": "Level", "angle": ["a", "a"], "expect": 0}]},
            "text tolerance": {"tolerance_px": "1", "checks": [{"name": "Base", "same": ["a", "b"], "axis": "y"}]},
        }
        for case, plan in cases.items():
            with self.subTest(case):
                run, _ = self.run_check((8, 8), {"points": points, **plan})
                self.assertEqual(run.returncode, 2, run.stdout + run.stderr)

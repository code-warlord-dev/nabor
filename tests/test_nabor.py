import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import nabor  # noqa: E402


class SpecTests(unittest.TestCase):
    def test_spec_is_deterministic(self):
        a = nabor.build_spec("Память — это не архив", "тихий", 3)
        b = nabor.build_spec("Память — это не архив", "тихий", 3)
        self.assertEqual(a, b)
        c = nabor.build_spec("Память — это не архив", "тихий", 4)
        self.assertNotEqual(a, c)

    def test_constraints_hold_for_all_moods_and_seeds(self):
        for mood in nabor.list_moods():
            kinds = [mood]
            for seed in range(64):
                spec = nabor.build_spec("Текст постера\nВторая строка", mood, seed)
                self.assertEqual(len(spec["fonts"]), 2)
                self.assertEqual(len(set(spec["fonts"])), 2)
                self.assertEqual(len(set(spec["colors"].values())), 4)
                self.assertGreaterEqual(len(spec["tricks"]), 1)
                self.assertLessEqual(len(spec["tricks"]), 2)
                self.assertTrue(set(spec["tricks"]).issubset(nabor.MOODS[mood]["tricks"]))
                self.assertNotEqual(
                    set(spec["tricks"]), {"thin_rule", "underline"}
                )
                self.assertIn(spec["grid"]["align"], nabor.MOODS[mood]["aligns"])
                self.assertIn(spec["grid"]["anchor"], nabor.MOODS[mood]["anchors"])

    def test_unknown_mood_is_error(self):
        with self.assertRaises(ValueError):
            nabor.build_spec("Текст", "несуществующее", 0)

    def test_split_text_and_newline_escape(self):
        title, subtitle = nabor.split_text("Первая строка\\nВторая строка")
        self.assertEqual(title, "Первая строка")
        self.assertEqual(subtitle, "Вторая строка")


class RenderTests(unittest.TestCase):
    def test_render_all_creates_sheet_manifest_and_posters(self):
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp) / "out"
            manifest = nabor.render_all(
                text="Память — это не архив,\\nа умение возвращаться",
                mood="ночной",
                seeds=4,
                out_dir=out,
                columns=2,
                tile_size=(180, 240),
            )
            self.assertEqual(manifest["seeds"], 4)
            self.assertEqual(len(manifest["posters"]), 4)
            sheet = out / "contact-sheet.png"
            self.assertTrue(sheet.is_file())
            self.assertEqual(sheet.read_bytes()[:8], b"\x89PNG\r\n\x1a\n")
            data = json.loads((out / "manifest.json").read_text(encoding="utf-8"))
            self.assertEqual(data["mood"], "ночной")
            for item in manifest["posters"]:
                self.assertTrue((out / item["file"]).is_file())

    def test_seed_changes_poster(self):
        spec1 = nabor.build_spec("Текст", "громкий", 0)
        spec2 = nabor.build_spec("Текст", "громкий", 1)
        image1 = nabor.render_poster(spec1, size=(180, 240))
        image2 = nabor.render_poster(spec2, size=(180, 240))
        self.assertNotEqual(image1.tobytes(), image2.tobytes())

    def test_cli_smoke(self):
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp) / "cli-out"
            result = subprocess.run(
                [
                    sys.executable,
                    str(ROOT / "nabor.py"),
                    "Память — это не архив\\nа умение возвращаться",
                    "--mood",
                    "строгий",
                    "--seeds",
                    "3",
                    "--out",
                    str(out),
                    "--no-posters",
                ],
                capture_output=True,
                text=True,
                check=False,
            )
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertIn("строгий", result.stdout)
            self.assertTrue((out / "contact-sheet.png").is_file())
            self.assertTrue((out / "manifest.json").is_file())
            self.assertFalse((out / "posters").exists())

    def test_cli_list_moods(self):
        result = subprocess.run(
            [sys.executable, str(ROOT / "nabor.py"), "--list-moods"],
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        for mood in nabor.list_moods():
            self.assertIn(mood, result.stdout)


if __name__ == "__main__":
    unittest.main()

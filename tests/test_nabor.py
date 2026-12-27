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

    def test_seeds_word_pluralization(self):
        values = [1, 2, 5, 11, 21, 22, 25]
        self.assertEqual(
            [nabor.seeds_word(n) for n in values],
            ["зерно", "зерна", "зёрен", "зёрен", "зерно", "зерна", "зёрен"],
        )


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

    def test_only_creates_single_poster(self):
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp) / "one"
            manifest = nabor.render_all(
                text="Тишина — это тоже ответ",
                mood="тихий",
                seeds=16,
                out_dir=out,
                tile_size=(180, 240),
                only=7,
            )
            self.assertEqual(manifest["seeds"], 1)
            self.assertEqual(manifest["only_seed"], 7)
            self.assertEqual(manifest["poster"], "poster.png")
            self.assertEqual(len(manifest["posters"]), 1)
            self.assertEqual(manifest["posters"][0]["seed"], 7)
            self.assertTrue((out / "poster.png").is_file())
            self.assertTrue((out / "contact-sheet.png").is_file())
            self.assertTrue((out / "posters" / "seed-07.png").is_file())
            self.assertTrue((out / "spec.json").is_file())
            self.assertFalse((out / "posters" / "seed-00.png").exists())

            # spec.json можно поправить и перерисовать точный постер через --spec.
            spec = nabor.load_spec(out / "spec.json")
            self.assertEqual(spec["seed"], 7)
            spec["tricks"] = ["frame"]
            spec_path = out / "edited-spec.json"
            spec_path.write_text(json.dumps(spec, ensure_ascii=False), encoding="utf-8")
            out2 = Path(tmp) / "from-spec"
            rendered = nabor.render_spec(nabor.load_spec(spec_path), out2, ratio="3:4", tile_size=(180, 240))
            self.assertTrue(rendered["spec"])
            self.assertEqual(rendered["posters"][0]["tricks"], ["frame"])
            self.assertTrue((out2 / "poster.png").is_file())

            cli = subprocess.run(
                [
                    sys.executable,
                    str(ROOT / "nabor.py"),
                    "--spec",
                    str(spec_path),
                    "--out",
                    str(Path(tmp) / "from-spec-cli"),
                ],
                capture_output=True,
                text=True,
                check=False,
            )
            self.assertEqual(cli.returncode, 0, cli.stderr)
            self.assertIn("своя спецификация", cli.stdout)

            bad_spec = dict(spec, colors={"bg": "#000000", "fg": "#ffffff", "accent": "red", "muted": "#777777"})
            bad_path = Path(tmp) / "bad-spec.json"
            bad_path.write_text(json.dumps(bad_spec), encoding="utf-8")
            with self.assertRaises(ValueError):
                nabor.load_spec(bad_path)

    def test_long_single_line_and_latin_texts_render(self):
        samples = [
            "Очень длинный заголовок без конца и края " * 8,
            "Тишина",
            "Dream bigger than fear",
            "Оченьдлинноесловобезпробеловкотороеневлезаетвпостер",
            "Первая строка\\nВторая строка\\nТретья строка",
        ]
        for text in samples:
            for mood in nabor.list_moods():
                spec = nabor.build_spec(text, mood, 3)
                poster = nabor.render_poster(spec, size=(180, 240))
                self.assertEqual(poster.size, (180, 240))

    def test_ratios_and_new_moods(self):
        for mood in (
            "тихая тревога",
            "торжественная простота",
            "неуютная симметрия",
            "радостный беспорядок",
        ):
            self.assertIn(mood, nabor.list_moods())
        self.assertEqual(
            list(nabor.RATIOS), ["3:4", "4:5", "1:1", "2:3", "9:16"]
        )
        spec = nabor.build_spec("Память — это не архив", "тихая тревога", 3)
        for width, height in nabor.RATIOS.values():
            poster = nabor.render_poster(spec, size=(width // 3, height // 3))
            self.assertEqual(poster.size, (width // 3, height // 3))

        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp) / "ratio"
            manifest = nabor.render_all(
                text="Текст",
                mood="тихая тревога",
                seeds=2,
                out_dir=out,
                tile_size=(180, 180),
                ratio="1:1",
            )
            self.assertEqual(manifest["ratio"], "1:1")
            self.assertEqual(manifest["tile_size"], [180, 180])
            self.assertEqual(manifest["mood"], "тихая тревога")

    def test_custom_moods_file_and_validation(self):
        rules = {
            "моё утро": {
                "summary": "свет и немного тепла",
                "palettes": [["#FFFFFF", "#111111", "#FF5500", "#777777"]],
                "display": [nabor.FONT_SERIF_DISPLAY_REGULAR],
                "text": [nabor.FONT_SANS_REGULAR],
                "tricks": ["frame", "dots"],
                "aligns": ["center"],
                "anchors": ["middle"],
                "scales": [0.9],
                "uppercase": False,
            }
        }
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "moods.json"
            path.write_text(json.dumps(rules, ensure_ascii=False), encoding="utf-8")
            custom = nabor.load_moods_file(path)
            merged = {**nabor.MOODS, **custom}
            spec = nabor.build_spec("Доброе утро", "моё утро", 2, moods=merged)
            self.assertEqual(spec["mood"], "моё утро")
            self.assertEqual(spec["font_families"] if "font_families" in spec else 2, 2)
            poster = nabor.render_poster(spec, size=(180, 240))
            self.assertEqual(poster.size, (180, 240))
            out = Path(tmp) / "out"
            manifest = nabor.render_all(
                text="Доброе утро",
                mood="моё утро",
                seeds=1,
                out_dir=out,
                tile_size=(180, 240),
                moods=merged,
            )
            self.assertEqual(manifest["mood"], "моё утро")
            self.assertEqual(manifest["posters"][0]["tricks"], ["frame", "dots"])

            cli = subprocess.run(
                [
                    sys.executable,
                    str(ROOT / "nabor.py"),
                    "--moods-file",
                    str(path),
                    "--list-moods",
                ],
                capture_output=True,
                text=True,
                check=False,
            )
            self.assertEqual(cli.returncode, 0, cli.stderr)
            self.assertIn("моё утро", cli.stdout)

            bad_trick = dict(rules)
            bad_trick["моё утро"] = dict(rules["моё утро"], tricks=["nope"])
            bad_path = Path(tmp) / "bad.json"
            bad_path.write_text(json.dumps(bad_trick), encoding="utf-8")
            with self.assertRaises(ValueError):
                nabor.load_moods_file(bad_path)

            bad_font = dict(rules)
            bad_font["моё утро"] = dict(
                rules["моё утро"], display=["/nonexistent/font.ttf"]
            )
            font_path = Path(tmp) / "bad-font.json"
            font_path.write_text(json.dumps(bad_font), encoding="utf-8")
            with self.assertRaises(ValueError):
                nabor.load_moods_file(font_path)

    def test_missing_builtin_font_has_clear_error(self):
        broken = {
            "тихий": dict(
                nabor.MOODS["тихий"],
                display=["/nonexistent/system-font.ttf"],
            )
        }
        with tempfile.TemporaryDirectory() as tmp:
            with self.assertRaises(ValueError) as caught:
                nabor.render_all(
                    text="Текст",
                    mood="тихий",
                    seeds=1,
                    out_dir=Path(tmp) / "out",
                    tile_size=(90, 120),
                    moods=broken,
                )
            self.assertIn("шрифт не найден", str(caught.exception))
            self.assertIn("Noto Serif Display", str(caught.exception))

    def test_cli_only_and_mutual_exclusion(self):
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp) / "only-cli"
            ok = subprocess.run(
                [
                    sys.executable,
                    str(ROOT / "nabor.py"),
                    "Тишина — это тоже ответ",
                    "--mood",
                    "тихий",
                    "--only",
                    "5",
                    "--out",
                    str(out),
                ],
                capture_output=True,
                text=True,
                check=False,
            )
            self.assertEqual(ok.returncode, 0, ok.stderr)
            self.assertIn("Выбранный постер: seed 05", ok.stdout)
            self.assertTrue((out / "poster.png").is_file())
            data = json.loads((out / "manifest.json").read_text(encoding="utf-8"))
            self.assertEqual(data["only_seed"], 5)
            self.assertEqual(data["seeds"], 1)

            bad = subprocess.run(
                [
                    sys.executable,
                    str(ROOT / "nabor.py"),
                    "Текст",
                    "--only",
                    "5",
                    "--seeds",
                    "4",
                ],
                capture_output=True,
                text=True,
                check=False,
            )
            self.assertEqual(bad.returncode, 2)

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

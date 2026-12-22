import json
import shutil
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import puzzle_core as pc


class PuzzleCoreTest(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.data_dir = self.tmp / "data"
        for category, count_basic, count_puzzle in [("basic", 1, 5), ("advanced", 1, 1)]:
            (self.data_dir / category / "intro").mkdir(parents=True)
            (self.data_dir / category / "puzzle").mkdir(parents=True)
            meta = {"name": "テスト", "introCount": count_basic, "puzzleCount": count_puzzle}
            (self.data_dir / category / "meta.json").write_text(json.dumps(meta), encoding="utf-8")
        (self.data_dir / "basic" / "intro" / "1.json").write_text('{"name":"x","grid":[["1"]]}', encoding="utf-8")
        (self.data_dir / "advanced" / "intro" / "1.json").write_text('{"name":"y","grid":[["x"]]}', encoding="utf-8")
        for i in range(1, 6):
            (self.data_dir / "basic" / "puzzle" / f"{i}.json").write_text('{"name":"x","grid":[["1"]]}', encoding="utf-8")

        self.src_dir = self.tmp / "downloads"
        self.src_dir.mkdir()

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def write_src(self, name, content):
        p = self.src_dir / name
        p.write_text(content, encoding="utf-8")
        return p

    def test_next_number_empty_folder(self):
        folder = self.data_dir / "advanced" / "puzzle"
        self.assertEqual(pc.next_number(folder), 1)

    def test_next_number_existing_files(self):
        folder = self.data_dir / "basic" / "puzzle"
        self.assertEqual(pc.next_number(folder), 6)

    def test_next_number_creates_missing_folder(self):
        folder = self.data_dir / "advanced" / "intro2"
        self.assertEqual(pc.next_number(folder), 1)
        self.assertTrue(folder.exists())

    def test_validate_puzzle_json_ok(self):
        data = pc.validate_puzzle_json('{"name":"foo","grid":[["1","+!","2"]]}')
        self.assertEqual(data["name"], "foo")

    def test_validate_puzzle_json_bad_json(self):
        with self.assertRaises(ValueError):
            pc.validate_puzzle_json("{not valid json")

    def test_validate_puzzle_json_missing_grid(self):
        with self.assertRaises(ValueError):
            pc.validate_puzzle_json('{"name":"foo"}')

    def test_validate_puzzle_json_not_object(self):
        with self.assertRaises(ValueError):
            pc.validate_puzzle_json('[1,2,3]')

    def test_find_letter_usage_none(self):
        data = {"grid": [["1", "+!", "2", "=!", "3"]]}
        self.assertEqual(pc.find_letter_usage(data), set())

    def test_find_letter_usage_detects_letters(self):
        data = {"grid": [["x", ":=!", "5!"], ["x!", "=!", "5!"]]}
        self.assertEqual(pc.find_letter_usage(data), {"x"})

    def test_find_letter_usage_ignores_fixed_marker(self):
        data = {"grid": [["x!", "=!", "5!"]]}
        self.assertEqual(pc.find_letter_usage(data), {"x"})

    def test_place_puzzle_file_basic_puzzle(self):
        src = self.write_src("mynew.json", '{"name":"新しい問題","hint":"h","grid":[["1","+!","1","=!","2"]]}')
        result = pc.place_puzzle_file(self.data_dir, src, "basic", "puzzle")
        self.assertEqual(result["number"], 6)
        self.assertEqual(result["target_path"], self.data_dir / "basic" / "puzzle" / "6.json")
        self.assertTrue(result["target_path"].exists())
        self.assertTrue(src.exists())
        meta = pc.read_meta(self.data_dir, "basic")
        self.assertEqual(meta["puzzleCount"], 6)
        self.assertEqual(meta["introCount"], 1)

    def test_place_puzzle_file_advanced_intro(self):
        src = self.write_src("demo.json", '{"name":"例題2","grid":[["y",".",":=!","3!"]]}')
        result = pc.place_puzzle_file(self.data_dir, src, "advanced", "intro")
        self.assertEqual(result["number"], 2)
        meta = pc.read_meta(self.data_dir, "advanced")
        self.assertEqual(meta["introCount"], 2)

    def test_place_puzzle_file_content_matches(self):
        content = '{"name":"確認用","hint":"ふむ","grid":[["1","+!","2","=!","3"]]}'
        src = self.write_src("check.json", content)
        result = pc.place_puzzle_file(self.data_dir, src, "basic", "puzzle")
        placed = json.loads(result["target_path"].read_text(encoding="utf-8"))
        self.assertEqual(placed["name"], "確認用")
        self.assertEqual(placed["hint"], "ふむ")

    def test_place_puzzle_file_warns_letters_in_basic(self):
        src = self.write_src("oops.json", '{"name":"誤","grid":[["x",".",":=!","5!"]]}')
        result = pc.place_puzzle_file(self.data_dir, src, "basic", "puzzle")
        self.assertEqual(result["letter_warning"], {"x"})
        self.assertTrue(result["target_path"].exists())

    def test_place_puzzle_file_no_warning_for_advanced(self):
        src = self.write_src("ok.json", '{"name":"正","grid":[["x",".",":=!","5!"]]}')
        result = pc.place_puzzle_file(self.data_dir, src, "advanced", "puzzle")
        self.assertIsNone(result["letter_warning"])

    def test_place_puzzle_file_invalid_category(self):
        src = self.write_src("a.json", '{"grid":[["1"]]}')
        with self.assertRaises(ValueError):
            pc.place_puzzle_file(self.data_dir, src, "expert", "puzzle")

    def test_place_puzzle_file_invalid_kind(self):
        src = self.write_src("a.json", '{"grid":[["1"]]}')
        with self.assertRaises(ValueError):
            pc.place_puzzle_file(self.data_dir, src, "basic", "boss")

    def test_place_puzzle_file_missing_src(self):
        with self.assertRaises(FileNotFoundError):
            pc.place_puzzle_file(self.data_dir, self.src_dir / "nope.json", "basic", "puzzle")

    def test_place_puzzle_file_rejects_bad_json(self):
        src = self.write_src("broken.json", "{not json")
        with self.assertRaises(ValueError):
            pc.place_puzzle_file(self.data_dir, src, "basic", "puzzle")

    def test_multiple_drops_increment_correctly(self):
        src1 = self.write_src("p1.json", '{"grid":[["1"]]}')
        src2 = self.write_src("p2.json", '{"grid":[["2"]]}')
        r1 = pc.place_puzzle_file(self.data_dir, src1, "advanced", "puzzle")
        r2 = pc.place_puzzle_file(self.data_dir, src2, "advanced", "puzzle")
        self.assertEqual(r1["number"], 1)
        self.assertEqual(r2["number"], 2)
        meta = pc.read_meta(self.data_dir, "advanced")
        self.assertEqual(meta["puzzleCount"], 2)


if __name__ == "__main__":
    unittest.main(verbosity=2)

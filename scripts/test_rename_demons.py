import json
import tempfile
import unittest
from pathlib import Path

from rename_demons import load_name_mappings, rename_texts, replace_demon_names


class DemonNameTests(unittest.TestCase):
    def test_replaces_longest_matching_names_with_gender_labels(self) -> None:
        text = "白骨夫人、白骨精與牛魔王"
        mappings = {
            "白骨夫人": "female",
            "白骨精": "female",
            "牛魔王": "male",
        }
        renamed, count = replace_demon_names(text, mappings)
        self.assertEqual(renamed, "demon_female、demon_female與demon_male")
        self.assertEqual(count, 3)

    def test_loads_novel_scoped_json_and_skips_unknown_gender(self) -> None:
        records = [
            {"novel": "西遊記", "name": "白骨精", "aliases": ["白骨夫人"], "gender": "female"},
            {"novel": "西遊記", "name": "無名妖怪", "gender": "unknown"},
            {"name": "牛魔王", "gender": "male"},
        ]
        with tempfile.TemporaryDirectory() as directory:
            source = Path(directory) / "demons.json"
            source.write_text(json.dumps(records, ensure_ascii=False), encoding="utf-8")
            mappings = load_name_mappings(source)

        self.assertEqual(mappings["西遊記"]["白骨夫人"], "female")
        self.assertNotIn("無名妖怪", mappings["西遊記"])
        self.assertEqual(mappings[None]["牛魔王"], "male")

    def test_loads_pipeline_csv_and_skips_unknown_gender(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            source = Path(directory) / "demons.csv"
            source.write_text(
                "source_text,name,gender\n"
                "西遊記,白骨精,female\n"
                "西遊記,牛魔王,male\n"
                "西遊記,無名妖怪,unknown\n",
                encoding="utf-8",
            )
            mappings = load_name_mappings(source)

        self.assertEqual(
            mappings,
            {"西遊記": {"白骨精": "female", "牛魔王": "male"}},
        )

    def test_writes_renamed_copies_without_changing_originals(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            input_dir = root / "texts"
            output_dir = root / "texts_renamed"
            input_dir.mkdir()
            original = input_dir / "西遊記.txt"
            original.write_text("白骨精與牛魔王", encoding="utf-8")

            count = rename_texts(
                input_dir,
                output_dir,
                {"西遊記": {"白骨精": "female", "牛魔王": "male"}},
            )

            self.assertEqual(count, 2)
            self.assertEqual(original.read_text(encoding="utf-8"), "白骨精與牛魔王")
            self.assertEqual(
                (output_dir / original.name).read_text(encoding="utf-8"),
                "demon_female與demon_male",
            )


if __name__ == "__main__":
    unittest.main()

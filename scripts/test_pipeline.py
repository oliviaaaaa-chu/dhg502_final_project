import csv
import json
import os
from contextlib import redirect_stderr
from io import StringIO
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from deduplicate_demons import deduplicate_mentions
from extract_demons import (
    CSV_FIELDS,
    _validate_response,
    extract_from_directory,
    split_into_passages,
    write_demons_csv,
)


class PassageTests(unittest.TestCase):
    def test_splits_paragraphs_and_long_text(self) -> None:
        passages = split_into_passages("甲乙。\n\n丙丁戊己", max_chars=3)
        self.assertEqual(passages, ["甲乙。", "丙丁戊", "己"])

    def test_requires_positive_passage_size(self) -> None:
        with self.assertRaises(ValueError):
            split_into_passages("text", max_chars=0)


class ResponseTests(unittest.TestCase):
    def test_accepts_empty_demon_list(self) -> None:
        self.assertEqual(_validate_response('{"demons": []}'), [])

    def test_rejects_unknown_gender_value(self) -> None:
        response = json.dumps(
            {
                "demons": [
                    {
                        "name": "狐妖",
                        "category": "妖",
                        "description": "狐狸精",
                        "weapon": "",
                        "magic": "變化",
                        "ending": "",
                        "gender": "maybe",
                    }
                ]
            }
        )
        with self.assertRaises(ValueError):
            _validate_response(response)

    def test_rejects_category_outside_the_four_types(self) -> None:
        response = json.dumps(
            {
                "demons": [
                    {
                        "name": "狐妖",
                        "category": "仙",
                        "description": "狐狸精",
                        "weapon": "",
                        "magic": "",
                        "ending": "",
                        "gender": "female",
                    }
                ]
            }
        )
        with self.assertRaises(ValueError):
            _validate_response(response)


class ProgressTests(unittest.TestCase):
    def test_reports_progress_with_custom_passage_size(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            input_dir = root / "texts"
            input_dir.mkdir()
            (input_dir / "novel.txt").write_text("abcdef\n\nghijkl", encoding="utf-8")
            output_file = root / "mentions.jsonl"
            progress = StringIO()
            with (
                patch("extract_demons.OpenAI"),
                patch("extract_demons.extract_demons", return_value=[]) as extract,
                patch.dict(os.environ, {"OPENAI_API_KEY": "test-key"}, clear=True),
                redirect_stderr(progress),
            ):
                processed = extract_from_directory(
                    input_dir,
                    output_file,
                    max_passage_chars=3,
                )

        self.assertEqual(processed, 4)
        self.assertEqual(extract.call_count, 4)
        self.assertIn("4/4", progress.getvalue())


class CsvOutputTests(unittest.TestCase):
    def test_writes_deduplicated_records_to_csv(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            output_file = Path(directory) / "demons.csv"
            write_demons_csv(
                [
                    {
                        "novel": "西遊記",
                        "name": "白骨精",
                        "category": "妖",
                        "description": "白骨所化",
                        "weapon": "雙刀",
                        "magic": "變化",
                        "ending": "被孫悟空擊殺",
                        "gender": "female",
                    }
                ],
                output_file,
            )

            with output_file.open(encoding="utf-8-sig", newline="") as source:
                reader = csv.DictReader(source)
                self.assertEqual(reader.fieldnames, CSV_FIELDS)
                row = next(reader)
            self.assertEqual(row["id"], "1")
            self.assertEqual(row["category"], "妖")
            self.assertEqual(row["weapon"], "雙刀")
            self.assertEqual(row["magic"], "變化")
            self.assertEqual(row["ending"], "被孫悟空擊殺")

    def test_writes_requested_fields_for_each_demon(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            input_dir = root / "texts"
            input_dir.mkdir()
            (input_dir / "西遊記.txt").write_text("白骨精出現。", encoding="utf-8")
            output_file = root / "demons.csv"
            with (
                patch("extract_demons.OpenAI"),
                patch(
                    "extract_demons.extract_demons",
                    return_value=[
                        {
                            "name": "白骨精",
                            "category": "妖",
                            "description": "白骨所化",
                            "weapon": "雙刀",
                            "magic": "變化",
                            "ending": "被孫悟空擊殺",
                            "gender": "female",
                        }
                    ],
                ),
                patch.dict(os.environ, {"OPENAI_API_KEY": "test-key"}, clear=True),
            ):
                extract_from_directory(input_dir, output_file)

            with output_file.open(encoding="utf-8-sig", newline="") as source:
                reader = csv.DictReader(source)
                self.assertEqual(reader.fieldnames, CSV_FIELDS)
                self.assertEqual(
                    list(reader),
                    [
                        {
                            "id": "1",
                            "source_text": "西遊記",
                            "entity": "妖怪",
                            "name": "白骨精",
                            "category": "妖",
                            "description": "白骨所化",
                            "weapon": "雙刀",
                            "magic": "變化",
                            "ending": "被孫悟空擊殺",
                            "gender": "female",
                            "religious_affiliation": "",
                            "deity_patron": "",
                            "research_source": "",
                        }
                    ],
                )

    def test_appends_only_non_excluded_novels(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            input_dir = root / "texts"
            input_dir.mkdir()
            for novel in ("already_done", "to_process"):
                (input_dir / f"{novel}.txt").write_text("怪物出現。", encoding="utf-8")
            output_file = root / "demons.csv"
            with output_file.open("w", encoding="utf-8-sig", newline="") as output:
                writer = csv.DictWriter(output, fieldnames=CSV_FIELDS)
                writer.writeheader()
                writer.writerow(
                    {
                        "id": "1",
                        "source_text": "already_done",
                        "entity": "妖怪",
                        "name": "舊妖怪",
                        "category": "怪",
                        "description": "舊資料",
                        "weapon": "",
                        "magic": "",
                        "ending": "",
                        "gender": "unknown",
                        "religious_affiliation": "",
                        "deity_patron": "",
                        "research_source": "",
                    }
                )
            with (
                patch("extract_demons.OpenAI"),
                patch(
                    "extract_demons.extract_demons",
                    return_value=[
                        {
                            "name": "新妖怪",
                            "category": "怪",
                            "description": "怪物",
                            "weapon": "",
                            "magic": "噴火",
                            "ending": "",
                            "gender": "unknown",
                        }
                    ],
                ) as extract,
                patch.dict(os.environ, {"OPENAI_API_KEY": "test-key"}, clear=True),
            ):
                extract_from_directory(
                    input_dir,
                    output_file,
                    excluded_novels={"already_done"},
                    append=True,
                )

            self.assertEqual(extract.call_count, 1)
            with output_file.open(encoding="utf-8-sig", newline="") as source:
                rows = list(csv.DictReader(source))
            self.assertEqual([row["source_text"] for row in rows], ["already_done", "to_process"])
            self.assertEqual([row["id"] for row in rows], ["1", "2"])


class DeduplicationTests(unittest.TestCase):
    def test_deduplicates_per_novel_and_marks_conflicting_gender_unknown(self) -> None:
        rows = [
            {
                "novel": "西遊記",
                "name": "白骨精",
                "category": "妖",
                "description": "白骨所化",
                "weapon": "雙刀",
                "magic": "變化",
                "ending": "被孫悟空擊殺",
                "gender": "female",
            },
            {
                "novel": "西遊記",
                "name": "白骨精",
                "category": "妖",
                "description": "白骨修煉成精的妖怪",
                "weapon": "",
                "magic": "幻化成人",
                "ending": "",
                "gender": "female",
            },
            {
                "novel": "另一書",
                "name": "白骨精",
                "category": "鬼",
                "description": "",
                "weapon": "",
                "magic": "",
                "ending": "",
                "gender": "male",
            },
            {
                "novel": "西遊記",
                "name": "白骨精",
                "category": "魔",
                "description": "化為人形",
                "weapon": "",
                "magic": "",
                "ending": "",
                "gender": "male",
            },
        ]
        with tempfile.TemporaryDirectory() as directory:
            source = Path(directory) / "mentions.jsonl"
            source.write_text(
                "".join(json.dumps(row, ensure_ascii=False) + "\n" for row in rows),
                encoding="utf-8",
            )
            demons = deduplicate_mentions(source)

        self.assertEqual(len(demons), 2)
        first = next(demon for demon in demons if demon["novel"] == "西遊記")
        self.assertEqual(first["gender"], "unknown")
        self.assertEqual(first["category"], "妖")
        self.assertEqual(first["description"], "白骨修煉成精的妖怪")
        self.assertEqual(first["weapon"], "雙刀")
        self.assertEqual(first["magic"], "變化；幻化成人")
        self.assertEqual(first["ending"], "被孫悟空擊殺")


if __name__ == "__main__":
    unittest.main()

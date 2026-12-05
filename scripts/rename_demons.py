import argparse
import codecs
import csv
import json
import re
from pathlib import Path
from typing import Any

PROJECT_ROOT = Path(__file__).resolve().parents[1]
DEFAULT_DEMONS_FILE = PROJECT_ROOT / "outputs" / "demons.csv"
DEFAULT_INPUT_DIR = PROJECT_ROOT / "texts"
DEFAULT_OUTPUT_DIR = PROJECT_ROOT / "texts_renamed"
KNOWN_GENDERS = {"female", "male", "unknown"}


def _aliases(value: Any, row_number: int) -> list[str]:
    if value is None or value == "":
        return []
    if isinstance(value, str):
        return [alias.strip() for alias in value.split(";") if alias.strip()]
    if isinstance(value, list) and all(isinstance(alias, str) for alias in value):
        return [alias.strip() for alias in value if alias.strip()]
    raise ValueError(f"Aliases must be a string or list of strings on row {row_number}")


def _register_name(
    mappings: dict[str | None, dict[str, str]],
    record: dict[str, Any],
    row_number: int,
) -> None:
    name = record.get("name", record.get("entity"))
    gender = record.get("gender")
    novel = record.get("novel", record.get("source_text"))
    if not isinstance(name, str) or not name.strip():
        raise ValueError(f"Missing demon name on row {row_number}")
    if not isinstance(gender, str) or gender not in KNOWN_GENDERS:
        raise ValueError(f"Invalid gender on row {row_number}: {gender!r}")
    if novel is not None and not isinstance(novel, str):
        raise ValueError(f"Invalid novel name on row {row_number}")
    novel = novel.strip() or None if novel is not None else None
    names = [name.strip(), *_aliases(record.get("aliases"), row_number)]
    if gender == "unknown":
        return

    novel_mappings = mappings.setdefault(novel, {})
    for demon_name in names:
        existing_gender = novel_mappings.get(demon_name)
        if existing_gender is not None and existing_gender != gender:
            raise ValueError(
                f"Conflicting genders for {demon_name!r} in {novel or 'all novels'}"
            )
        novel_mappings[demon_name] = gender


def load_name_mappings(demons_file: Path) -> dict[str | None, dict[str, str]]:
    mappings: dict[str | None, dict[str, str]] = {}
    if demons_file.suffix.casefold() == ".json":
        with demons_file.open(encoding="utf-8") as source:
            records = json.load(source)
        if not isinstance(records, list):
            raise ValueError(f"Expected a JSON list in {demons_file}")
        for row_number, record in enumerate(records, start=1):
            if not isinstance(record, dict):
                raise ValueError(f"Expected an object on row {row_number} of {demons_file}")
            _register_name(mappings, record, row_number)
        return mappings

    if demons_file.suffix.casefold() != ".csv":
        raise ValueError("Demon list must be a .csv or .json file")

    with demons_file.open(encoding="utf-8-sig", newline="") as source:
        reader = csv.DictReader(source)
        fields = set(reader.fieldnames or [])
        if "gender" not in fields or not fields.intersection({"name", "entity"}):
            raise ValueError(f"{demons_file} must include name (or entity) and gender columns")
        for row_number, record in enumerate(reader, start=2):
            _register_name(mappings, record, row_number)
    return mappings


def replace_demon_names(text: str, name_genders: dict[str, str]) -> tuple[str, int]:
    if not name_genders:
        return text, 0

    names = sorted(name_genders, key=lambda name: (-len(name), name))
    pattern = re.compile("|".join(re.escape(name) for name in names))
    return pattern.subn(lambda match: f"demon_{name_genders[match.group(0)]}", text)


def rename_texts(
    input_dir: Path,
    output_dir: Path,
    name_mappings: dict[str | None, dict[str, str]],
) -> int:
    if not input_dir.is_dir():
        raise FileNotFoundError(f"Text directory does not exist: {input_dir}")
    if input_dir.resolve() == output_dir.resolve():
        raise ValueError("Output directory must be different from the input directory")

    text_files = sorted(
        path for path in input_dir.glob("*.txt") if path.name.casefold() != "sources.txt"
    )
    if not text_files:
        raise FileNotFoundError(f"No novel .txt files found in {input_dir}")

    output_dir.mkdir(parents=True, exist_ok=True)
    replacements = 0
    for text_file in text_files:
        raw_text = text_file.read_bytes()
        has_utf8_bom = raw_text.startswith(codecs.BOM_UTF8)
        text = raw_text.decode("utf-8-sig")
        name_genders = {
            **name_mappings.get(None, {}),
            **name_mappings.get(text_file.stem, {}),
        }
        renamed_text, count = replace_demon_names(text, name_genders)
        encoded = renamed_text.encode("utf-8")
        if has_utf8_bom:
            encoded = codecs.BOM_UTF8 + encoded
        (output_dir / text_file.name).write_bytes(encoded)
        replacements += count
        print(f"{text_file.name}: replaced {count} name(s)")
    return replacements


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Replace named female and male demons in novel copies."
    )
    parser.add_argument("--demons", type=Path, default=DEFAULT_DEMONS_FILE)
    parser.add_argument("--input-dir", type=Path, default=DEFAULT_INPUT_DIR)
    parser.add_argument("--output-dir", type=Path, default=DEFAULT_OUTPUT_DIR)
    args = parser.parse_args()

    name_mappings = load_name_mappings(args.demons)
    count = rename_texts(args.input_dir, args.output_dir, name_mappings)
    print(f"Replaced {count} demon name(s); renamed texts are in {args.output_dir}")


if __name__ == "__main__":
    main()

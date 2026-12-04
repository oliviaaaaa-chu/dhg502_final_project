import argparse
import json
import re
from pathlib import Path

DEFAULT_INPUT = Path(__file__).resolve().parents[1] / "outputs" / "demon_mentions.jsonl"
DEFAULT_OUTPUT = Path(__file__).resolve().parents[1] / "outputs" / "demons.json"


def _identity_key(novel: str, name: str) -> tuple[str, str]:
    return (re.sub(r"\s+", "", novel).casefold(), re.sub(r"\s+", "", name).casefold())


def deduplicate_mentions(input_file: Path) -> list[dict[str, str]]:
    unique: dict[tuple[str, str], dict[str, str]] = {}
    genders: dict[tuple[str, str], set[str]] = {}

    with input_file.open(encoding="utf-8") as source:
        for line_number, line in enumerate(source, start=1):
            if not line.strip():
                continue
            try:
                mention = json.loads(line)
            except json.JSONDecodeError as error:
                raise ValueError(f"Invalid JSON on line {line_number} of {input_file}") from error

            if not isinstance(mention, dict):
                raise ValueError(f"Expected an object on line {line_number} of {input_file}")
            novel, name = mention.get("novel"), mention.get("name")
            description, gender = mention.get("description"), mention.get("gender")
            if not all(isinstance(value, str) for value in (novel, name, description, gender)):
                raise ValueError(f"Invalid fields on line {line_number} of {input_file}")
            if not novel.strip() or not name.strip() or gender not in {"female", "male", "unknown"}:
                raise ValueError(f"Invalid novel, name, or gender on line {line_number}")

            key = _identity_key(novel, name)
            genders.setdefault(key, set()).add(gender)
            current = unique.get(key)
            if current is None or len(description.strip()) > len(current["description"]):
                unique[key] = {
                    "novel": novel.strip(),
                    "name": name.strip(),
                    "description": description.strip(),
                    "gender": gender,
                }

    results = []
    for key, demon in unique.items():
        known_genders = genders[key] - {"unknown"}
        demon["gender"] = next(iter(known_genders)) if len(known_genders) == 1 else "unknown"
        results.append(demon)
    return sorted(results, key=lambda demon: (demon["novel"], demon["name"]))


def main() -> None:
    parser = argparse.ArgumentParser(description="Deduplicate demon mentions by novel and name.")
    parser.add_argument("--input", type=Path, default=DEFAULT_INPUT)
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    args = parser.parse_args()

    demons = deduplicate_mentions(args.input)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(
        json.dumps(demons, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    print(f"Wrote {len(demons)} unique demons to {args.output}")


if __name__ == "__main__":
    main()

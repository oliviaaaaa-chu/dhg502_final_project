import argparse
import json
from pathlib import Path

from deduplicate_demons import deduplicate_mentions
from extract_demons import (
    DEFAULT_INPUT_DIR,
    MAX_PASSAGE_CHARS,
    PROJECT_ROOT,
    extract_from_directory,
    write_demons_csv,
)


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Extract demons from novels, then deduplicate mentions."
    )
    parser.add_argument("--input-dir", type=Path, default=DEFAULT_INPUT_DIR)
    parser.add_argument("--output-dir", type=Path, default=PROJECT_ROOT / "outputs")
    parser.add_argument("--novel", help="Process only the novel with this filename stem.")
    parser.add_argument(
        "--split",
        type=int,
        default=MAX_PASSAGE_CHARS,
        help=f"Maximum characters per passage (default: {MAX_PASSAGE_CHARS}).",
    )
    parser.add_argument(
        "--limit-passages",
        type=int,
        help="Stop after this many passages (useful for a small smoke test).",
    )
    args = parser.parse_args()

    raw_output = args.output_dir / "demon_mentions.jsonl"
    final_output = args.output_dir / "demons.json"
    csv_output = args.output_dir / "demons.csv"
    count = extract_from_directory(
        args.input_dir,
        raw_output,
        max_passages=args.limit_passages,
        novel_name=args.novel,
        max_passage_chars=args.split,
    )
    demons = deduplicate_mentions(raw_output)
    final_output.parent.mkdir(parents=True, exist_ok=True)
    final_output.write_text(
        json.dumps(demons, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    write_demons_csv(demons, csv_output)
    print(
        f"Processed {count} passages; wrote {len(demons)} unique demons to "
        f"{final_output} and {csv_output}"
    )


if __name__ == "__main__":
    main()

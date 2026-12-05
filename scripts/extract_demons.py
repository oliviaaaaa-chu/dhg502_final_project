import argparse
import csv
import json
import os
import re
from pathlib import Path
from typing import Any

from dotenv import load_dotenv
from openai import OpenAI
from tqdm import tqdm

BASE_URL = "https://openrouter.ai/api/v1"
MODEL = "qwen/qwen3.5-9b"
PROJECT_ROOT = Path(__file__).resolve().parents[1]
DEFAULT_INPUT_DIR = PROJECT_ROOT / "texts"
DEFAULT_OUTPUT = PROJECT_ROOT / "outputs" / "demons.csv"
MAX_PASSAGE_CHARS = 500
GENDERS = {"female", "male", "unknown"}
DEMON_CATEGORIES = {"妖", "魔", "鬼", "怪"}
CSV_FIELDS = [
    "id",
    "source_text",
    "entity",
    "name",
    "category",
    "description",
    "weapon",
    "magic",
    "ending",
    "gender",
    "religious_affiliation",
    "deity_patron",
    "research_source",
]


def _split_long_paragraph(paragraph: str, max_chars: int) -> list[str]:
    chunks = []
    remainder = paragraph
    sentence_endings = "。！？!?；;"
    while len(remainder) > max_chars:
        boundary = max(remainder.rfind(char, 0, max_chars) for char in sentence_endings)
        if boundary < max_chars // 2:
            boundary = max_chars
        else:
            boundary += 1
        chunks.append(remainder[:boundary].strip())
        remainder = remainder[boundary:].strip()
    if remainder:
        chunks.append(remainder)
    return chunks


def split_into_passages(text: str, max_chars: int = MAX_PASSAGE_CHARS) -> list[str]:
    if max_chars < 1:
        raise ValueError("max_chars must be greater than zero")

    passages = []
    for paragraph in re.split(r"\n\s*\n", text):
        paragraph = re.sub(r"\s+", " ", paragraph).strip()
        if paragraph:
            passages.extend(_split_long_paragraph(paragraph, max_chars))
    return passages


def _validate_response(content: str) -> list[dict[str, str]]:
    try:
        payload: Any = json.loads(content)
    except json.JSONDecodeError as error:
        raise ValueError("Model returned invalid JSON") from error

    if not isinstance(payload, dict) or not isinstance(payload.get("demons"), list):
        raise ValueError('Model response must be an object with a "demons" list')

    demons = []
    for index, demon in enumerate(payload["demons"]):
        if not isinstance(demon, dict):
            raise ValueError(f"Demon entry {index} must be an object")
        name = demon.get("name")
        category = demon.get("category")
        description = demon.get("description")
        weapon = demon.get("weapon")
        magic = demon.get("magic")
        ending = demon.get("ending")
        gender = demon.get("gender")
        if not isinstance(name, str) or not name.strip():
            raise ValueError(f"Demon entry {index} has no valid name")
        if not isinstance(category, str) or category not in DEMON_CATEGORIES:
            raise ValueError(
                f'Demon entry {index} has invalid category; expected one of {sorted(DEMON_CATEGORIES)}'
            )
        if not isinstance(description, str):
            raise ValueError(f'Demon entry {index} has no valid "description"')
        if not all(isinstance(value, str) for value in (weapon, magic, ending)):
            raise ValueError(
                f'Demon entry {index} must have string "weapon", "magic", and "ending" fields'
            )
        if not isinstance(gender, str) or gender not in GENDERS:
            raise ValueError(
                f'Demon entry {index} has invalid gender; expected one of {sorted(GENDERS)}'
            )
        demons.append(
            {
                "name": name.strip(),
                "category": category,
                "description": description.strip(),
                "weapon": weapon.strip(),
                "magic": magic.strip(),
                "ending": ending.strip(),
                "gender": gender,
            }
        )
    return demons


def _csv_row(source_text: str, demon: dict[str, str], id_number: int) -> dict[str, str]:
    return {
        "id": str(id_number),
        "source_text": source_text,
        "entity": "妖怪",
        "name": demon["name"],
        "category": demon["category"],
        "description": demon["description"],
        "weapon": demon["weapon"],
        "magic": demon["magic"],
        "ending": demon["ending"],
        "gender": demon["gender"],
        "religious_affiliation": demon.get("religious_affiliation", ""),
        "deity_patron": demon.get("deity_patron", ""),
        "research_source": demon.get("research_source", ""),
    }


def write_demons_csv(demons: list[dict[str, str]], output_file: Path) -> None:
    output_file.parent.mkdir(parents=True, exist_ok=True)
    with output_file.open("w", encoding="utf-8-sig", newline="") as output:
        writer = csv.DictWriter(output, fieldnames=CSV_FIELDS, lineterminator="\n")
        writer.writeheader()
        for id_number, demon in enumerate(demons, start=1):
            writer.writerow(_csv_row(demon["novel"], demon, id_number))


def extract_demons(client: OpenAI, passage: str) -> list[dict[str, str]]:
    completion = client.chat.completions.create(
        model=MODEL,
        messages=[
            {
                "role": "system",
                "content": (
                    "你要從古典小說段落中辨識具個別身分、且明確屬於妖、魔、鬼、怪的超自然角色。"
                    "只依原文證據，不要把普通人、英雄、反派、修道者、比喻、夢境或暫時變形自動當作妖魔鬼怪；"
                    "若無法確認角色本身符合條件，就不要列出。"
                    "分類定義：妖，是動植物或自然器物吸收天地精華、日月靈氣而修煉成精的存在，"
                    "可化人形且不必然邪惡，如牛魔王、白骨精、蜘蛛精、狐妖、花精；"
                    "魔，指以強大法力作惡、擾亂心智或阻礙修行，帶有明確邪惡執念或反叛秩序的力量，"
                    "小說中可與妖混稱，如魔家四將、魔王；"
                    "鬼，是人或其他有情眾生死後的魂魄，如冤魂、滯留人間或受陰間規則約束的亡魂；"
                    "怪，是天地異變或自然反常所生、形態異常的生物或異物，且原文未明確交代其長期修煉成精，"
                    "例如九頭蟲、無支祁或山林異物。依原文明示的本質分類；若重疊，選最有直接證據的一類。"
                    "嚴格排除仙、神、佛、菩薩、仙人、天庭神職、地方神祇及正神護法；"
                    "不得列出東海龍王、玉皇大帝、三清道祖、土地公、城隍爺、媽祖、如來佛祖、"
                    "觀世音菩薩、菩提祖師、八仙、太乙真人、楊戩、哪吒等神仙佛菩薩角色，"
                    "即使他們有法力、化形或參與戰鬥亦然。"
                    "不限性別；排除沒有個別身分的泛稱群體。只使用原文中的稱呼，不可杜撰姓名或描述。"
                    "請以簡潔中文描述其身分、外貌或情節作用。weapon 填原文明示使用的兵器；"
                    "magic 填原文明示的法術、法力或特殊能力，沒有根據時填空字串。"
                    "ending 只在段落明示其最終去向時填寫，例如死亡、存活歸隱、被收服、囚禁、逃脫或受封；"
                    "沒有明示最終結局時填空字串，不要把暫時狀態或推測當作結局。"
                    "性別只能填 female、male 或 unknown；原文無法判斷時填 unknown。"
                    "若原文明確提供本名、稱號或別名，請使用最具體且最能識別該角色的稱呼；"
                    "不要把「妖魔」、「妖怪」、「骷髏」等泛稱當作姓名。"
                    "請只回傳符合下列格式的 JSON："
                    '{"demons":[{"name":"原文稱呼","category":"妖|魔|鬼|怪",'
                    '"description":"簡潔中文描述","weapon":"原文兵器或空字串",'
                    '"magic":"原文法術或能力或空字串","ending":"明示的最終結局或空字串",'
                    '"gender":"female|male|unknown"}]}。若段落中沒有符合條件的角色，'
                    '請回傳 {"demons":[]}。'
                ),
            },
            {"role": "user", "content": passage},
        ],
        response_format={"type": "json_object"},
        extra_body={"reasoning": {"enabled": False}},
        temperature=0,
    )
    content = completion.choices[0].message.content
    if not content:
        raise ValueError("Model returned an empty response")
    return _validate_response(content)


def extract_from_directory(
    input_dir: Path,
    output_file: Path,
    max_passages: int | None = None,
    novel_name: str | None = None,
    max_passage_chars: int = MAX_PASSAGE_CHARS,
    excluded_novels: set[str] | None = None,
    append: bool = False,
) -> int:
    is_csv = output_file.suffix.casefold() == ".csv"
    next_csv_id = 1
    if not is_csv and output_file.suffix.casefold() != ".jsonl":
        raise ValueError("Output file must have a .csv or .jsonl extension")
    if append and not output_file.is_file():
        raise FileNotFoundError(f"Cannot append: output file does not exist: {output_file}")
    if append and is_csv and output_file.stat().st_size:
        with output_file.open(encoding="utf-8-sig", newline="") as existing_output:
            existing_reader = csv.DictReader(existing_output)
            if existing_reader.fieldnames != CSV_FIELDS:
                raise ValueError(f"Cannot append: {output_file} has an unexpected CSV header")
            existing_ids = set()
            for row in existing_reader:
                try:
                    id_number = int(row["id"])
                except (TypeError, ValueError) as error:
                    raise ValueError(
                        f"Cannot append: {output_file} has an invalid ID"
                    ) from error
                if id_number < 1 or id_number in existing_ids:
                    raise ValueError(
                        f"Cannot append: {output_file} has invalid or duplicate IDs"
                    )
                existing_ids.add(id_number)
            next_csv_id = max(existing_ids, default=0) + 1

    load_dotenv(PROJECT_ROOT / ".env")
    api_key = os.environ.get("OPENAI_API_KEY")
    if not api_key:
        raise RuntimeError("Set OPENAI_API_KEY in the environment before running extraction")

    text_files = sorted(
        path for path in input_dir.glob("*.txt") if path.name.casefold() != "sources.txt"
    )
    if novel_name:
        text_files = [path for path in text_files if path.stem == novel_name]
        if not text_files:
            raise FileNotFoundError(f"No novel named {novel_name!r} in {input_dir}")
    if excluded_novels:
        text_files = [path for path in text_files if path.stem not in excluded_novels]
    if not text_files:
        raise FileNotFoundError(f"No eligible novel .txt files found in {input_dir}")
    if max_passages is not None and max_passages < 1:
        raise ValueError("max_passages must be greater than zero")
    if max_passage_chars < 1:
        raise ValueError("split size must be greater than zero")

    passage_counts = {
        text_file: len(
            split_into_passages(
                text_file.read_text(encoding="utf-8-sig"),
                max_chars=max_passage_chars,
            )
        )
        for text_file in text_files
    }
    total_passages = sum(passage_counts.values())
    if max_passages is not None:
        total_passages = min(total_passages, max_passages)

    client = OpenAI(api_key=api_key, base_url=BASE_URL, timeout=60, max_retries=2)
    output_file.parent.mkdir(parents=True, exist_ok=True)
    processed = 0
    with output_file.open(
        "a" if append else "w",
        encoding="utf-8-sig" if is_csv else "utf-8",
        newline="",
    ) as output:
        csv_writer = (
            csv.DictWriter(output, fieldnames=CSV_FIELDS, lineterminator="\n")
            if is_csv
            else None
        )
        if csv_writer is not None and (not append or output_file.stat().st_size == 0):
            csv_writer.writeheader()
        with tqdm(total=total_passages, desc="Extracting passages", unit="passage") as progress:
            for text_file in text_files:
                text = text_file.read_text(encoding="utf-8-sig")
                for passage in split_into_passages(text, max_chars=max_passage_chars):
                    demons = extract_demons(client, passage)
                    for demon in demons:
                        if csv_writer is not None:
                            csv_writer.writerow(_csv_row(text_file.stem, demon, next_csv_id))
                            next_csv_id += 1
                        else:
                            output.write(
                                json.dumps(
                                    {"novel": text_file.stem, **demon},
                                    ensure_ascii=False,
                                )
                                + "\n"
                            )
                    processed += 1
                    progress.set_postfix(novel=text_file.stem, refresh=False)
                    progress.update(1)
                    if processed % 10 == 0:
                        output.flush()
                    if max_passages is not None and processed >= max_passages:
                        return processed
    return processed


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Extract demon mentions from each novel passage using OpenRouter."
    )
    parser.add_argument("--input-dir", type=Path, default=DEFAULT_INPUT_DIR)
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    parser.add_argument("--novel", help="Process only the novel with this filename stem.")
    parser.add_argument(
        "--exclude-novel",
        action="append",
        default=[],
        help="Skip a novel filename stem; may be provided more than once.",
    )
    parser.add_argument(
        "--append",
        action="store_true",
        help="Append to the existing output file instead of overwriting it.",
    )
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

    count = extract_from_directory(
        args.input_dir,
        args.output,
        max_passages=args.limit_passages,
        novel_name=args.novel,
        max_passage_chars=args.split,
        excluded_novels=set(args.exclude_novel),
        append=args.append,
    )
    print(f"Processed {count} passages; results written to {args.output}")


if __name__ == "__main__":
    main()

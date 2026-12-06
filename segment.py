import csv
import random
import re
import unicodedata
from pathlib import Path

from jiayan import WordNgramTokenizer
from opencc import OpenCC

PROJECT_ROOT = Path(__file__).resolve().parent
INPUT_DIR = PROJECT_ROOT / "texts_renamed"
USER_DICTIONARY = PROJECT_ROOT / "userdict.txt"
OUTPUT_FILE = PROJECT_ROOT / "sentences.txt"
INDEX_FILE = PROJECT_ROOT / "sentence_index.csv"
SENTENCE_ENDINGS = re.compile(r"[。！？；]+")
TARGET_WORDS = {"demon_female", "demon_male"}
TARGET_PATTERN = re.compile(
    "("
    + "|".join(
        re.escape(word) for word in sorted(TARGET_WORDS, key=len, reverse=True)
    )
    + ")"
)
VOLUME_NUMBER = "〇零一二三四五六七八九十百千万两0-9"
VOLUME_HEADER = re.compile(
    rf"^\s*(?P<volume>第[{VOLUME_NUMBER}]+卷|卷之?[{VOLUME_NUMBER}]+)\s*(?P<title>.*)\s*$"
)


def load_user_dictionary(dictionary_path: Path) -> list[str]:
    with dictionary_path.open(encoding="utf-8") as source:
        words = list(dict.fromkeys(line.strip() for line in source if line.strip()))
    if not words:
        raise ValueError(f"No words found in user dictionary: {dictionary_path}")
    return sorted(words, key=lambda word: (-len(word), word))


def convert_to_simplified(text: str, converter: OpenCC) -> str:
    return "".join(
        part if part in TARGET_WORDS else converter.convert(part)
        for part in TARGET_PATTERN.split(text)
    )


def split_volume_sections(text: str) -> tuple[list[tuple[str, str, str]], bool]:
    sections = []
    current_volume = ""
    current_title = ""
    current_lines = []
    has_volume_headers = False

    for line in text.splitlines():
        match = VOLUME_HEADER.match(line)
        if match:
            if current_lines or not sections:
                sections.append(
                    (current_volume, current_title, "\n".join(current_lines))
                )
            current_volume = match.group("volume").strip()
            current_title = match.group("title").strip(" \t　：:、")
            current_lines = []
            has_volume_headers = True
        else:
            current_lines.append(line)

    if current_lines or not sections:
        sections.append((current_volume, current_title, "\n".join(current_lines)))
    return sections, has_volume_headers


def tokenize_sentence(
    sentence: str,
    tokenizer: WordNgramTokenizer,
    user_words: set[str],
    user_word_pattern: re.Pattern[str],
) -> list[str]:
    tokens = []
    for part in user_word_pattern.split(sentence):
        if not part:
            continue
        parts = [part] if part in user_words else tokenizer.tokenize(part)
        for token in parts:
            cleaned = (
                token
                if token in TARGET_WORDS
                else "".join(
                    char
                    for char in token
                    if not unicodedata.category(char).startswith("P")
                ).strip()
            )
            if cleaned:
                tokens.append(cleaned)
    return tokens


def segment_texts(
    input_dir: Path,
    dictionary_path: Path,
    output_file: Path,
) -> list[str]:
    if not input_dir.is_dir():
        raise FileNotFoundError(f"Text directory does not exist: {input_dir}")
    text_files = sorted(input_dir.glob("*.txt"))
    if not text_files:
        raise FileNotFoundError(f"No .txt files found in {input_dir}")

    user_words = load_user_dictionary(dictionary_path)
    user_word_set = set(user_words)
    user_word_pattern = re.compile(
        "(" + "|".join(re.escape(word) for word in user_words) + ")"
    )
    tokenizer = WordNgramTokenizer()
    converter = OpenCC("t2s")
    segmented_sentences = []
    sentence_metadata = []

    for text_file in text_files:
        text = text_file.read_text(encoding="utf-8-sig")
        simplified = convert_to_simplified(text, converter)
        sections, _ = split_volume_sections(simplified)

        for volume, title, section in sections:
            section = re.sub(r"\s+", " ", section)
            for sentence in SENTENCE_ENDINGS.split(section):
                tokens = tokenize_sentence(
                    sentence,
                    tokenizer,
                    user_word_set,
                    user_word_pattern,
                )
                if len(tokens) >= 5:
                    segmented_sentences.append(" ".join(tokens))
                    sentence_metadata.append((text_file.stem, volume, title))

    output_file.parent.mkdir(parents=True, exist_ok=True)
    output_file.write_text(
        "".join(f"{sentence}\n" for sentence in segmented_sentences),
        encoding="utf-8",
    )
    index_file = output_file.with_name("sentence_index.csv")
    with index_file.open("w", encoding="utf-8", newline="") as output:
        writer = csv.writer(output)
        writer.writerow(("sentence_index", "book", "卷", "title"))
        for sentence_index, (book, volume, title) in enumerate(sentence_metadata):
            writer.writerow((sentence_index, book, volume, title))
    return segmented_sentences


def main() -> None:
    sentences = segment_texts(INPUT_DIR, USER_DICTIONARY, OUTPUT_FILE)
    matching = [
        sentence
        for sentence in sentences
        if any(word in sentence.split() for word in TARGET_WORDS)
    ]
    print(f"Wrote {len(sentences)} sentences to {OUTPUT_FILE}")
    print(f"Wrote sentence source index to {INDEX_FILE}")
    print(f"Random sample of target-containing sentences ({min(20, len(matching))}):")
    for sentence in random.sample(matching, min(20, len(matching))):
        print(sentence)


if __name__ == "__main__":
    main()

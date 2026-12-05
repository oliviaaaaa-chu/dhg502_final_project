import re
from pathlib import Path

from qhchina import load_stopwords
from qhchina.analytics.collocations import find_collocates

PROJECT_ROOT = Path(__file__).resolve().parent
SENTENCES_FILE = PROJECT_ROOT / "sentences.txt"
OUTPUT_DIR = PROJECT_ROOT / "output"
TARGET_WORDS = ["demon_female", "demon_male"]
HAN_WORD = re.compile(r"[\u3400-\u4dbf\u4e00-\u9fff\uf900-\ufaff]+")
SUPPLEMENTAL_STOPWORDS = {
    "些儿",
    "两个",
    "做个",
    "真个",
    "不能",
    "不可",
}


def load_sentences(path: Path, stopwords: set[str]) -> list[list[str]]:
    if not path.is_file():
        raise FileNotFoundError(f"Sentence file does not exist: {path}")

    with path.open(encoding="utf-8") as source:
        sentences = [
            [
                word
                for word in line.split()
                if (word in TARGET_WORDS or HAN_WORD.fullmatch(word))
                and word not in stopwords
            ]
            for line in source
        ]
    sentences = [sentence for sentence in sentences if sentence]
    if not sentences:
        raise ValueError(f"No sentences found in {path}")
    return sentences


def analyze(
    sentences: list[list[str]],
    method: str,
    horizon: int | None,
    output_name: str,
) -> None:
    results = find_collocates(
        sentences,
        TARGET_WORDS,
        method=method,
        horizon=horizon,
        measures=["log_likelihood", "logDice"],
        correction="fdr_bh",
        filters={
            "min_word_length": 2,
            "min_obs_local": 3,
            "max_adjusted_p": 0.05,
        },
        sort_by="log_dice",
        ascending=False,
    )
    if not results.empty:
        results = results.loc[results["adjusted_p_value"] < 0.05]
        results = results.sort_values("log_dice", ascending=False)

    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    output_path = OUTPUT_DIR / output_name
    results.to_csv(output_path, index=False, encoding="utf-8-sig")

    print(f"\n{output_name}: {len(results)} significant collocates")
    if results.empty:
        print("(no collocates passed the filters)")
    else:
        print(results.head(20).to_string(index=False))


def main() -> None:
    stopwords = (
        load_stopwords("zh_cl_sim")
        | load_stopwords("zh_sim")
        | SUPPLEMENTAL_STOPWORDS
    )
    sentences = load_sentences(SENTENCES_FILE, stopwords)
    analyses = [
        ("window", 5, "collocates_window_horizon_5.csv"),
        ("window", 10, "collocates_window_horizon_10.csv"),
        ("sentence", None, "collocates_sentence.csv"),
    ]
    for method, horizon, output_name in analyses:
        analyze(sentences, method, horizon, output_name)


if __name__ == "__main__":
    main()

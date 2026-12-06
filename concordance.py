import csv
from html import escape
from pathlib import Path

from qhchina.analytics.collocations import kwic

PROJECT_ROOT = Path(__file__).resolve().parent
SENTENCES_FILE = PROJECT_ROOT / "sentences.txt"
SENTENCE_INDEX_FILE = PROJECT_ROOT / "sentence_index.csv"
OUTPUT_FILE = PROJECT_ROOT / "output" / "kwic.html"
HORIZONS = ("10", "5", "window")
MAX_PASSAGES = 10

COLLOCATES = {
    "demon_female": (
        "裊娜",
        "哀哭",
        "粉黛'",
        "诡计",
        "碧云''",
        "粉面",
        "朱唇",
        "宫闱",
        "佳丽",
        "佳客",
        "缠头",
        "嫣然",
        "容貌",
        "风流",
        "青衣",
        "",
    ),
    "demon_male": (
        "鞍辔",
        "雕鞍",
        "九霄",
        "菩萨",
        "太子",
        "观音",
        "袈裟",
        "观世音",
        "长枪",
        "金绳",
        "念佛",
    ),
}

INDEX_COLUMN_NAMES = ("sentence_index", "doc_index", "index", "句序", "句子序号")
VOLUME_COLUMN_NAMES = ("卷", "卷号", "卷数", "volume")
TITLE_COLUMN_NAMES = ("title", "标题", "篇名", "章名", "卷名")
BOOK_COLUMN_NAMES = ("book", "novel", "作品", "書名", "书名")


def load_sentences(path: Path) -> list[list[str]]:
    if not path.is_file():
        raise FileNotFoundError(f"Sentence file does not exist: {path}")
    with path.open(encoding="utf-8") as source:
        sentences = [line.split() for line in source if line.strip()]
    if not sentences:
        raise ValueError(f"No sentences found in {path}")
    return sentences


def find_column(fieldnames: list[str], names: tuple[str, ...]) -> str | None:
    columns = {field.strip().casefold(): field for field in fieldnames}
    return next(
        (columns[name.casefold()] for name in names if name.casefold() in columns),
        None,
    )


def load_sentence_index(path: Path) -> dict[int, tuple[str, str, str]]:
    if not path.is_file():
        return {}

    with path.open(encoding="utf-8-sig", newline="") as source:
        reader = csv.DictReader(source)
        if not reader.fieldnames:
            raise ValueError(f"Sentence index has no header: {path}")

        volume_column = find_column(reader.fieldnames, VOLUME_COLUMN_NAMES)
        title_column = find_column(reader.fieldnames, TITLE_COLUMN_NAMES)
        if volume_column is None or title_column is None:
            raise ValueError(
                f"{path} must contain a 卷/volume column and a title/标题 column"
            )
        book_column = find_column(reader.fieldnames, BOOK_COLUMN_NAMES)
        index_column = find_column(reader.fieldnames, INDEX_COLUMN_NAMES)
        rows = list(reader)

    indexed_rows = []
    for row_number, row in enumerate(rows):
        if index_column is None:
            sentence_index = row_number
        else:
            try:
                sentence_index = int(row[index_column])
            except (TypeError, ValueError) as error:
                raise ValueError(
                    f"Invalid sentence index on row {row_number + 2} of {path}"
                ) from error
        indexed_rows.append((sentence_index, row))

    indices = [sentence_index for sentence_index, _ in indexed_rows]
    if indices == list(range(1, len(indices) + 1)):
        indexed_rows = [
            (sentence_index - 1, row) for sentence_index, row in indexed_rows
        ]

    metadata = {}
    for sentence_index, row in indexed_rows:
        metadata[sentence_index] = (
            (row.get(book_column) or "").strip() if book_column else "",
            (row.get(volume_column) or "").strip(),
            (row.get(title_column) or "").strip(),
        )
    return metadata


def clean_collocates(words: tuple[str, ...]) -> list[str]:
    cleaned = (word.strip().strip("'\"") for word in words)
    return list(dict.fromkeys(word for word in cleaned if word))


def collect_matches(
    sentences: list[list[str]],
    metadata: dict[int, tuple[str, str, str]],
) -> list[dict[str, str]]:
    matches = []
    window_horizon = max(map(len, sentences), default=0)
    for horizon in HORIZONS:
        token_horizon = window_horizon if horizon == "window" else int(horizon)
        for target, collocates in COLLOCATES.items():
            rows = kwic(
                sentences,
                target=target,
                horizon=token_horizon,
                sort_by="position",
                separator="",
                return_type="list",
                max_sentence_length=None,
            )
            words = clean_collocates(collocates)
            for collocate in words:
                seen_sentences = set()
                passage_count = 0
                for row in rows:
                    context = row["left_tokens"] + row["right_tokens"]
                    sentence_index = row["doc_index"]
                    if collocate not in context or sentence_index in seen_sentences:
                        continue
                    seen_sentences.add(sentence_index)
                    book, volume, title = metadata.get(sentence_index, ("", "", ""))
                    matches.append(
                        {
                            "horizon": horizon,
                            "target": target,
                            "collocate": collocate,
                            "left": row["left"],
                            "node": row["node"],
                            "right": row["right"],
                            "book": book,
                            "volume": volume,
                            "title": title,
                        }
                    )
                    passage_count += 1
                    if passage_count >= MAX_PASSAGES:
                        break
    return matches


def build_html(matches: list[dict[str, str]]) -> str:
    table_rows = []
    for match in matches:
        table_rows.append(
            f"<tr data-horizon=\"{escape(match['horizon'])}\" "
            f"data-target=\"{escape(match['target'])}\" "
            f"data-book=\"{escape(match['book'], quote=True)}\">"
            f"<td>{escape(match['target'])}</td>"
            f"<td>{escape(match['collocate'])}</td>"
            f"<td class=\"context\">{escape(match['left'])}"
            f"<strong>{escape(match['node'])}</strong>{escape(match['right'])}</td>"
            "</tr>"
        )

    return f"""<!doctype html>
<html lang="zh-Hans">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Demon concordance</title>
  <style>
    body {{ margin: 2rem auto; padding: 0 1rem; max-width: 1200px; font-family: sans-serif; }}
    .controls {{ display: flex; flex-wrap: wrap; gap: 1rem; margin: 1.25rem 0; }}
    label {{ display: grid; gap: .35rem; }}
    select {{ min-width: 12rem; padding: .5rem; font: inherit; }}
    #row-count {{ margin: .75rem 0; }}
    .collocation-group {{ margin: 1.25rem 0; border: 1px solid #d8d2c8; border-radius: .5rem; overflow: hidden; }}
    .collocation-heading {{ display: flex; flex-wrap: wrap; align-items: baseline; gap: .5rem 1rem; padding: .75rem 1rem; background: #f3f0eb; }}
    .collocation-heading h2 {{ margin: 0; font-size: 1.1rem; }}
    .collocation-meta {{ color: #5b554d; font-size: .9rem; }}
    .kwic-headings, .kwic-row {{ display: grid; grid-template-columns: minmax(0, 1fr) max-content minmax(0, 1fr); gap: 1rem; align-items: start; padding: .65rem 1rem; }}
    .kwic-headings {{ color: #5b554d; font-size: .8rem; font-weight: 700; text-transform: uppercase; letter-spacing: .04em; }}
    .kwic-row {{ border-top: 1px solid #e5e1db; line-height: 1.8; }}
    .left-context {{ text-align: right; }}
    .target-token {{ padding: .1rem .35rem; border-radius: .2rem; background: #f8d7da; color: #842029; font-weight: 700; }}
    .collocate-highlight {{ background: #fff0a8; color: #493800; }}
    .book-source {{ grid-column: 1 / -1; color: #5b554d; font-size: .85rem; text-align: right; }}
    @media (max-width: 600px) {{
      .kwic-headings, .kwic-row {{ grid-template-columns: minmax(0, 1fr) max-content minmax(0, 1fr); gap: .5rem; padding-right: .65rem; padding-left: .65rem; }}
      .kwic-row {{ font-size: .9rem; }}
    }}
  </style>
</head>
<body>
  <h1>Demon concordance</h1>
  <p>Up to {MAX_PASSAGES} passages per target and collocate for each horizon.</p>
  <div class="controls">
    <label for="horizon-select">Context horizon
      <select id="horizon-select">
        <option value="10">Horizon = 10</option>
        <option value="5">Horizon = 5</option>
        <option value="window">Horizon = window (full sentence)</option>
      </select>
    </label>
    <label for="target-select">Demon gender
      <select id="target-select">
        <option value="both">Both</option>
        <option value="demon_female">Female demons</option>
        <option value="demon_male">Male demons</option>
      </select>
    </label>
  </div>
  <p id="row-count" aria-live="polite"></p>
  <div id="kwic-results"></div>
  <table hidden aria-hidden="true">
    <thead><tr><th scope="col">Target</th><th scope="col">Collocate</th><th scope="col">Passage</th></tr></thead>
    <tbody id="results">{"".join(table_rows)}</tbody>
  </table>
  <script>
    const horizonSelect = document.getElementById("horizon-select");
    const targetSelect = document.getElementById("target-select");
    const rows = [...document.querySelectorAll("#results tr")];
    const rowCount = document.getElementById("row-count");
    const resultsContainer = document.getElementById("kwic-results");
    const groups = new Map();

    function appendHighlightedText(container, text, collocate) {{
      let offset = 0;
      let match = text.indexOf(collocate, offset);
      while (match !== -1) {{
        container.append(document.createTextNode(text.slice(offset, match)));
        const highlight = document.createElement("mark");
        highlight.className = "collocate-highlight";
        highlight.textContent = collocate;
        container.append(highlight);
        offset = match + collocate.length;
        match = text.indexOf(collocate, offset);
      }}
      container.append(document.createTextNode(text.slice(offset)));
    }}

    for (const row of rows) {{
      const target = row.cells[0].textContent;
      const collocate = row.cells[1].textContent;
      const key = JSON.stringify([row.dataset.horizon, target, collocate]);
      let group = groups.get(key);

      if (!group) {{
        group = document.createElement("section");
        group.className = "collocation-group";
        group.dataset.horizon = row.dataset.horizon;
        group.dataset.target = row.dataset.target;

        const heading = document.createElement("header");
        heading.className = "collocation-heading";
        const title = document.createElement("h2");
        title.textContent = collocate;
        const meta = document.createElement("span");
        const targetLabel = target === "demon_female" ? "Female demons" : "Male demons";
        meta.className = "collocation-meta";
        meta.textContent = `${{targetLabel}} · Horizon ${{row.dataset.horizon}}`;
        heading.append(title, meta);

        const columnHeadings = document.createElement("div");
        columnHeadings.className = "kwic-headings";
        for (const label of ["Left window", "Target", "Right window"]) {{
          const columnHeading = document.createElement("span");
          columnHeading.textContent = label;
          columnHeadings.append(columnHeading);
        }}

        const passages = document.createElement("div");
        passages.className = "kwic-passages";
        group.append(heading, columnHeadings, passages);
        resultsContainer.append(group);
        groups.set(key, group);
      }}

      const targetMarker = row.cells[2].querySelector("strong");
      if (!targetMarker) {{
        throw new Error(`Missing target marker for ${{target}} and collocate ${{collocate}}`);
      }}

      const beforeTarget = document.createRange();
      beforeTarget.selectNodeContents(row.cells[2]);
      beforeTarget.setEndBefore(targetMarker);
      const afterTarget = document.createRange();
      afterTarget.selectNodeContents(row.cells[2]);
      afterTarget.setStartAfter(targetMarker);

      const passage = document.createElement("div");
      passage.className = "kwic-row";
      const left = document.createElement("span");
      left.className = "left-context";
      appendHighlightedText(left, beforeTarget.toString(), collocate);
      const targetColumn = document.createElement("span");
      const targetToken = document.createElement("strong");
      targetToken.className = "target-token";
      targetToken.textContent = targetMarker.textContent;
      targetColumn.append(targetToken);
      const right = document.createElement("span");
      right.className = "right-context";
      appendHighlightedText(right, afterTarget.toString(), collocate);
      const book = document.createElement("span");
      book.className = "book-source";
      book.textContent = `Book: ${{row.dataset.book || "Unknown book"}}`;
      passage.append(left, targetColumn, right, book);
      group.querySelector(".kwic-passages").append(passage);
    }}

    function filterRows() {{
      let visible = 0;
      for (const group of groups.values()) {{
        const matchesHorizon = group.dataset.horizon === horizonSelect.value;
        const matchesTarget = targetSelect.value === "both"
          || group.dataset.target === targetSelect.value;
        group.hidden = !(matchesHorizon && matchesTarget);
        if (!group.hidden) {{
          visible += group.querySelectorAll(".kwic-row").length;
        }}
      }}
      rowCount.textContent = `${{visible}} passages`;
    }}

    horizonSelect.addEventListener("change", filterRows);
    targetSelect.addEventListener("change", filterRows);
    filterRows();
  </script>
</body>
</html>
"""


def main() -> None:
    sentences = load_sentences(SENTENCES_FILE)
    metadata = load_sentence_index(SENTENCE_INDEX_FILE)
    matches = collect_matches(sentences, metadata)
    OUTPUT_FILE.parent.mkdir(parents=True, exist_ok=True)
    OUTPUT_FILE.write_text(
        build_html(matches),
        encoding="utf-8",
    )
    print(f"Wrote {len(matches)} concordance lines to {OUTPUT_FILE}")


if __name__ == "__main__":
    main()

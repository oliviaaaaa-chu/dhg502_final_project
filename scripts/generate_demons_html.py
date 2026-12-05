#!/usr/bin/env python3
"""Generate a standalone searchable HTML catalog from outputs/demons.csv."""

import argparse
import csv
import json
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
DEFAULT_INPUT = PROJECT_ROOT / "outputs" / "demons.csv"
DEFAULT_OUTPUT = PROJECT_ROOT / "outputs" / "demons.html"
EXPECTED_FIELDS = [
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

HTML_TEMPLATE = """<!doctype html>
<html lang="zh-Hant">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <meta name="description" content="古典文學妖怪資料庫，可搜尋、篩選並查看角色資料與來源。">
  <title>古典文學妖怪資料庫</title>
  <style>
    :root {
      color-scheme: light;
      font-family: system-ui, -apple-system, "Noto Sans TC", "PingFang TC", sans-serif;
      color: #24211d;
      background: #f5f2ec;
    }
    * { box-sizing: border-box; }
    body { margin: 0; }
    header {
      padding: 2rem clamp(1rem, 5vw, 4rem);
      color: #fffaf0;
      background: #342d28;
    }
    header h1 { margin: 0 0 .45rem; font-size: clamp(1.7rem, 4vw, 2.5rem); }
    header p { margin: 0; color: #e0d6c9; }
    main { max-width: 1500px; margin: auto; padding: 1.5rem clamp(.75rem, 3vw, 2rem) 3rem; }
    .toolbar {
      display: grid;
      grid-template-columns: minmax(220px, 2fr) repeat(4, minmax(145px, 1fr)) auto;
      gap: .75rem;
      align-items: end;
      padding: 1rem;
      margin-bottom: 1rem;
      border: 1px solid #e4ddd2;
      border-radius: 12px;
      background: #fff;
    }
    label { display: grid; gap: .35rem; color: #60574f; font-size: .85rem; }
    input, select, button {
      min-height: 42px;
      padding: .55rem .7rem;
      border: 1px solid #cfc6ba;
      border-radius: 7px;
      background: #fff;
      color: inherit;
      font: inherit;
    }
    button { cursor: pointer; background: #eee8df; }
    button:hover { background: #e2d9cd; }
    #result-count { margin: 1rem .25rem; color: #60574f; font-size: .95rem; }
    .table-wrap {
      overflow: auto;
      border: 1px solid #e4ddd2;
      border-radius: 12px;
      background: #fff;
    }
    table { width: 100%; border-collapse: collapse; min-width: 900px; }
    th, td { padding: .75rem .8rem; border-bottom: 1px solid #eee9e2; text-align: left; vertical-align: top; }
    th { position: sticky; top: 0; z-index: 1; background: #eee8df; color: #51483f; white-space: nowrap; }
    tbody tr:hover { background: #fcfaf6; }
    td.id { color: #756a5e; font-variant-numeric: tabular-nums; }
    td.name { min-width: 140px; font-weight: 650; }
    td.source { min-width: 150px; }
    td.ending { min-width: 220px; max-width: 420px; line-height: 1.45; }
    td.details-cell { min-width: 110px; }
    details summary { color: #755334; cursor: pointer; white-space: nowrap; }
    .detail-grid {
      display: grid;
      grid-template-columns: repeat(2, minmax(220px, 1fr));
      gap: .8rem 1.2rem;
      min-width: min(700px, 75vw);
      padding: .8rem;
      margin-top: .5rem;
      border: 1px solid #e7dfd4;
      border-radius: 8px;
      background: #fffdf9;
      white-space: normal;
    }
    .detail-grid div { overflow-wrap: anywhere; }
    .detail-grid dt { margin-bottom: .2rem; color: #756a5e; font-size: .8rem; }
    .detail-grid dd { margin: 0; line-height: 1.55; }
    a { color: #805226; }
    .empty { padding: 2.5rem; color: #756a5e; text-align: center; }
    @media (max-width: 1000px) {
      .toolbar { grid-template-columns: repeat(3, minmax(140px, 1fr)); }
    }
    @media (max-width: 600px) {
      .toolbar { grid-template-columns: 1fr 1fr; }
      .toolbar label:first-child { grid-column: 1 / -1; }
      .detail-grid { grid-template-columns: 1fr; min-width: 250px; }
    }
  </style>
</head>
<body>
  <header>
    <h1>古典文學妖怪資料庫</h1>
    <p>瀏覽、搜尋與篩選《demons.csv》收錄的妖怪及相關資料</p>
  </header>
  <main>
    <section class="toolbar" aria-label="搜尋及篩選">
      <label>搜尋
        <input id="search" type="search" placeholder="搜尋名稱、描述、能力、來源……" autocomplete="off">
      </label>
      <label>出處
        <select id="source"><option value="">全部作品</option></select>
      </label>
      <label>類別
        <select id="category"><option value="">全部類別</option></select>
      </label>
      <label>宗教歸屬
        <select id="religion"><option value="">全部</option></select>
      </label>
      <label>性別
        <select id="gender"><option value="">全部</option></select>
      </label>
      <button id="clear" type="button">清除篩選</button>
    </section>
    <p id="result-count" aria-live="polite"></p>
    <div class="table-wrap">
      <table>
        <thead>
          <tr>
            <th scope="col">ID</th>
            <th scope="col">名稱</th>
            <th scope="col">出處</th>
            <th scope="col">類別</th>
            <th scope="col">性別</th>
            <th scope="col">結局</th>
            <th scope="col">宗教歸屬</th>
            <th scope="col">所屬神祇／靠山</th>
            <th scope="col">完整資料</th>
          </tr>
        </thead>
        <tbody id="results"></tbody>
      </table>
    </div>
  </main>
  <script id="demon-data" type="application/json">__DATA__</script>
  <script>
    const demons = JSON.parse(document.getElementById("demon-data").textContent);
    const labels = {
      id: "ID",
      source_text: "出處",
      entity: "實體類型",
      name: "名稱",
      category: "類別",
      description: "描述",
      weapon: "武器",
      magic: "法術／能力",
      ending: "結局",
      gender: "性別",
      religious_affiliation: "宗教歸屬",
      deity_patron: "所屬神祇／靠山",
      research_source: "來源網址"
    };
    const genderLabels = { female: "女", male: "男", unknown: "未知" };
    const categoryLabels = { "妖": "妖", "魔": "魔", "鬼": "鬼", "怪": "怪" };
    const fields = Object.keys(labels);
    const searchInput = document.getElementById("search");
    const selectors = {
      source: document.getElementById("source"),
      category: document.getElementById("category"),
      religion: document.getElementById("religion"),
      gender: document.getElementById("gender")
    };
    const tbody = document.getElementById("results");

    function addOptions(select, values, format = value => value, blankLabel = "") {
      if (blankLabel) {
        const blank = document.createElement("option");
        blank.value = "__blank__";
        blank.textContent = blankLabel;
        select.append(blank);
      }
      for (const value of values) {
        const option = document.createElement("option");
        option.value = value;
        option.textContent = format(value);
        select.append(option);
      }
    }

    const uniqueSorted = field => [...new Set(demons.map(row => row[field]).filter(Boolean))]
      .sort((a, b) => a.localeCompare(b, "zh-Hant"));
    addOptions(selectors.source, uniqueSorted("source_text"));
    addOptions(selectors.category, uniqueSorted("category"), value => categoryLabels[value] || value);
    addOptions(selectors.religion, uniqueSorted("religious_affiliation"), value => value, "未填");
    addOptions(selectors.gender, uniqueSorted("gender"), value => genderLabels[value] || value);

    function appendTextCell(row, value, className = "") {
      const cell = document.createElement("td");
      if (className) cell.className = className;
      cell.textContent = value || "—";
      row.append(cell);
    }

    function appendSourceLinks(container, value) {
      const urls = value.split(";").map(url => url.trim()).filter(Boolean);
      if (!urls.length) {
        container.textContent = "—";
        return;
      }
      urls.forEach((url, index) => {
        if (index) container.append(document.createTextNode("、"));
        if (!/^https?:\\/\\//i.test(url)) {
          container.append(document.createTextNode(url));
          return;
        }
        const link = document.createElement("a");
        link.href = url;
        link.target = "_blank";
        link.rel = "noopener noreferrer";
        link.textContent = `來源 ${index + 1}`;
        container.append(link);
      });
    }

    function renderDetails(demon) {
      const details = document.createElement("details");
      const summary = document.createElement("summary");
      summary.textContent = "查看";
      details.append(summary);
      const dl = document.createElement("dl");
      dl.className = "detail-grid";
      for (const field of fields) {
        const wrapper = document.createElement("div");
        const term = document.createElement("dt");
        term.textContent = labels[field];
        const description = document.createElement("dd");
        if (field === "research_source") {
          appendSourceLinks(description, demon[field] || "");
        } else {
          description.textContent = field === "gender"
            ? (genderLabels[demon[field]] || demon[field] || "—")
            : (demon[field] || "—");
        }
        wrapper.append(term, description);
        dl.append(wrapper);
      }
      details.append(dl);
      return details;
    }

    function matches(demon, query) {
      const searchMatch = !query || fields.some(field =>
        String(demon[field] || "").toLocaleLowerCase().includes(query)
      );
      const sourceMatch = !selectors.source.value || demon.source_text === selectors.source.value;
      const categoryMatch = !selectors.category.value || demon.category === selectors.category.value;
      const religionMatch = !selectors.religion.value ||
        (selectors.religion.value === "__blank__"
          ? !demon.religious_affiliation
          : demon.religious_affiliation === selectors.religion.value);
      const genderMatch = !selectors.gender.value || demon.gender === selectors.gender.value;
      return searchMatch && sourceMatch && categoryMatch && religionMatch && genderMatch;
    }

    function render() {
      const query = searchInput.value.trim().toLocaleLowerCase();
      const filtered = demons.filter(demon => matches(demon, query));
      const fragment = document.createDocumentFragment();
      for (const demon of filtered) {
        const row = document.createElement("tr");
        appendTextCell(row, demon.id, "id");
        appendTextCell(row, demon.name, "name");
        appendTextCell(row, demon.source_text, "source");
        appendTextCell(row, categoryLabels[demon.category] || demon.category);
        appendTextCell(row, genderLabels[demon.gender] || demon.gender);
        appendTextCell(row, demon.ending, "ending");
        appendTextCell(row, demon.religious_affiliation);
        appendTextCell(row, demon.deity_patron);
        const detailsCell = document.createElement("td");
        detailsCell.className = "details-cell";
        detailsCell.append(renderDetails(demon));
        row.append(detailsCell);
        fragment.append(row);
      }
      if (!filtered.length) {
        const row = document.createElement("tr");
        const cell = document.createElement("td");
        cell.colSpan = 9;
        cell.className = "empty";
        cell.textContent = "沒有符合條件的資料。";
        row.append(cell);
        fragment.append(row);
      }
      tbody.replaceChildren(fragment);
      document.getElementById("result-count").textContent =
        `顯示 ${filtered.length} / ${demons.length} 筆`;
    }

    searchInput.addEventListener("input", render);
    Object.values(selectors).forEach(select => select.addEventListener("change", render));
    document.getElementById("clear").addEventListener("click", () => {
      searchInput.value = "";
      Object.values(selectors).forEach(select => { select.value = ""; });
      render();
    });
    render();
  </script>
</body>
</html>
"""


def load_records(input_file: Path) -> list[dict[str, str]]:
    with input_file.open(encoding="utf-8-sig", newline="") as source:
        reader = csv.DictReader(source)
        if reader.fieldnames != EXPECTED_FIELDS:
            raise ValueError(f"{input_file} has an unexpected CSV header")
        return list(reader)


def generate_html(records: list[dict[str, str]]) -> str:
    data = json.dumps(records, ensure_ascii=False, separators=(",", ":"))
    data = data.replace("&", "\\u0026").replace("<", "\\u003c").replace(">", "\\u003e")
    return HTML_TEMPLATE.replace("__DATA__", data)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", type=Path, default=DEFAULT_INPUT)
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    args = parser.parse_args()

    records = load_records(args.input)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(generate_html(records), encoding="utf-8")
    print(f"Wrote {len(records)} records to {args.output}")


if __name__ == "__main__":
    main()

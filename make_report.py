import csv
import json
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent
INPUT_DIR = PROJECT_ROOT / "output"
OUTPUT_FILE = INPUT_DIR / "results.html"
REQUIRED_FIELDS = {"log_dice", "log_likelihood"}
RUN_LABELS = {
    "collocates_window_horizon_5": "Window (horizon 5)",
    "collocates_window_horizon_10": "Window (horizon 10)",
    "collocates_sentence": "Sentence",
}

HTML_TEMPLATE = """<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Demon collocates</title>
  <style>
    :root {
      color-scheme: light;
      font-family: system-ui, -apple-system, "Noto Sans", sans-serif;
      color: #24211d;
      background: #f5f2ec;
    }
    * { box-sizing: border-box; }
    body { margin: 0; }
    header {
      padding: 1.5rem clamp(1rem, 5vw, 4rem);
      color: #fffaf0;
      background: #342d28;
    }
    header h1 { margin: 0 0 .4rem; }
    header p { margin: 0; color: #e0d6c9; }
    main { max-width: 1500px; margin: auto; padding: 1.5rem clamp(.75rem, 3vw, 2rem); }
    .controls {
      display: grid;
      grid-template-columns: repeat(auto-fit, minmax(230px, 1fr));
      gap: .75rem;
      margin-bottom: 1rem;
    }
    label { display: grid; gap: .4rem; color: #60574f; }
    select {
      min-height: 42px;
      padding: .55rem .7rem;
      border: 1px solid #cfc6ba;
      border-radius: 7px;
      background: #fff;
      color: inherit;
      font: inherit;
    }
    #row-count { margin: 1rem .25rem; color: #60574f; }
    .table-wrap {
      overflow: auto;
      border: 1px solid #e4ddd2;
      border-radius: 12px;
      background: #fff;
    }
    table { width: 100%; border-collapse: collapse; min-width: 850px; }
    th, td {
      padding: .7rem .8rem;
      border-bottom: 1px solid #eee9e2;
      text-align: left;
      white-space: nowrap;
    }
    th { position: sticky; top: 0; z-index: 1; background: #eee8df; color: #51483f; }
    th button {
      padding: 0;
      border: 0;
      background: transparent;
      color: inherit;
      font: inherit;
      font-weight: 700;
      cursor: pointer;
    }
    th button:hover { text-decoration: underline; }
    tbody tr:hover { background: #fcfaf6; }
    td.numeric { font-variant-numeric: tabular-nums; }
    @media (max-width: 600px) {
      table { min-width: 700px; }
    }
  </style>
</head>
<body>
  <header>
    <h1>Demon collocates</h1>
    <p>Choose an analysis run. Click a column heading to sort; click it again to reverse the order.</p>
  </header>
  <main>
    <div class="controls">
      <label for="run-select">Analysis run
        <select id="run-select"></select>
      </label>
      <label for="target-select">Target demon
        <select id="target-select">
          <option value="all">Female and male demons</option>
          <option value="demon_female">Female demon</option>
          <option value="demon_male">Male demon</option>
        </select>
      </label>
    </div>
    <p id="row-count" aria-live="polite"></p>
    <div class="table-wrap">
      <table>
        <caption id="table-caption"></caption>
        <thead id="table-head"></thead>
        <tbody id="table-body"></tbody>
      </table>
    </div>
  </main>
  <script id="run-data" type="application/json">__DATA__</script>
  <script>
    const runs = JSON.parse(document.getElementById("run-data").textContent);
    const runSelect = document.getElementById("run-select");
    const targetSelect = document.getElementById("target-select");
    const tableHead = document.getElementById("table-head");
    const tableBody = document.getElementById("table-body");
    const rowCount = document.getElementById("row-count");
    const tableCaption = document.getElementById("table-caption");
    const numericFields = new Set([
      "exp_local", "obs_local", "ratio_local", "obs_global",
      "p_value", "log_likelihood", "log_dice", "adjusted_p_value"
    ]);
    let sortField = "log_dice";
    let sortDirection = -1;

    for (const [index, run] of runs.entries()) {
      const option = document.createElement("option");
      option.value = String(index);
      option.textContent = run.label;
      runSelect.append(option);
    }

    function compareValues(left, right, field) {
      const a = left ?? "";
      const b = right ?? "";
      if (numericFields.has(field)) {
        return (Number(a) - Number(b)) * sortDirection;
      }
      return String(a).localeCompare(String(b), "zh-Hans", {
        numeric: true,
        sensitivity: "base"
      }) * sortDirection;
    }

    function render() {
      const run = runs[Number(runSelect.value)];
      if (!run) return;
      if (!run.fields.includes(sortField)) sortField = run.fields[0];
      const target = targetSelect.value;
      const targetLabel = target === "all"
        ? "female and male demons"
        : target === "demon_female" ? "female demon" : "male demon";
      tableCaption.textContent = `${run.label} — ${targetLabel}`;
      tableHead.replaceChildren();
      tableBody.replaceChildren();

      const headerRow = document.createElement("tr");
      for (const field of run.fields) {
        const heading = document.createElement("th");
        heading.scope = "col";
        heading.setAttribute(
          "aria-sort",
          field === sortField
            ? (sortDirection === 1 ? "ascending" : "descending")
            : "none"
        );
        const button = document.createElement("button");
        button.type = "button";
        button.dataset.sort = field;
        const arrow = field === sortField ? (sortDirection === 1 ? " ▲" : " ▼") : "";
        button.textContent = field + arrow;
        heading.append(button);
        headerRow.append(heading);
      }
      tableHead.append(headerRow);

      const matchingRows = target === "all"
        ? run.rows
        : run.rows.filter(row => row.target === target);
      const rows = [...matchingRows].sort(
        (left, right) => compareValues(left[sortField], right[sortField], sortField)
      );
      for (const values of rows) {
        const row = document.createElement("tr");
        for (const field of run.fields) {
          const cell = document.createElement("td");
          cell.textContent = values[field] ?? "";
          if (numericFields.has(field)) cell.className = "numeric";
          row.append(cell);
        }
        tableBody.append(row);
      }
      rowCount.textContent = `${rows.length} collocates`;
    }

    tableHead.addEventListener("click", event => {
      const button = event.target.closest("button[data-sort]");
      if (!button) return;
      const field = button.dataset.sort;
      if (field === sortField) {
        sortDirection *= -1;
      } else {
        sortField = field;
        sortDirection = -1;
      }
      render();
    });
    runSelect.addEventListener("change", render);
    targetSelect.addEventListener("change", render);
    render();
  </script>
</body>
</html>
"""


def load_runs(input_dir: Path) -> list[dict[str, object]]:
    if not input_dir.is_dir():
        raise FileNotFoundError(f"Collocate directory does not exist: {input_dir}")

    csv_files = sorted(input_dir.glob("*.csv"))
    if not csv_files:
        raise FileNotFoundError(f"No collocate CSV files found in {input_dir}")

    runs = []
    for csv_file in csv_files:
        with csv_file.open(encoding="utf-8-sig", newline="") as source:
            reader = csv.DictReader(source)
            if not reader.fieldnames:
                raise ValueError(f"CSV has no header: {csv_file}")
            missing_fields = REQUIRED_FIELDS.difference(reader.fieldnames)
            if missing_fields:
                raise ValueError(
                    f"{csv_file} is missing required columns: {sorted(missing_fields)}"
                )
            rows = list(reader)
        runs.append(
            {
                "label": RUN_LABELS.get(
                    csv_file.stem, csv_file.stem.replace("_", " ").title()
                ),
                "fields": reader.fieldnames,
                "rows": rows,
            }
        )
    return runs


def serialize_for_html(data: list[dict[str, object]]) -> str:
    serialized = json.dumps(data, ensure_ascii=False)
    return (
        serialized.replace("&", "\\u0026")
        .replace("<", "\\u003c")
        .replace(">", "\\u003e")
        .replace("\u2028", "\\u2028")
        .replace("\u2029", "\\u2029")
    )


def build_report(input_dir: Path, output_file: Path) -> int:
    runs = load_runs(input_dir)
    report = HTML_TEMPLATE.replace("__DATA__", serialize_for_html(runs))
    output_file.parent.mkdir(parents=True, exist_ok=True)
    output_file.write_text(report, encoding="utf-8")
    return len(runs)


def main() -> None:
    run_count = build_report(INPUT_DIR, OUTPUT_FILE)
    print(f"Built {run_count} analysis views in {OUTPUT_FILE}")


if __name__ == "__main__":
    main()

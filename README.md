# dhg502_final_project_texting

## Demon extraction pipeline

The scripts split each novel in `texts/` into paragraphs (splitting oversized
paragraphs into passages of at most 500 characters by default), send each passage to OpenRouter using the
OpenAI Python client, display passage-level progress with `tqdm`, and
deduplicate results by novel and name.

1. Install dependencies: `python -m pip install -r requirements.txt`
2. Set `OPENAI_API_KEY` in the ignored `.env` file or in the environment. The
   key is read locally and is not stored in the scripts.
3. Extract mentions from every `.txt` file in `texts/` to a CSV:
   `python scripts/extract_demons.py`
   This writes `outputs/demons.csv` with `id` (sequential row number),
   `source_text` (filename without `.txt`), `entity`, `name`, `category`,
   `description`, `weapon`, `magic`, `ending`, `gender`,
   `religious_affiliation`, `deity_patron`, and `research_source` columns.
   `religious_affiliation` uses `佛教`, `道教`, or `無歸屬／獨立` when supported.
   Use `無歸屬／獨立` only when the source depicts an independently acting
   entity without a Buddhist or Taoist affiliation; a blank value alone is not
   evidence of no affiliation.
   `deity_patron` identifies a specific associated deity or master, and
   `research_source` stores supporting URLs. Unverified values are left blank.
   `category` is one of `妖`, `魔`, `鬼`, or `怪`. This direct extraction CSV contains passage-level mentions; details
   not supported by a passage are left blank. Use `run_pipeline.py` for the
   deduplicated CSV.
   To continue an existing CSV while skipping novels already processed, pass
   `--append` and repeat `--exclude-novel` for each completed filename stem.
   The existing CSV must use the current header; start a new output file when
   continuing from a CSV created with the older schema.
   For example:
   `python scripts/extract_demons.py --append --exclude-novel 三寶太監下西洋 --exclude-novel 三遂平妖傳 --exclude-novel 四遊記`
   Generate a standalone searchable HTML catalog from the CSV with:
   `python scripts/generate_demons_html.py`
   This writes `outputs/demons.html`, which can be opened directly in a browser.
4. Smoke test a few passages:
   `python scripts/run_pipeline.py --novel 西遊記 --limit-passages 3`
5. Process all novels:
   `python scripts/run_pipeline.py`

Set `--split` to change the passage size, for example
`python scripts/run_pipeline.py --split 800`.

`run_pipeline.py` writes `outputs/demon_mentions.jsonl` (passage-level mentions),
`outputs/demons.json` (deduplicated list), and `outputs/demons.csv` (one
deduplicated row per character). These include the category, description,
weapons, magic or abilities, ending when the text states it, and gender
(`female`, `male`, or `unknown`). The extractor distinguishes 妖 (cultivated
spirits), 魔 (malevolent disruptive forces), 鬼 (souls of the dead), and 怪
(anomalous beings), and excludes immortals, deities, Buddhas, and bodhisattvas.
Unstated weapons, abilities, or endings are left blank rather than inferred.
API usage may incur costs; use `--limit-passages` to keep test runs small.

## Prepare texts for collocation analysis

Create `texts_renamed/` copies with female and male demon names replaced by
`demon_female` and `demon_male`. Entries with unknown gender are left unchanged.
The pipeline output `outputs/demons.csv` is used by default. Another CSV or JSON
file with demon names and gender can be supplied instead:

`python scripts/rename_demons.py --demons path/to/demons.csv`

### Segment texts for collocation analysis

Jiayan's KenLM dependency does not currently build on Python 3.14. Use Python
3.13 or earlier to install the dependencies with
`python -m pip install -r requirements.txt`.

Put one word per line in `userdict.txt`. It includes `demon_female`,
`demon_male`, related demon names, and titles to keep them together during
tokenization.

After creating `texts_renamed/`, run `python3.12 segment.py`, or run
`python segment.py` from the Python 3.13-or-earlier environment where the
dependencies are installed. It converts the text to simplified Chinese with
OpenCC, splits on Chinese sentence-ending punctuation, segments with Jiayan,
removes punctuation, drops sentences shorter than five words, and writes
`sentences.txt`. It also writes `sentence_index.csv`, aligning every sentence
with its source book and, when available, its volume and title. The script
prints up to 20 randomly selected sentences containing either target label for
a visual check.

### Find demon collocates

Run `python collocates.py` to analyze `sentences.txt` with qhchina's classical
and general simplified Chinese stopword lists, plus a small project-specific
supplement for colloquial forms absent from both. Non-Han tokens are excluded
from the analysis, except for the two demon labels. It writes results for
window horizons 5 and 10 and sentence-level co-occurrence to separate CSVs in
`output/`, and prints the top 20 collocates for each run. The script uses
`demon_female` (the label present in the corpus) and `demon_male` as targets.

Run `python make_report.py` to combine the CSVs in `output/` into
`output/results.html`. Use the dropdown to switch runs and click any column
heading to sort the table. The target dropdown filters the table to female
demons, male demons, or both.

Run `python concordance.py` to generate `output/kwic.html` with selectors for
context horizons of 10 tokens, 5 tokens, or the full sentence, and for female,
male, or both demon targets. It includes up to 10 passages per target/collocate
pair for each horizon and labels each passage with its source book.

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
   This writes `outputs/demons.csv` with `source_text` (filename without
   `.txt`), `entity` (`妖怪`), `name`, and `gender` columns.
   To continue an existing CSV while skipping novels already processed, pass
   `--append` and repeat `--exclude-novel` for each completed filename stem.
   For example:
   `python scripts/extract_demons.py --append --exclude-novel 三寶太監下西洋 --exclude-novel 三遂平妖傳 --exclude-novel 四遊記`
4. Smoke test a few passages:
   `python scripts/run_pipeline.py --novel 西遊記 --limit-passages 3`
5. Process all novels:
   `python scripts/run_pipeline.py`

Set `--split` to change the passage size, for example
`python scripts/run_pipeline.py --split 800`.

Results are written to `outputs/demon_mentions.jsonl` (passage-level mentions)
and `outputs/demons.json` (deduplicated list). Each result includes `novel`,
`name`, `description`, and `gender` (`female`, `male`, or `unknown`). API usage
may incur costs; use `--limit-passages` to keep test runs small.

## Prepare texts for collocation analysis

Create `texts_renamed/` copies with female and male demon names replaced by
`demon_female` and `demon_male`. Entries with unknown gender are left unchanged.
The pipeline output `outputs/demons.json` is used by default. The curated
`demon_gender.csv` can be supplied instead:

`python scripts/rename_demons.py --demons demon_gender.csv`
# CSE506 / AIML507 Group 04: Text-to-SQL with GPT-6 Luna (DIN-SQL)

A reconstructed four-stage DIN-SQL experiment on a fixed sample of 100 Spider 1.0 development questions. Run date: 12 December 2026.

A N M Maliha Akhter (2026-1-96-010) · Hasan Zohirul Islam (2026-1-96-023) · Safayet Khan (2026-1-96-024) · Pronobesh Barua (2026-1-96-017)

**Repository:** https://github.com/hziHimel/CSE506_AIML507_Group04_DINSQLTextToSQL

## Repository layout

```
README.md            this file
requirements.txt     dependencies (standard library only)
.env.example         configuration example (API key for an optional new run)
report/              Group04_Report.pdf (IEEE format) and source/ (LaTeX)
slides/              Group04_Slides.pdf and Group04_Slides.pptx
src/                 pipeline (four DIN-SQL stages), runner, sampling, scoring, tests
data/                Spider sample, schemas and SQLite databases (see data/README.md)
evaluation/          test_questions.csv (questions + reference SQL) and run_evaluation.py
results/             measured results: per-question logs, predictions.csv, summary.json
demo/                sample inputs and their outputs
```

## Dependencies

Python 3.11 or newer. Only the standard library is used, so `pip install -r requirements.txt` installs nothing. An OpenAI API key is needed only for the optional new experiment below.

## Start here

Clone the repository and open a terminal in its root folder. Use Python 3.11 or newer with the standard sqlite3 module. No package installation, internet access or key is needed to check the results. On Windows you can use `py` in place of `python3`.

```sh
python3 evaluation/run_evaluation.py
python3 src/example.py 439
python3 -m unittest discover -s src -v
```

The first command runs the reference queries and all 400 saved draft and final queries. It checks the sample, request hashes, unique response hashes, CSV, summary and report tables without modifying the submitted results. The second command shows the SQL and database output for one question. The third runs the unit tests.

| Setting | Draft EX | Final EX | Normalized EM | Reasoning tokens |
| --- | ---: | ---: | ---: | ---: |
| Low | 72/100 | 73/100 | 25/100 | 19,704 |
| Medium | 70/100 | 74/100 | 26/100 | 30,215 |

Both matched on 71 questions, only low matched on 2, only medium matched on 3, and neither matched on 24. The difference was one question in this run.

## Reproduce the analysis in the five-page IEEE paper

Run `python3 src/paper_analysis.py` to reconstruct the paired results and review outcomes, the reasoning tokens by stage, the five disagreements, and the effect of omitting each database in turn. The output for this run is included in [results/paper_analysis.txt](results/paper_analysis.txt) and [demo/outputs/](demo/outputs/).

The last check reproduces Table VI for question 239. It copies the flight database into memory and trims the departure codes in that copy. It then changes just the join keys in the two predictions and compares the resulting airline names with the reference. All original databases, model outputs and scores remain unchanged.

## Short presentation demo

Use `python3 src/example.py ID` with one of these zero-based Spider development IDs.

| ID | What to show |
| ---: | --- |
| 12 | Both settings find the same three songs using an average inside a query. |
| 239 | All three results are empty. Run `python3 src/paper_analysis.py` to reveal the join error. |
| 439 | The best rank is 1. Medium uses MIN and low uses MAX. |
| 882 | Including students with zero friends changes the output from 14 rows to 16. |
| 897 | Low's review changes how friendships are counted and removes two names. |
| 114 | A capital letter in 'France' changes the count from three to zero. |
| 125 | Review changes a list of car IDs to a count of 281 at medium effort. |
| 992 | Two different SQL statements both return 640. |

## Files and scoring

- `src/pipeline.py` defines the four prompts and response formats. Only the question, schema, previous stage outputs and effort are supplied to the model. The sampling group and reference SQL are hidden.
- `src/sample.py` checks data hashes and reconstructs the sample from the 1,034 IDs in `data/pool.json`. Reference SQL with more than one SELECT or a set operation is nested. Of the rest, those using JOIN, GROUP, HAVING or ORDER are non-nested. The remainder are easy. Rank by SHA-256 of `2026:ID` within each group and take 33 easy, 33 non-nested and 34 nested examples. This is a new fixed sample because the earlier report did not specify the original IDs or prompts.
- `data/sample.json` contains the exact questions, reference answers and groups. `data/schemas.json` and `data/db/` contain the 19 required schemas and SQLite files. See [data credits and license](data/ATTRIBUTION.md).
- `results/low/` and `results/medium/` contain one JSON file per question, with all four outputs, model and effort, usage, timestamps and hashes. Response identifiers are hashed. Request hashes let the evaluator detect changes in the prompts or settings.
- `results/predictions.csv` contains 200 rows. The **group** column comes from the reference SQL. **route** is the model's own predicted query type. **draft_ex**, **ex** and **em** use 1 for a match and 0 for a miss.
- `results/summary.json` contains group results, gains and losses after review, token totals and paired outcomes. `results/results.tex` supplies the numbers for the paper.
- `src/evaluate.py` runs SQLite read-only. EX checks column count, column order, values and duplicate counts, and enforces row order for an outer ORDER BY. EM compares SQL tokens after removing comments, a trailing semicolon, spacing differences and case differences outside quoted text. This is a local single-database comparison. It does not reproduce Spider's official structural or test-suite evaluator.

## Optional new experiment — API charges apply

Use this only to obtain new model predictions. The program reads OPENAI_API_KEY from the environment (see `.env.example`; for example `export OPENAI_API_KEY=...`) or prompts for a key with input hidden. Keep the key private. The default output directory is `rerun/`, separate from the submitted results.

```sh
python3 src/run.py --pilot
python3 src/run.py
python3 src/evaluate.py --run rerun
python3 src/tables.py --run rerun
```

The pilot uses the first question at both settings (8 calls). The full run reuses those checkpoints. Each question requires four calls per effort, for 800 successful calls in total. Network retries may incur additional charges. Use `--workers 2` if your rate limit is low. Repeat the same command to resume from completed stages. To start over, choose a fresh folder with `--out` and pass that folder to the scoring commands with `--run`.

The runner uses the OpenAI Responses API with model `gpt-6-luna`, reasoning effort `low` and `medium`, a 4,096-token output limit, and no temperature parameter. Fresh predictions can vary. Changing results.tex alone will not update the paper's prose.

To rebuild the data files in a separate copy of the project, use the archive specified in the data credits and run `python3 src/sample.py --from-archive /path/to/spider_data.zip`. This is unnecessary for normal use.

## References

- [DIN-SQL, Pourreza and Rafiei, 2023](https://arxiv.org/abs/2304.11015)
- [Spider, Yu et al., 2018](https://aclanthology.org/D18-1425/)
- [GPT-6 Luna API documentation](https://developers.openai.com/api/docs/models/gpt-6-luna)

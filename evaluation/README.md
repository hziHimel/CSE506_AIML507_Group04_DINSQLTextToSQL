# Evaluation

- `test_questions.csv`: the 100 Spider 1.0 development questions used in the experiment, with the database, query group, reference SQL (the reference answer) and whether row order matters.
- `run_evaluation.py`: scores the predictions by execution accuracy (EX) and normalized exact match (EM) on read-only SQLite.

```sh
python3 evaluation/run_evaluation.py              # re-score and verify the submitted results/
python3 evaluation/run_evaluation.py --run rerun  # score a fresh run from src/run.py
```

Measured results are in `results/` (`summary.json`, `predictions.csv`, `paper_analysis.txt`).

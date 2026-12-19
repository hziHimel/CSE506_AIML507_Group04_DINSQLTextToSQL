# Data

This folder holds everything needed to run the evaluation offline:

- `sample.json`: the 100 sampled Spider 1.0 development questions with reference SQL and query group.
- `schemas.json`: schema text for the 19 databases used.
- `db/`: the 19 unmodified Spider SQLite databases.
- `pool.json`: the 1,034 development IDs the sample is drawn from.
- `checksums.json`: SHA-256 digests that `src/sample.py` checks before every run.

Source and license: see [ATTRIBUTION.md](ATTRIBUTION.md) (Spider, CC BY-SA 4.0).

To rebuild these files from the original archive, download `spider_data.zip` from the mirror linked in ATTRIBUTION.md (SHA-256 `00636695dabed6b5f4b8328a16b13e069a2f16591d5efcce57660669c85b121b`) and run, in a separate copy of the project:

```sh
python3 src/sample.py --from-archive /path/to/spider_data.zip
```

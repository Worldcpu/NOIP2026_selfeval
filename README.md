# NOIP 2026 Self-Evaluation Data

This repository contains processed NOIP 2026 score exports, aggregate analysis data, figures, and the scripts used to produce the reports.

## Published results

The appeal period has ended. The processed result tables are published under [`reports/data/reference-scores`](reports/data/reference-scores/):

- `ranking.csv` contains candidate IDs, ranks, total scores, and four item scores.
- `candidate_tasks.csv` contains per-candidate, per-item scores and status counts.
- `testpoints.csv` contains per-testpoint outcomes, runtime, memory, and score.
- `judge_messages.csv` and `watcher_relations.csv` preserve exported judge messages and their relation to other testpoint statuses.
- `summary.json` and `watcher_relations_summary.json` provide machine-readable summaries.

The source export was processed from a LemonLime `result.html` file. The original HTML is not included. Its SHA-256 is `96847BB6B325627698CC01AA80627B1CC4BF0966200B11D670F2D8AECC7158EC`. The parser is [`scripts/parse_reference_result.py`](scripts/parse_reference_result.py).

## Reports

Published figures and captions are in [`reports/public`](reports/public/). Aggregated tables used in the reports are in [`reports/data`](reports/data/).

## Scope

This repository excludes contestant source code, provincial source archives, official test-data archives, local judging environments, and the original result HTML. It contains processed result tables and analysis artifacts only.

## License

The MIT license in [`LICENSE`](LICENSE) applies to this repository's original scripts and documentation. Third-party data and NOIP materials retain their respective terms and attribution requirements.

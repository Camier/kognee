# Repository Layout (SSOT)

This file is the source of truth for repository structure and placement rules.

## Objectives

1. Keep the repository root readable.
2. Keep runtime CLI entrypoints stable.
3. Separate implementation code from generated artifacts.
4. Keep `academic_pipeline/` at root level.

## Level-0 Layout

- `academic_pipeline/`: academic workflow assets (templates, thesis input, latest run-compatible outputs).
- `scripts/`: stable executable entrypoints and core operational scripts.
- `scripts/academic/`: academic pipeline implementation modules.
- `tests/`: automated test suite.
- `docs/`: documentation and integration notes.
- `reports/`: generated reports and evaluation artifacts.
- `datalab_extraction/`: ingested corpus source directory.
- `examples/`: usage examples.

## Reports Placement

- `reports/data_quality/`: outputs from `scripts/audit_data_quality.py`.
- `reports/eval/`: DeepEval artifacts.

Current DeepEval files:
- `reports/eval/deepeval_answers_ethnopharma.json`
- `reports/eval/deepeval_answers_ethnopharma_extended.json`
- `reports/eval/deepeval_metrics_ethnopharma.json`
- `reports/eval/deepeval_metrics_ethnopharma_extended.json`

## Scripts Policy

- Academic CLI contract is `python scripts/academic/<name>.py`.
- Academic implementations live in `scripts/academic/`.
- Root `scripts/` is reserved for core operational utilities (setup, ingestion, reset, audits).

## Non-Goals

- Do not move `academic_pipeline/` below root.
- Do not move `datalab_extraction/` during regular refactors.

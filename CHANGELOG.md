# Changelog

## 2026-02-26

### Academic CLI migration to `scripts/academic/*`

- Removed root academic wrapper scripts from `scripts/`.
- Set the academic CLI contract to `python scripts/academic/<name>.py`.
- Updated pipeline orchestration to invoke stage scripts from `scripts/academic/`.
- Updated repository docs to reflect the new layout and commands.

#### Command migration map

- `python scripts/run_academic_pipeline.py` -> `python scripts/academic/run_academic_pipeline.py`
- `python scripts/ingest_thesis_input.py` -> `python scripts/academic/ingest_thesis_input.py`
- `python scripts/generate_claims_map.py` -> `python scripts/academic/generate_claims_map.py`
- `python scripts/validate_claim_support.py` -> `python scripts/academic/validate_claim_support.py`
- `python scripts/verify_doi_metadata.py` -> `python scripts/academic/verify_doi_metadata.py`
- `python scripts/run_compliance_gate.py` -> `python scripts/academic/run_compliance_gate.py`
- `python scripts/build_citation_handoff.py` -> `python scripts/academic/build_citation_handoff.py`

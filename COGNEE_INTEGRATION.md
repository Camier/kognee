# Cognee Integration (Current Repo State)

This document is the practical integration reference for this repository.
It reflects the current local stack and recommended usage patterns.

Script layout note:
- Academic CLI entrypoints are `python scripts/academic/<name>.py`.
- Academic workflow implementations are organized under `scripts/academic/`.
- Repository layout SSOT: `docs/REPO_LAYOUT.md`.
- DeepEval artifacts are stored under `reports/eval/`.

## Active Stack

- Cognee: `0.5.2`
- Graph store: `Neo4j` (`bolt://localhost:7687`)
- Relational/vector: `PostgreSQL + pgvector` (`localhost:5434`)
- LLM endpoint: LiteLLM proxy (`http://localhost:4000/v1`)
- Embeddings: `fastembed` (`BAAI/bge-large-en-v1.5`)

Configuration template: [.env.example](.env.example)

## Core Pipeline

1. Add data:
```python
await cognee.add(text_or_path, dataset_name="ethnopharma_corpus")
```

2. Build graph and vectors:
```python
await cognee.cognify(datasets=["ethnopharma_corpus"])
```

3. Query:
```python
from cognee.api.v1.search import SearchType

chunks = await cognee.search(
    query_text="What is mesembrine?",
    query_type=SearchType.CHUNKS,
    top_k=5,
)

graph_answer = await cognee.search(
    query_text="Which plants contain mesembrine?",
    query_type=SearchType.GRAPH_COMPLETION,
    top_k=5,
)
```

## Academic Writing Use Cases

### 1) Evidence-grounded section drafting

Use `CHUNKS` first for evidence retrieval, then `GRAPH_COMPLETION` for prose synthesis.

Why this works:
- `CHUNKS` gives inspectable evidence payloads.
- `GRAPH_COMPLETION` can synthesize cross-document relations after retrieval.

### 2) Related-work synthesis from graph relations

Use graph completion prompts to extract entity-to-entity patterns (e.g., plant -> alkaloid -> effect), then convert to manuscript-ready structure.

### 3) Pre-submission quality gate

Run evaluation scripts/metrics before accepting generated academic text.
Use this repo's DeepEval workflow and existing metrics artifacts as baselines.

## Recommended Guardrails (Mandatory for Academic Output)

1. Evidence-first generation:
   - Retrieve with `CHUNKS` / `SUMMARIES` before writing.
2. Claim support check:
   - Every claim in the draft must map to retrieved evidence.
3. Bibliography verification:
   - Validate DOI/title/year externally (Crossref/PubMed/OpenAlex).
4. Fail closed:
   - Mark unsupported claims as unverified or remove them.
5. Data access control:
   - For sensitive manuscripts, set `ENABLE_BACKEND_ACCESS_CONTROL=true`.

## Important Limitations

- Cognee is a retrieval and graph memory layer, not a full citation-style engine.
- Citation-looking model output can still be fabricated or unsupported.
- You must run claim-to-source validation before publication use.

## Operational Commands

Environment and health:
```bash
mamba activate cognee-tez
python scripts/verify_setup.py
```

Ingestion:
```bash
python scripts/ingest_datalab.py 5 --dry-run
python scripts/ingest_datalab.py 5
python scripts/ingest_datalab.py

# Thesis template/plan ingestion with validation query
python scripts/academic/ingest_thesis_input.py \
  --input academic_pipeline/thesis_input/gabarit_these_sceletium_tortuosum_v2.txt \
  --dataset thesis_plan_v2 \
  --query "Quel est le sujet principal de cette these ?" \
  --top-k 5 \
  --out academic_pipeline/latest/thesis_ingestion_report.json
```

Reset:
```bash
python scripts/reset_cognee_state.py --dataset ethnopharma_corpus
python scripts/reset_cognee_state.py
```

Tests:
```bash
pytest tests/ -v
```

Academic writing pipeline (claim map -> validation -> compliance -> citation handoff):
```bash
# One-command orchestration
python scripts/academic/run_academic_pipeline.py \
  --query-file academic_pipeline/templates/queries.json \
  --submission academic_pipeline/templates/submission_metadata.json \
  --bibliography-ssot academic_pipeline/templates/bibliography_ssot.json \
  --study-type qualitative \
  --gate-matrix academic_pipeline/templates/study_design_gate_matrix.fr.json \
  --output-dir academic_pipeline/latest \
  --offline

# Explicit policy still overrides study-type profile policy
python scripts/academic/run_academic_pipeline.py \
  --query-file academic_pipeline/templates/queries.json \
  --submission academic_pipeline/templates/submission_metadata.json \
  --bibliography-ssot academic_pipeline/templates/bibliography_ssot.json \
  --study-type rct \
  --gate-matrix academic_pipeline/templates/study_design_gate_matrix.fr.json \
  --policy academic_pipeline/templates/policy.strict.json \
  --output-dir academic_pipeline/latest \
  --offline

# Stage-by-stage commands
python scripts/academic/generate_claims_map.py \
  --query-file academic_pipeline/templates/queries.json \
  --dataset ethnopharma_corpus \
  --out academic_pipeline/claims.raw.json

python scripts/academic/validate_claim_support.py \
  --claims academic_pipeline/claims.raw.json \
  --out academic_pipeline/claim_validation.json \
  --claims-out academic_pipeline/claims.validated.json

python scripts/academic/verify_doi_metadata.py \
  --claims academic_pipeline/claims.validated.json \
  --out academic_pipeline/doi_report.json \
  --claims-out academic_pipeline/claims.doi_checked.json \
  --offline \
  --require-doi

python scripts/academic/run_compliance_gate.py \
  --claims academic_pipeline/claims.doi_checked.json \
  --submission academic_pipeline/templates/submission_metadata.json \
  --out academic_pipeline/compliance_report.json

python scripts/academic/build_citation_handoff.py \
  --claims academic_pipeline/claims.doi_checked.json \
  --bibliography-ssot academic_pipeline/templates/bibliography_ssot.json \
  --out academic_pipeline/citation_handoff.json
```

Behavior notes:
- `--study-type` resolves `recommended_profile` from the gate matrix.
- Profile booleans (`require_doi`, `require_all_verified`) are auto-applied.
- CLI `--policy` has precedence over profile `policy_file`.
- `pipeline_summary.json` now records `execution_config`.

## Related Files

- [README.md](README.md)
- [docs/examples/ai-agent-academic-writing-architecture.md](docs/examples/ai-agent-academic-writing-architecture.md)
- [docs/examples/ai-agent-academic-writing-mvp-plan.md](docs/examples/ai-agent-academic-writing-mvp-plan.md)
- [docs/examples/academic-writing-decision-matrix-fr.md](docs/examples/academic-writing-decision-matrix-fr.md)
- [scripts/verify_setup.py](scripts/verify_setup.py)
- [scripts/academic/ingest_thesis_input.py](scripts/academic/ingest_thesis_input.py)
- [scripts/academic/run_academic_pipeline.py](scripts/academic/run_academic_pipeline.py)
- [examples/01_basic_ingestion.py](examples/01_basic_ingestion.py)
- [docs/integrations/deepeval.md](docs/integrations/deepeval.md)

# Cognee-TEZ Quick Start

Graph RAG system for ethnopharmacology research using Cognee + Neo4j + PostgreSQL/pgvector.

> **⚠️ Docker-Free Project**: This project runs directly on the host using Mamba/Python. All services (Neo4j, PostgreSQL, LiteLLM) must be running externally.

## 🚀 Quick Start

### 1. Setup Environment (One-time)

```bash
cd /LAB/@thesis/tez/experimental/kognee

# Create mamba environment
mamba env create -f environment.yml

# Activate environment
mamba activate cognee-tez
```

### 2. Configure Environment

```bash
# Copy example config
cp .env.example .env

# Edit .env with your credentials
nano .env  # or use your preferred editor

# Required when using LiteLLM on :4000
# LLM_API_KEY must be a LiteLLM virtual key (format: sk-...)
```

### 3. Start Infrastructure (External Services)

**This project requires external services** - they can run anywhere reachable from your host:

- **Neo4j**: Run via Neo4j Desktop, Docker, or native install → accessible at `localhost:7687`
- **PostgreSQL + pgvector**: Run via Docker or native install → accessible at `localhost:5434`
- **LiteLLM**: Run via Docker or native install → accessible at `localhost:4000`

For the TEZ stack, you can use the parent project's Docker Compose:
```bash
cd /LAB/@thesis/tez
docker compose up -d neo4j  # Only Neo4j needed from TEZ stack
```

### 4. Verify Setup

```bash
cd /LAB/@thesis/tez/experimental/kognee

# Run verification script
python scripts/verify_setup.py
```

### 5. Reset State Before Re-ingestion

```bash
cd /LAB/@thesis/tez/experimental/kognee

# Full reset (graph + vector + metadata + cache)
python scripts/reset_cognee_state.py

# Target one dataset first, then full reset
python scripts/reset_cognee_state.py --dataset ethnopharma_corpus
```

### 6. Test Ingestion (5 documents)

```bash
# Dry-run first (preview without changes)
python scripts/ingest_datalab.py 5 --dry-run

# Actually ingest
python scripts/ingest_datalab.py 5
```

### 7. Full Ingestion (129 documents)

```bash
# This will take 30-60 minutes
python scripts/ingest_datalab.py
```

## 📁 Project Structure

```
kognee/
├── environment.yml          # Mamba environment definition
├── .env                     # Your secrets (gitignored)
├── .env.example             # Template for .env
├── COGNEE_ROADMAP.md        # Full documentation
├── COGNEE_INTEGRATION.md    # Integration + workflow notes
├── CHANGELOG.md             # Project change history
├── scripts/
│   ├── ingest_datalab.py    # Main ingestion pipeline
│   ├── reset_cognee_state.py # One-shot reset utility
│   ├── verify_setup.py      # Setup verification
│   ├── audit_data_quality.py # Corpus quality audit
│   └── academic/                   # Academic pipeline CLIs + implementations
├── examples/
│   └── 01_basic_ingestion.py
├── tests/                   # Integration/smoke tests
├── docs/                    # Local docs mirror/reference
├── reports/
│   ├── data_quality/        # Corpus quality audit outputs
│   └── eval/                # DeepEval artifacts
└── datalab_extraction/      # Your 129 extracted PDFs
```

Note: academic workflow commands are executed from `scripts/academic/` to keep
the root scripts directory focused on core operational utilities.
Canonical repository layout reference: `docs/REPO_LAYOUT.md`.

## 🧪 AI Academic Writing Workflow (Recommended)

This repository can be used for AI-assisted academic drafting, but use an evidence-first flow:

1. Retrieve evidence with `SearchType.CHUNKS` (and/or `SUMMARIES`).
2. Generate synthesis with `SearchType.GRAPH_COMPLETION`.
3. Keep provenance in output (chunk IDs + source metadata).
4. Validate each claim against retrieved evidence before manuscript use.
5. Validate bibliography records (DOI/title/year) with an external resolver.

Minimal pattern:

```python
results = await cognee.search(
    query_text="What is mesembrine?",
    query_type=SearchType.CHUNKS,
    top_k=5,
)

draft = await cognee.search(
    query_text="Write a concise mechanism summary using only retrieved evidence.",
    query_type=SearchType.GRAPH_COMPLETION,
    top_k=5,
)
```

Important constraints:
- Cognee is strong for retrieval and graph grounding.
- Cognee does not provide a built-in scholarly citation formatter (APA/MLA/Chicago/BibTeX).
- Citation-looking output can still be wrong unless you verify claim-to-source support.

Detailed implementation docs:

1. [AI Agent Academic Writing Architecture](docs/examples/ai-agent-academic-writing-architecture.md)
2. [AI Agent Academic Writing MVP Plan](docs/examples/ai-agent-academic-writing-mvp-plan.md)
3. [Matrice Decisionnelle FR (templates + style + conventions)](docs/examples/academic-writing-decision-matrix-fr.md)

Pipeline commands (local, deterministic, citation formatting external):

```bash
# One-command orchestration (recommended)
python scripts/academic/run_academic_pipeline.py \
  --query-file academic_pipeline/templates/queries.json \
  --submission academic_pipeline/templates/submission_metadata.json \
  --bibliography-ssot academic_pipeline/templates/bibliography_ssot.json \
  --study-type qualitative \
  --output-dir academic_pipeline/latest \
  --offline

# Optional: custom matrix + explicit policy override (overrides profile policy)
python scripts/academic/run_academic_pipeline.py \
  --query-file academic_pipeline/templates/queries.json \
  --submission academic_pipeline/templates/submission_metadata.json \
  --bibliography-ssot academic_pipeline/templates/bibliography_ssot.json \
  --study-type rct \
  --gate-matrix academic_pipeline/templates/study_design_gate_matrix.fr.json \
  --policy academic_pipeline/templates/policy.strict.json \
  --output-dir academic_pipeline/latest \
  --offline

# Thesis template/plan ingestion (direct Cognee API path)
python scripts/academic/ingest_thesis_input.py \
  --input academic_pipeline/thesis_input/gabarit_these_sceletium_tortuosum_v2.txt \
  --dataset thesis_plan_v2 \
  --query "Quel est le sujet principal de cette these ?" \
  --top-k 5 \
  --out academic_pipeline/latest/thesis_ingestion_report.json

# 1) Generate claim map from section queries (dry-run example)
python scripts/academic/generate_claims_map.py \
  --query-file academic_pipeline/templates/queries.json \
  --dataset ethnopharma_corpus \
  --out academic_pipeline/claims.raw.json \
  --dry-run

# 2) Validate claim/support contract
python scripts/academic/validate_claim_support.py \
  --claims academic_pipeline/claims.raw.json \
  --out academic_pipeline/claim_validation.json \
  --claims-out academic_pipeline/claims.validated.json

# 3) Validate DOI metadata (offline format check shown)
python scripts/academic/verify_doi_metadata.py \
  --claims academic_pipeline/claims.validated.json \
  --out academic_pipeline/doi_report.json \
  --claims-out academic_pipeline/claims.doi_checked.json \
  --offline \
  --require-doi

# 4) Compliance gate (requires submission metadata JSON)
python scripts/academic/run_compliance_gate.py \
  --claims academic_pipeline/claims.doi_checked.json \
  --submission academic_pipeline/submission_metadata.json \
  --out academic_pipeline/compliance_report.json

# 5) Export citation handoff payload for external formatter framework
python scripts/academic/build_citation_handoff.py \
  --claims academic_pipeline/claims.doi_checked.json \
  --bibliography-ssot academic_pipeline/bibliography_ssot.json \
  --out academic_pipeline/citation_handoff.json
```

`submission_metadata.json` minimal shape:

```json
{
  "title": "Section Draft",
  "authors": ["Jane Doe", "John Smith"],
  "ai_disclosure": "LLM used for drafting support and language editing."
}
```

Optional compliance policy override (`--policy`) shape:

```json
{
  "policy_name": "journal-x-v1",
  "require_ai_disclosure": true,
  "forbid_ai_authorship": true,
  "require_verified_claims": true
}
```

Study design gate matrix (machine-readable):

1. `academic_pipeline/templates/study_design_gate_matrix.fr.json`

Notes:
- `--study-type` activates automatic gate/profile resolution from the matrix.
- Profile booleans (`require_doi`, `require_all_verified`) are merged with CLI flags using logical OR.
- If `--policy` is passed explicitly, it takes precedence over matrix profile `policy_file`.
- Resolved configuration is recorded in `pipeline_summary.json` under `execution_config`.

## 🔧 Common Commands

```bash
# Activate environment
mamba activate cognee-tez

# Deactivate environment
mamba deactivate

# Update environment after changing environment.yml
mamba env update -f environment.yml --prune

# Remove and recreate environment
mamba env remove -n cognee-tez
mamba env create -f environment.yml

# Delete one dataset only (skip full system prune)
python scripts/reset_cognee_state.py --dataset ethnopharma_corpus --skip-system-prune

# Full reset for clean re-ingestion
python scripts/reset_cognee_state.py

# Check what's installed
mamba list

# Export current environment
mamba env export > environment-lock.yml
```

## 🐛 Troubleshooting

### "cognee: command not found"
```bash
mamba activate cognee-tez
```

### "ImportError: No module named 'cognee'"
You're not in the mamba environment. Run:
```bash
mamba activate cognee-tez
which python  # Should show .../envs/cognee-tez/bin/python
```

### PostgreSQL connection fails
```bash
# Check if PostgreSQL is running on port 5434
psql -h localhost -p 5434 -U cognee -d cognee_vectors -c "SELECT 1"

# Start PostgreSQL with pgvector if needed:
# docker run -p 5434:5432 -e POSTGRES_PASSWORD=password -e POSTGRES_DB=cognee_vectors postgres

# Create pgvector extension
psql -h localhost -p 5434 -U cognee -d cognee_vectors -c "CREATE EXTENSION IF NOT EXISTS vector;"
```

### MiniMax + Instructor test path fails

Some environments fail in `cognify` with `InstructorRetryException` when using
`LLM_MODEL=openai/minimax/minimax-m2.5` with the default Instructor structured-output backend.
Set `STRUCTURED_OUTPUT_FRAMEWORK=baml` and install `cognee[baml]`, then route BAML
through dedicated LiteLLM variables (separate from `LLM_*`):

```bash
BAML_LLM_PROVIDER=openai
BAML_LLM_MODEL=openai/minimax/minimax-m2.5
BAML_LLM_ENDPOINT=http://localhost:4000/v1
BAML_LLM_API_KEY=sk-litellm-...
```

If those variables are missing, Cognee’s BAML path may fall back to defaults and
attempt `openai` defaults (`gpt-5-mini`) instead of your MiniMax proxy route.

### Neo4j connection fails
```bash
# Check if Neo4j is accessible
curl http://localhost:7474

# Start Neo4j if needed:
# docker run -p 7474:7474 -p 7687:7687 -e NEO4J_AUTH=neo4j/password neo4j
```

### Search endpoint times out

If metadata commands work but `search` stalls:

1. Re-run setup verification:
```bash
python scripts/verify_setup.py
```
2. Check LiteLLM and database responsiveness.
3. Retry with small `top_k` and `SearchType.CHUNKS` first.
4. Confirm dataset exists before querying:
```python
import cognee
datasets = await cognee.datasets.list_datasets()
```

## 📚 Next Steps

1. Read the full roadmap: `COGNEE_ROADMAP.md`
2. Verify setup: `python scripts/verify_setup.py`
3. Test ingestion: `python scripts/ingest_datalab.py 5`
4. Explore the data in Neo4j browser: http://localhost:7474

## 💡 Tips

- Always activate `cognee-tez` before running scripts
- Use `--dry-run` flag to preview ingestion without changes
- Start with 5 documents to test, then scale to full 129
- Neo4j browser is great for exploring the knowledge graph

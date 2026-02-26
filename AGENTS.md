# Kognee - Cognee-based Graph RAG Experiments

Standalone ethnopharmacology Graph RAG project using Cognee framework with Neo4j knowledge graph + PostgreSQL/pgvector vector search + LiteLLM proxy.

> **⚠️ Docker-Free Project**: This project runs directly on the host using Mamba/Python. All services (Neo4j, PostgreSQL, LiteLLM) must be running externally on the host or via Docker Compose in a **different project** (see TEZ stack).

## Current Status

| Component | State |
|-----------|-------|
| **Corpus** | ✅ Ingested (129 papers) |
| **Knowledge Graph** | ✅ Built in Neo4j |
| **Vectors** | ✅ Stored in PostgreSQL/pgvector |
| **Dataset** | `ethnopharma_corpus` |

## Stack

| Component | Technology | Host | Port | Notes |
|-----------|------------|------|------|-------|
| **Framework** | Cognee 0.5.2 | — | — | Python package via Mamba |
| **Graph DB** | Neo4j | localhost | 7687 (bolt), 7474 (HTTP) | Must run externally |
| **Vector DB** | PostgreSQL + pgvector | localhost | 5434 | Must run externally |
| **LLM Proxy** | LiteLLM | localhost | 4000 | Must run externally |
| **Embedding** | FastEmbed (local) | — | — | No API calls |
| **Runtime** | Python 3.11 + Mamba | — | — | Host machine |

## Project Structure

```
kognee/
├── datalab_extraction/              # 129 ethnopharmacology papers (ingested)
│   └── {YEAR} - {Author} - {Title}/
│       ├── extracted/extraction.json    # Metadata
│       └── render/document.md           # Full text
├── scripts/
│   ├── ingest_datalab.py           # Ingestion pipeline (run once)
│   ├── reset_cognee_state.py       # Reset graph + vectors
│   ├── verify_setup.py             # Service connectivity check
│   └── academic/                   # Academic pipeline CLIs + implementation modules
├── tests/                          # Pytest suite
├── examples/                       # Usage examples
│   └── 01_basic_ingestion.py
├── docs/                           # Cognee documentation
├── reports/
│   ├── data_quality/               # Corpus quality audit outputs
│   └── eval/                       # DeepEval artifacts
├── environment.yml                 # Mamba environment
└── .env.example                    # Configuration template
```

## Commands

### Environment

```bash
mamba activate cognee-tez
```

### Verify Services

```bash
python scripts/verify_setup.py
```

### Query the Graph

```python
import asyncio
import cognee
from cognee.api.v1.search import SearchType

async def query():
    # Semantic search (vector similarity)
    results = await cognee.search(
        query_text="What is mesembrine?",
        query_type=SearchType.CHUNKS,
        top_k=5
    )
    
    # Graph search (knowledge graph traversal + LLM)
    results = await cognee.search(
        query_text="Which plants contain mesembrine?",
        query_type=SearchType.GRAPH_COMPLETION,
        top_k=5
    )

asyncio.run(query())
```

### Reset & Re-ingest (if needed)

```bash
# Reset specific dataset
python scripts/reset_cognee_state.py --dataset ethnopharma_corpus

# Full reset (graph + vectors + metadata + cache)
python scripts/reset_cognee_state.py

# Re-ingest
python scripts/ingest_datalab.py
```

### Testing

```bash
pytest tests/ -v
```

## Environment Variables

| Variable | Default | Description |
|----------|---------|-------------|
| `GRAPH_DATABASE_URL` | `bolt://localhost:7687` | Neo4j connection |
| `GRAPH_DATABASE_NAME` | `kognee` | Neo4j database |
| `GRAPH_DATABASE_USERNAME` | `neo4j` | Neo4j user |
| `GRAPH_DATABASE_PASSWORD` | — | Neo4j password |
| `DB_HOST` | `localhost` | PostgreSQL host |
| `DB_PORT` | `5434` | PostgreSQL port (non-standard) |
| `DB_NAME` | `cognee_vectors` | PostgreSQL database |
| `DB_USERNAME` | `cognee` | PostgreSQL user |
| `DB_PASSWORD` | — | PostgreSQL password |
| `VECTOR_DB_PROVIDER` | `pgvector` | Vector backend |
| `LLM_PROVIDER` | `openai` | LLM provider (via LiteLLM) |
| `LLM_MODEL` | `openai/minimax/minimax-m2.5` | Model route |
| `LLM_ENDPOINT` | `http://localhost:4000/v1` | LiteLLM proxy |
| `LLM_API_KEY` | — | LiteLLM virtual key (sk-...) |
| `STRUCTURED_OUTPUT_FRAMEWORK` | `baml` | Structured output backend |
| `BAML_LLM_*` | — | BAML LLM config (same as LLM_*) |
| `EMBEDDING_PROVIDER` | `fastembed` | Embedding provider |
| `EMBEDDING_MODEL` | `BAAI/bge-large-en-v1.5` | Embedding model |
| `EMBEDDING_DIMENSIONS` | `1024` | Vector dimensions |

## Cognee API Patterns

```python
import cognee
from cognee.api.v1.search import SearchType

# Add documents
await cognee.add(text_or_path, dataset_name="ethnopharma_corpus")

# Build knowledge graph
await cognee.cognify(datasets=["ethnopharma_corpus"])

# Search
results = await cognee.search(
    query_text="...",
    query_type=SearchType.CHUNKS,  # or GRAPH_COMPLETION
    top_k=5
)

# Reset
await cognee.prune.prune_data()
await cognee.prune.prune_system(graph=True, vector=True, metadata=True)
```

## Cross-Cutting Rules

| Rule | Description |
|------|-------------|
| **Zero mocks** | No `unittest.mock`, use real services |
| **No type suppression** | No `# type: ignore`, fix the type |
| **No secrets** | `.env` in `.gitignore` |
| **Dry-run required** | All destructive scripts support `--dry-run` |
| **Timeout guards** | All I/O operations have timeouts |
| **Async throughout** | Use `asyncio` for all Cognee operations |

## Anti-Patterns

- Direct LLM API calls (use LiteLLM at `localhost:4000/v1`)
- Scripts without `--dry-run` support
- Bare `except:` clauses
- Missing timeout on async operations
- Hardcoded paths (use environment variables)
- MiniMax with `STRUCTURED_OUTPUT_FRAMEWORK=instructor` (use `baml`)

## Search Scope

**Scan:** `scripts/`, `tests/`, `examples/`, `docs/`
**Avoid:** `datalab_extraction/**`, `.cognee_system/**`, `*.venv/**`, `__pycache__/`

## Troubleshooting

### "cognee: command not found"
```bash
mamba activate cognee-tez
```

### Neo4j connection fails
```bash
# Check Neo4j is running and accessible
curl http://localhost:7474

# If using Neo4j Desktop, ensure the database is started
# If using Docker, start via: docker run -p 7474:7474 -p 7687:7687 -e NEO4J_AUTH=neo4j/password neo4j
```

### PostgreSQL connection fails
```bash
# Check PostgreSQL is running on port 5434
psql -h localhost -p 5434 -U cognee -d cognee_vectors -c "SELECT 1"

# If not running, start PostgreSQL with pgvector:
# docker run -p 5434:5432 -e POSTGRES_PASSWORD=password -e POSTGRES_DB=cognee_vectors postgres

# Verify pgvector extension
psql -h localhost -p 5434 -U cognee -d cognee_vectors -c "CREATE EXTENSION IF NOT EXISTS vector;"
```

### LiteLLM connection fails
```bash
# Check LiteLLM is running
curl http://localhost:4000/v1/models

# Verify API key format (must start with sk-)
echo $LLM_API_KEY
```

### MiniMax + Instructor incompatibility
Set `STRUCTURED_OUTPUT_FRAMEWORK=baml` in `.env` and configure BAML LLM variables:
```bash
BAML_LLM_PROVIDER=openai
BAML_LLM_MODEL=openai/minimax/minimax-m2.5
BAML_LLM_ENDPOINT=http://localhost:4000/v1
BAML_LLM_API_KEY=sk-litellm-...
```

## Evaluation Results

DeepEval evaluation files exist:
- `reports/eval/deepeval_answers_ethnopharma.json` (222KB)
- `reports/eval/deepeval_answers_ethnopharma_extended.json` (1.2MB)
- `reports/eval/deepeval_metrics_ethnopharma.json` (222KB)
- `reports/eval/deepeval_metrics_ethnopharma_extended.json` (1.2MB)

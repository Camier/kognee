# Cognee-TEZ Quick Start

Graph RAG system for ethnopharmacology research using Cognee + Neo4j + PostgreSQL/pgvector.

## 🚀 Quick Start

### 1. Setup Environment (One-time)

```bash
cd /LAB/@thesis/tez/experimental/cognee-experiments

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

### 3. Start Infrastructure

```bash
cd /LAB/@thesis/tez

# Start Neo4j, PostgreSQL, and LiteLLM
docker compose up -d neo4j postgres cli-proxy

# Verify services are running
docker ps
```

### 4. Verify Setup

```bash
cd /LAB/@thesis/tez/experimental/cognee-experiments

# Run verification script
python scripts/verify_setup.py
```

### 5. Reset State Before Re-ingestion

```bash
cd /LAB/@thesis/tez/experimental/cognee-experiments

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
cognee-experiments/
├── environment.yml          # Mamba environment definition
├── .env                     # Your secrets (gitignored)
├── .env.example             # Template for .env
├── COGNEE_ROADMAP.md        # Full documentation
├── scripts/
│   ├── ingest_datalab.py    # Main ingestion pipeline
│   ├── reset_cognee_state.py # One-shot reset utility
│   └── verify_setup.py      # Setup verification
├── src/                     # Source code (to be added)
├── tests/                   # Test suite (to be added)
└── datalab_extraction/      # Your 129 extracted PDFs
```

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
# Check if PostgreSQL is running
docker ps | grep postgres

# Check logs
docker logs tez-postgres

# Create pgvector extension manually
docker exec tez-postgres psql -U cognee -d cognee_vectors -c "CREATE EXTENSION IF NOT EXISTS vector;"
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
# Check if Neo4j is running
docker ps | grep neo4j

# Check Neo4j browser
curl http://localhost:7474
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

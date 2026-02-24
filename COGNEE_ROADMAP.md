# Cognee RAG System Roadmap for TEZ Experimental Environment

**Version:** 1.3 (Mamba Edition)  
**Last Updated:** 2026-02-22  
**SSOT:** `/LAB/@doc/babel/cognee`  
**Project:** `/LAB/@thesis/tez/experimental/cognee-experiments/`  
**Architecture:** Local Neo4j + PostgreSQL/pgvector + LiteLLM + Mamba

---

## Executive Summary

This roadmap provides a comprehensive guide for building a Cognee-based Graph RAG system in the TEZ experimental environment. The integration combines **Cognee's knowledge graph capabilities** with **local infrastructure** (Neo4j Desktop, PostgreSQL + pgvector, LiteLLM) through three integration options, each suited for different use cases and maturity levels.

### Backend Architecture
- **Local Neo4j** – graph database (Neo4j Desktop or local instance)
- **PostgreSQL + pgvector** – vector store using pgvector extension  
- **LiteLLM** – LLM proxy (`http://localhost:4000/v1`)

**Note:** Uses local Neo4j (not AuraDB cloud) with PostgreSQL/pgvector for vector storage instead of Milvus.

### Vision

Enable flexible experimentation with Cognee's ECL pipeline (Extract, Cognify, Load) while maintaining compatibility with TEZ's existing graph RAG infrastructure, enabling gradual migration from prototype to production.

---

## 1. Prerequisites

### 1.1 System Requirements

| Requirement | Minimum | Recommended | Purpose |
|-------------|---------|-------------|---------|
| Python | 3.9 | **3.11** | Cognee core (requires <3.13) |
| **Mamba** | 1.x | 2.x | Environment & package management |
| Node.js | 20+ | 20+ | Frontend (if building UI) |
| Docker | 24+ | 24+ | PostgreSQL + LiteLLM infrastructure |
| RAM | 8 GB | 16+ GB | Development/Production |
| Storage | 5 GB | 50+ GB | Data + Volumes |
| Neo4j | 5.x | Neo4j Desktop | Local graph database |
| PostgreSQL | 14+ | 16+ | Vector storage with pgvector extension |

### 1.2 Environment Setup with Mamba (RECOMMENDED)

**Why Mamba?**
- ✅ Fast dependency resolution (vs pip)
- ✅ Pre-built binaries (no compilation issues with psycopg2)
- ✅ Clean cross-platform environments
- ✅ Better reproducibility for team collaboration

**Option A: Quick Setup (if mamba not installed)**
```bash
# Install micromamba (lightweight mamba)
"${SHELL}" <(curl -L micro.mamba.pm/install.sh)

# Or use conda-forge's mamba
conda install -c conda-forge mamba
```

**Option B: Use existing mamba**
```bash
# Verify mamba is available
mamba --version
```

### 1.3 Create Cognee Environment

**Create `environment.yml`:**

```yaml
name: cognee-tez
channels:
  - conda-forge
  - defaults
dependencies:
  - python=3.11
  - pip
  - psycopg2-binary      # PostgreSQL adapter (pre-built)
  - python-dotenv        # Environment variables
  - pytest              # Testing
  - jupyter             # Notebooks (optional)
  - pip:
      - "cognee==0.5.2"
      - pgvector
      - neo4j-python-driver>=5.0.0
```

**Create and activate environment:**
```bash
# Create environment
cd /LAB/@thesis/tez/experimental/cognee-experiments
mamba env create -f environment.yml

# Activate
mamba activate cognee-tez

# Verify installation
python -c "import cognee; print(f'Cognee {cognee.__version__}')"
python -c "import psycopg2; print('PostgreSQL adapter: OK')"
```

**Export for team sharing:**
```bash
# Create lock file for reproducibility
mamba env export > environment-lock.yml
```

### 1.3 Running Services (for Integration Options 2 & 3)

The following services must be configured before using Cognee:

#### Local Neo4j (Neo4j Desktop)
1. Install [Neo4j Desktop](https://neo4j.com/download/) or use Docker
2. Create a new project and start a local database
3. Default connection: `bolt://localhost:7687`
4. Set authentication in `.env`

**Using Docker:**
```bash
# Start Neo4j locally
docker run -d \
  --name neo4j-local \
  -p 7474:7474 -p 7687:7687 \
  -e NEO4J_AUTH=neo4j/your_password \
  -v neo4j_data:/data \
  neo4j:5-community

# Or add to docker-compose.yml:
#   neo4j:
#     image: neo4j:5-community
#     ports:
#       - "7474:7474"
#       - "7687:7687"
#     environment:
#       - NEO4J_AUTH=neo4j/${NEO4J_PASSWORD:-password}
#     volumes:
#       - neo4j_data:/data
```

#### PostgreSQL with pgvector (Local Docker)
```bash
# Start PostgreSQL with pgvector
cd /LAB/@thesis/tez
docker compose up -d postgres redis cli-proxy

# Verify services
curl http://localhost:7474                    # Neo4j Browser
curl http://localhost:5432 -v                 # PostgreSQL (or use pg_isready)
curl http://localhost:8317/health             # LiteLLM proxy
```

**Note:** Uses local Neo4j instance (not AuraDB cloud).

### 1.4 Environment Prerequisites

Create environment file with TEZ LiteLLM configuration:

```bash
# Copy TEZ LiteLLM config or create custom
cp /LAB/@thesis/tez/tools/cli-proxy-api/config.yaml ~/.cli-proxy-config.yaml
```

---

## 2. Architecture Overview

### 2.1 ECL Pipeline (Extract, Cognify, Load)

Cognee's core processing pipeline transforms raw data into a structured knowledge graph:

```
┌─────────────────────────────────────────────────────────────────────┐
│                         ECL Pipeline                                 │
├─────────────────────────────────────────────────────────────────────┤
│                                                                       │
│  1. EXTRACT (add)                                                   │
│     • Ingest text, files, directories                               │
│     • Normalize to plain text                                       │
│     • Create dataset with provenance                                │
│     └──► Stores in Relational DB (SQLite/Postgres)                  │
│                                                                       │
│  2. COGNIFY (cognify)                                               │
│     • Chunk documents                                               │
│     • Extract entities (LLM)                                        │
│     • Build relationships                                           │
│     • Generate embeddings                                           │
│     └──► Stores in Graph DB + Vector DB                             │
│                                                                       │
│  3. LOAD (search)                                                   │
│     • Semantic search (vector)                                      │
│     • Graph traversal                                               │
│     • Hybrid retrieval                                              │
│     └──► Returns contextual results                                 │
│                                                                       │
└─────────────────────────────────────────────────────────────────────┘
```

### 2.2 Storage Architecture

Cognee uses three complementary storage systems:

| Store | Configuration | Purpose | Provider |
|-------|---------------|---------|----------|
| **Relational DB** | SQLite/Postgres | Metadata, provenance, dataset tracking | `DB_PROVIDER`, `DB_NAME` |
| **Vector DB** | PostgreSQL + pgvector | Embeddings for semantic search | `VECTOR_DB_PROVIDER=pgvector` |
| **Graph DB** | Local Neo4j | Entities and relationships | `GRAPH_DATABASE_PROVIDER=neo4j` |

### 2.3 Integration Points with TEZ Stack

```
┌─────────────────────────────────────────────────────────────────────────┐
│                    TEZ Stack Integration Points                          │
├─────────────────────────────────────────────────────────────────────────┤
│                                                                           │
│  TEZ Frontend (:3000)  ──►  TEZ Backend (:8000)                         │
│                                  │                                       │
│                                  ├─► LiteLLM (:4000) [LLM proxy]        │
│                                  ├─► PostgreSQL (:5432) [vector]        │
│                                  └─► Neo4j (:7687) [graph]              │
│                                  │                                       │
│  Cognee Experimental:                                                     │
│                                                                           │
│  Option 1: Independent Cognee                                           │
│    └─► use SQLite/LanceDB/Kuzu (local)                                  │
│                                                                           │
│  Option 2: Local Infrastructure                                         │
│    └─► Configure Cognee to use Neo4j/PostgreSQL/LiteLLM                 │
│                                                                           │
│  Option 3: Hybrid ETL                                                   │
│    └─► Export to infrastructure                                         │
│                                                                           │
└─────────────────────────────────────────────────────────────────────────┘
```

### 2.4 Data Flow Options

#### Option 1: Isolated Cognee (Simplest)

```
User → Cognee API → [SQLite] + [LanceDB] + [Kuzu]
                           ↓
                   Search Results
```

#### Option 2: Local Infrastructure (Advanced)

```
User → Cognee API → [Neo4j:cognee_experiments] + [PostgreSQL:pgvector] + LiteLLM
                           ↓
                      Search Results
```

#### Option 3: Hybrid ETL (Production-ready)

```
Cognee System                    TEZ System
     │                                    │
     ├─ add() ───────► Data Ingestion     │
     ├─ cognify() ──► Knowledge Graph     │
     │                                    │
     └──── Export ───► ETL                ├─► ingestion_pipeline()
                                     TEZ DB ──► vector_store()
                                            └─► graph_store()
```

---

## 3. Installation Steps (Mamba-based)

### 3.1 Project Structure

```
cognee-experiments/
├── environment.yml          # Mamba environment definition
├── .env                     # Environment variables (gitignored)
├── pyproject.toml           # Python project metadata
├── scripts/
│   ├── ingest_datalab.py    # Data ingestion pipeline
│   └── verify_setup.py      # Verification script
├── src/
│   └── query_interface.py   # Query interface
├── tests/
│   └── test_corpus_quality.py
└── data/                    # Ingested datasets (gitignored)
```

### 3.2 Create Mamba Environment

**Step 1: Create `environment.yml`**

```yaml
name: cognee-tez
channels:
  - conda-forge
  - defaults
dependencies:
  # Core Python
  - python=3.11
  - pip
  
  # System packages (pre-built binaries)
  - psycopg2-binary>=2.9.0    # PostgreSQL adapter
  - python-dotenv             # .env file support
  
  # Development tools
  - pytest>=7.0.0
  - pytest-asyncio>=0.21.0
  - jupyter                   # For exploration
  - ipython
  
  # Linting & formatting (optional)
  - ruff
  - mypy
  
  # Pip dependencies for packages not in conda-forge
  - pip:
      - "cognee==0.5.2"
      - pgvector>=0.2.0
      - neo4j-python-driver>=5.0.0
      - fastembed              # Fast embeddings
```

**Step 2: Create and activate environment**

```bash
cd /LAB/@thesis/tez/experimental/cognee-experiments

# Create environment (this may take 2-3 minutes)
mamba env create -f environment.yml

# Activate environment
mamba activate cognee-tez

# Verify Python version
python --version  # Should be 3.11.x
```

**Step 3: Update environment (when needed)**

```bash
# Add new packages
mamba install -c conda-forge <package-name>

# Or add to environment.yml and update
mamba env update -f environment.yml --prune

# Remove environment (if starting fresh)
mamba env remove -n cognee-tez
```

### 3.3 Alternative: Micromamba (Minimal Install)

If you don't have mamba installed, use micromamba:

```bash
# Install micromamba
"${SHELL}" <(curl -L micro.mamba.pm/install.sh)

# Initialize shell
micromamba shell init

# Create env
micromamba create -n cognee-tez -f environment.yml

# Activate
micromamba activate cognee-tez
```

### 3.4 Verify Installation

```bash
# Test all critical imports
python << 'PY'
import sys
print(f"Python: {sys.version}")

try:
    import cognee
    print(f"✓ Cognee {cognee.__version__}")
except ImportError as e:
    print(f"✗ Cognee: {e}")

try:
    import psycopg2
    print("✓ psycopg2 (PostgreSQL)")
except ImportError as e:
    print(f"✗ psycopg2: {e}")

try:
    from neo4j import GraphDatabase
    print("✓ neo4j-driver")
except ImportError as e:
    print(f"✗ neo4j-driver: {e}")

try:
    import pgvector
    print("✓ pgvector")
except ImportError as e:
    print(f"✗ pgvector: {e}")

print("\nAll dependencies installed!")
PY
```

Expected output:
```
Python: 3.11.x (main, ...)
✓ Cognee 0.5.2
✓ psycopg2 (PostgreSQL)
✓ neo4j-driver
✓ pgvector

All dependencies installed!
```

---

## 4. Configuration

### 4.1 Environment File Structure

Create `.env` file in the project root:

```bash
# Cognee Environment Configuration - Local Neo4j + PostgreSQL/pgvector
# Copy this template and configure for your environment
# ============================================================================

# ============================================================================
# Graph Database: Local Neo4j (Neo4j Desktop or Docker)
# ============================================================================
# Default: bolt://localhost:7687 for local Neo4j
GRAPH_DATABASE_PROVIDER=neo4j
GRAPH_DATABASE_URL=bolt://localhost:7687                # Local Neo4j
GRAPH_DATABASE_NAME=neo4j                               # Default database
GRAPH_DATABASE_USERNAME=neo4j                           # Neo4j username
GRAPH_DATABASE_PASSWORD=your_neo4j_password             # Neo4j password

# ============================================================================
# Vector Database: PostgreSQL + pgvector
# ============================================================================
VECTOR_DB_PROVIDER=pgvector
VECTOR_DB_URL=postgresql://cognee:your_password@localhost:5432/cognee_vectors
# Or use individual connection params:
PGVECTOR_HOST=localhost
PGVECTOR_PORT=5432
PGVECTOR_DB=cognee_vectors
PGVECTOR_USER=cognee
PGVECTOR_PASSWORD=your_postgres_password

# ============================================================================
# Relational Database (for Cognee metadata)
# ============================================================================
DB_PROVIDER=sqlite
DB_NAME=cognee_db
# OR use PostgreSQL for metadata too:
# DB_PROVIDER=postgres
# DATABASE_URL=postgresql://cognee:password@localhost:5432/cognee_metadata

# ============================================================================
# LLM & Embedding Configuration (via TEZ LiteLLM Proxy)
# ============================================================================
LLM_PROVIDER=custom
LLM_MODEL=openai/gemini-2.5-flash
LLM_ENDPOINT=http://localhost:4000/v1
LLM_API_KEY=dummy-key

EMBEDDING_PROVIDER=custom
EMBEDDING_MODEL=openai/gemini-embedding-001
EMBEDDING_ENDPOINT=http://localhost:4000/v1
EMBEDDING_DIMENSIONS=768

# ============================================================================
# System Configuration
# ============================================================================
SYSTEM_ROOT_DIRECTORY=./.cognee_system
ENABLE_BACKEND_ACCESS_CONTROL=true

# ============================================================================
# Feature Flags
# ============================================================================
TEZ_INTEGRATION_ENABLED=true
TEZ_GRAPHSYNC_ENABLED=false

# Debug/Development
COGNEE_LOG_LEVEL=INFO
COGNEE_DEBUG_MODE=false
```

### 4.2 Environment Variable Reference

| Variable | Required | Description | Default |
|----------|----------|-------------|---------|
| `GRAPH_DATABASE_PROVIDER` | Yes | Graph database: `kuzu`, `neo4j` | `kuzu` |
| `GRAPH_DATABASE_URL` | Yes | Graph database URL (local: `bolt://localhost:7687`) | `./.cognee_system/databases/cognee_graph_kuzu` |
| `GRAPH_DATABASE_NAME` | Yes (Neo4j) | Neo4j database name | `neo4j` |
| `GRAPH_DATABASE_USERNAME` | Yes (Neo4j) | Neo4j username | `neo4j` |
| `GRAPH_DATABASE_PASSWORD` | Yes (Neo4j) | Neo4j password | - |
| `VECTOR_DB_PROVIDER` | No | Vector store: `pgvector`, `lancedb`, `qdrant`, `redis` | `lancedb` |
| `VECTOR_DB_URL` | No | Vector store URL (pgvector: `postgresql://...`) | `./.cognee_system/databases/cognee.lancedb` |
| `PGVECTOR_HOST` | No | PostgreSQL host (if not using URL) | `localhost` |
| `PGVECTOR_PORT` | No | PostgreSQL port | `5432` |
| `PGVECTOR_DB` | No | PostgreSQL database name | `cognee_vectors` |
| `PGVECTOR_USER` | No | PostgreSQL username | `cognee` |
| `PGVECTOR_PASSWORD` | No | PostgreSQL password | - |
| `DB_PROVIDER` | No | Relational DB: `sqlite`, `postgres` | `sqlite` |
| `DB_NAME` | No | Database name | `cognee_db` |
| `LLM_PROVIDER` | Yes | LLM provider: `openai`, `custom`, `gemini`, etc. | `openai` |
| `LLM_MODEL` | Yes | Model name (with provider prefix) | `gpt-4o-mini` |
| `LLM_ENDPOINT` | Yes (custom) | Custom endpoint URL | `https://api.openai.com/v1` |
| `LLM_API_KEY` | Yes | API key for LLM provider | - |
| `EMBEDDING_PROVIDER` | Yes | Embedding provider | `openai` |
| `EMBEDDING_MODEL` | Yes | Embedding model name | `text-embedding-3-small` |
| `EMBEDDING_DIMENSIONS` | Yes | Vector dimension size | 1536 (OpenAI) |
| `SYSTEM_ROOT_DIRECTORY` | No | Cognee data directory | `./.cognee_system` |
| `ENABLE_BACKEND_ACCESS_CONTROL` | No | Multi-user isolation | `false` |

### 4.3 Directory Structure

```bash
cognee-experiments/
├── .env                          # Environment configuration (NOT COMMITTED)
├── .gitignore                    # Git ignore rules
├── pyproject.toml                # Python project config
├── requirements.txt              # Locked dependencies (optional)
├── .cognee_system/               # Cognee system directory (auto-created)
│   ├── databases/                # SQLite database
│   └── .cache/                   # Caching
├── .data/                        # Vector DB storage (if using LanceDB)
│   └── cognee.lancedb/           # LanceDB directory
├── src/                          # Application source code
│   ├── __init__.py
│   ├── datapoints.py             # DataPoint definitions
│   ├── tasks.py                  # Custom tasks
│   └── integrations/             # Integration modules
│       ├── tez.neo4j.py
│       ├── tez.milvus.py
│       └── tez.litellm.py
├── tests/                        # Test suite
│   ├── __init__.py
│   ├── test_basic.py
│   ├── test_integration.py
│   └── conftest.py
└── examples/
    ├── 01_basic_ingestion.py
    ├── 02_cognify_pipeline.py
    └── 03_search_queries.py
```

### 4.4 .gitignore Configuration

```bash
# .gitignore

# Environment variables (NEVER commit secrets)
.env
.env.*

# Python
__pycache__/
*.py[cod]
*.egg-info/
*.egg
.pytest_cache/
.mypy_cache/
.ruff_cache/

# Virtual environments
.venv/
*.venv/
venv/
env/

# Mamba/Conda (lock files can be committed, but environment dirs should not)
# environment-lock.yml    # Uncomment to share exact versions
*.conda
*.condarc

# Cognee data
.cognee_system/
.data/
*.lancedb/

# Infrastructure volumes
postgres_data/          # Local PostgreSQL volume
neo4j_data/            # Local Neo4j volume

# Logs
logs/
logs/*
*.log

# IDE
.vscode/
.idea/
*.swp
*.swo
*~

# OS
.DS_Store
Thumbs.db
```

---

## 5. Integration Options

### 5.1 Option 1: Use Cognee's Built-in Databases (Simplest)

**Best for:** Prototyping, single-user experiments, quick validation

#### 5.1.1 Configuration

```bash
# Minimal .env for Option 1
GRAPH_DATABASE_PROVIDER=kuzu
VECTOR_DB_PROVIDER=lancedb
DB_PROVIDER=sqlite
LLM_PROVIDER=custom
LLM_MODEL=openai/gemini-2.5-flash
LLM_ENDPOINT=http://localhost:4000/v1
LLM_API_KEY=dummy-key
EMBEDDING_PROVIDER=custom
EMBEDDING_MODEL=openai/gemini-embedding-001
EMBEDDING_ENDPOINT=http://localhost:4000/v1
EMBEDDING_DIMENSIONS=768
```

#### 5.1.2 Example Usage

```python
import asyncio
import cognee

async def option1_example():
    """Option 1: Minimal setup with Cognee's default databases."""
    # 1. Add data
    await cognee.add(
        "Sceletium tortuosum contains mesembrine, an alkaloid that acts as a serotonin reuptake inhibitor.",
        dataset_name="ethnopharma_demo"
    )
    
    # 2. Cognify (process into knowledge graph)
    await cognee.cognify(datasets=["ethnopharma_demo"])
    
    # 3. Search
    results = await cognee.search(
        query_text="What compounds in Sceletium affect serotonin?",
        top_k=5
    )
    
    for result in results:
        print(result)

# Run
asyncio.run(option1_example())
```

#### 5.1.3 Pros & Cons

| Pros | Cons |
|------|------|
| ✓ Zero external dependencies | ✗ Not suitable for multi-user |
| ✓ Fast setup (5 minutes) | ✗ Limited scalability |
| ✓ Works offline | ✗ No graph analytics |
| ✓ Perfect for prototypes | ✗ No vector search scaling |

---

### 5.2 Option 2: Local Infrastructure

**Best for:** Production experiments, multi-user testing, evaluation with full local control

#### 5.2.1 Prerequisites

```bash
# 1. Start Neo4j, PostgreSQL and LiteLLM
cd /LAB/@thesis/tez

# Add Neo4j to docker-compose.yml (or use Neo4j Desktop)
docker run -d \
  --name neo4j-local \
  -p 7474:7474 -p 7687:7687 \
  -e NEO4J_AUTH=neo4j/${NEO4J_PASSWORD:-password} \
  -v neo4j_data:/data \
  neo4j:5-community

# Start PostgreSQL and LiteLLM
docker compose up -d postgres redis cli-proxy

# 2. Create pgvector extension (one-time setup)
docker exec tez-postgres psql -U cognee -d cognee_vectors -c "CREATE EXTENSION IF NOT EXISTS vector;"

# 3. Verify Neo4j connection
curl http://localhost:7474
```

#### 5.2.2 Configuration

```bash
# .env for Option 2 (Local Neo4j + PostgreSQL/pgvector + LiteLLM)

# Graph Database: Local Neo4j
# Using Neo4j Desktop or local Docker instance
GRAPH_DATABASE_PROVIDER=neo4j
GRAPH_DATABASE_URL=bolt://localhost:7687
GRAPH_DATABASE_NAME=neo4j                               # Default database
GRAPH_DATABASE_USERNAME=neo4j                           # Neo4j username
GRAPH_DATABASE_PASSWORD=your_neo4j_password             # Neo4j password

# Vector Database: PostgreSQL + pgvector (local Docker)
VECTOR_DB_PROVIDER=pgvector
PGVECTOR_HOST=localhost
PGVECTOR_PORT=5432
PGVECTOR_DB=cognee_vectors
PGVECTOR_USER=cognee
PGVECTOR_PASSWORD=your_postgres_password

# Relational database (SQLite for Cognee metadata)
DB_PROVIDER=sqlite
DB_NAME=cognee_db

# TEZ LiteLLM proxy for LLM and embeddings
LLM_PROVIDER=custom
LLM_MODEL=openai/gemini-2.5-flash
LLM_ENDPOINT=http://localhost:4000/v1
LLM_API_KEY=dummy-key

EMBEDDING_PROVIDER=custom
EMBEDDING_MODEL=openai/gemini-embedding-001
EMBEDDING_ENDPOINT=http://localhost:4000/v1
EMBEDDING_DIMENSIONS=768

# Critical: Isolation
ENABLE_BACKEND_ACCESS_CONTROL=true
```

#### 5.2.3 Example Usage

```python
import asyncio
import cognee
from cognee.infrastructure.engine.datapoint import DataPoint

async def option2_example():
    """Option 2: Integrated with TEZ infrastructure."""
    # 1. Define TEZ domain DataPoints
    class Compound(DataPoint):
        name: str
        smiles: str
        molecular_weight: float
        
        found_in: "Plant"
        targets: list["Target"]
        metadata = {"index_fields": ["name", "smiles"]}
    
    class Plant(DataPoint):
        name: str
        family: str
        traditional_use: str
        
        contains_compound: list[Compound]
        metadata = {"index_fields": ["name", "family"]}
    
    # 2. Add data to isolated cognee_experiments database
    await cognee.add(
        "Sceletium tortuosum (kanna) is a succulent plant containing mesembrine.",
        dataset_name="tez_experiments"
    )
    
    # 3. Cognify with TEZ LLM infrastructure
    await cognee.cognify(datasets=["tez_experiments"])
    
    # 4. Query via TEZ LiteLLM
    results = await cognee.search(
        query_text="Which plants contain mesembrine?",
        top_k=10
    )
    
    return results

# Run
asyncio.run(option2_example())
```

#### 5.2.4 Database Isolation (Critical)

**Golden Rule:** Use a dedicated Neo4j database for Cognee - don't share with TEZ's main database.

```python
# ✓ CORRECT: Isolated database
GRAPH_DATABASE_NAME="cognee_experiments"

# ✗ WRONG: Shared database (will cause schema conflicts)
GRAPH_DATABASE_NAME="tez"
```

**Benefits of this architecture:**
- Full local control over Neo4j instance
- pgvector provides mature vector search in PostgreSQL
- Easier debugging and development
- No dependency on cloud services

#### 5.2.5 Pros & Cons

| Pros | Cons |
|------|------|
| ✓ Uses TEZ LiteLLM (cost-effective) | ✗ Requires managing Neo4j container |
| ✓ Full local control of Neo4j | ✗ Slightly more complex setup |
| ✓ pgvector provides mature vector search | ✗ PostgreSQL container needed locally |
| ✓ Multi-user support | ✗ More infrastructure to maintain |
| ✓ Works offline (no cloud dependency) | |

---

### 5.3 Option 3: Hybrid Approach with Data Sync

**Best for:** Production with gradual migration, dual-system evaluation

#### 5.3.1 Architecture

```
┌─────────────────────────────────────────────────────────────────┐
│                        Hybrid ETL Flow                          │
├─────────────────────────────────────────────────────────────────┤
│                                                                   │
│  Cognee System (Experimentation)                TEZ System       │
│  ┌────────────────────┐                        ┌──────────────┐  │
│  │ 1. Extract (add)   │                        │              │  │
│  │    • Ingest raw    │                        │              │  │
│  │      documents     │                        │              │  │
│  └────────┬───────────┘                        │              │  │
│           │                                    │              │  │
│  ┌────────▼───────────┐                        │              │  │
│  │ 2. Cognify         │                        │              │  │
│  │    • Extract       │                        │              │  │
│  │      entities      │                        │              │  │
│  │    • Build graph   │                        │              │  │
│  │    • Store vectors │                        │              │  │
│  │      in pgvector   │                        │              │  │
│  └────────┬───────────┘                        │              │  │
│           │                                    │              │  │
│  ┌────────▼───────────┐      ┌────────────────▼──────────────┘  │
│  │ 3. Export ETL      │      │  TEZ Data Import Pipeline       │
│  │    • Dump CSV/JSON │ ────▶│    • Load to Neo4j              │
│  │    • Sync vectors  │      │    • Sync pgvector to TEZ       │
│  └────────────────────┘      └─────────────────────────────────┘  │
│                                                                   │
└─────────────────────────────────────────────────────────────────┘
```
┌─────────────────────────────────────────────────────────────────┐
│                        Hybrid ETL Flow                          │
├─────────────────────────────────────────────────────────────────┤
│                                                                   │
│  Cognee System (Experimentation)                TEZ System       │
│  ┌────────────────────┐                        ┌──────────────┐  │
│  │ 1. Extract (add)   │                        │              │  │
│  │    • Ingest raw    │                        │              │  │
│  │      documents     │                        │              │  │
│  └────────┬───────────┘                        │              │  │
│           │                                    │              │  │
│  ┌────────▼───────────┐                        │              │  │
│  │ 2. Cognify         │                        │              │  │
│  │    • Extract       │                        │              │  │
│  │      entities      │                        │              │  │
│  │    • Build graph   │                        │              │  │
│  └────────┬───────────┘                        │              │  │
│           │                                    │              │  │
│  ┌────────▼───────────┐      ┌────────────────▼──────────────┘  │
│  │ 3. Export ETL      │      │  TEZ Data Import Pipeline       │
│  │    • Dump CSV/JSON │ ────▶│    • Load to Neo4j              │  │
│  │    • Transform     │      │    • Batch insert vectors       │  │
│  └────────────────────┘      └─────────────────────────────────┘  │
│                                                                   │
└─────────────────────────────────────────────────────────────────┘
```

#### 5.3.2 ETL Implementation

**File:** `src/etl/tez_sync.py`

```python
"""Hybrid ETL: Export from Cognee to TEZ infrastructure."""

import asyncio
import json
from datetime import datetime
from pathlib import Path
from typing import AsyncIterator, Dict, Any

from neo4j import GraphDatabase, Node, Relationship
import psycopg2
from psycopg2.extras import execute_values

from cognee import config
from cognee.modules.data.models import DataPoint
from cognee.tasks.storage import get_all_data_points


class CogneeToTEZSync:
    """Synchronize Cognee knowledge graph to TEZ infrastructure."""
    
    def __init__(
        self,
        tez_neo4j_uri: str = "bolt://localhost:7687",  # Local Neo4j
        tez_neo4j_auth: tuple = ("neo4j", "your_neo4j_password"),
        tez_pgvector_host: str = "localhost",
        tez_pgvector_port: int = 5432,
        tez_pgvector_db: str = "cognee_vectors",
        tez_pgvector_user: str = "cognee",
        tez_pgvector_password: str = "your_password",
        collection_prefix: str = "cognee"
    ):
        """Initialize sync client."""
        self.tez_neo4j_uri = tez_neo4j_uri
        self.tez_neo4j_auth = tez_neo4j_auth
        self.pgvector_conn = psycopg2.connect(
            host=tez_pgvector_host,
            port=tez_pgvector_port,
            database=tez_pgvector_db,
            user=tez_pgvector_user,
            password=tez_pgvector_password
        )
        self.collection_prefix = collection_prefix
    
    async def export_entities(self, dataset: str = None) -> list[Dict[str, Any]]:
        """Export all entities from Cognee."""
        if dataset:
            data_points = await get_all_data_points(datasets=[dataset])
        else:
            data_points = await get_all_data_points()
        
        entities = []
        for dp in data_points:
            if isinstance(dp, DataPoint):
                entity = {
                    "id": dp.id,
                    "type": type(dp).__name__,
                    "properties": dp.model_dump(),
                    "created_at": datetime.now().isoformat(),
                    "source": "cognee_sync"
                }
                entities.append(entity)
        
        return entities
    
    async def export_graph(self, dataset: str = None) -> tuple[list[Node], list[Relationship]]:
        """Export graph structure (nodes and relationships)."""
        nodes = []
        relationships = []
        
        entities = await self.export_entities(dataset)
        
        for entity in entities:
            # Create Neo4j node
            node = Node(
                entity["type"],
                id=entity["id"],
                **entity["properties"]
            )
            nodes.append(node)
            
            # Extract relationships (if any)
            for field_name, target in entity["properties"].items():
                if field_name.startswith("_") or field_name == "metadata":
                    continue
                
                if isinstance(target, list):
                    for t in target:
                        if hasattr(t, "id"):
                            rel = Relationship(
                                node,
                                field_name.upper(),
                                Node(t.__class__.__name__, id=t.id)
                            )
                            relationships.append(rel)
                elif hasattr(target, "id"):
                    rel = Relationship(
                        node,
                        field_name.upper(),
                        Node(target.__class__.__name__, id=target.id)
                    )
                    relationships.append(rel)
        
        return nodes, relationships
    
    async def import_to_neo4j(
        self,
        nodes: list[Node],
        relationships: list[Relationship],
        database: str = "neo4j"
    ) -> dict:
        """Import exported graph to TEZ local Neo4j."""
        driver = GraphDatabase.driver(
            self.tez_neo4j_uri,
            auth=self.tez_neo4j_auth
        )
        
        stats = {"nodes": 0, "relationships": 0, "errors": []}
        
        try:
            with driver.session(database=database) as session:
                # Import nodes
                for node in nodes:
                    properties = dict(node)
                    label = list(node.labels)[0]
                    
                    session.run(
                        f"""
                        MERGE (n:{label} {{id: $id}})
                        ON MATCH SET n += $properties
                        ON CREATE SET n = $properties, n.created_at = $created_at
                        """,
                        id=node.id,
                        properties=properties,
                        created_at=datetime.now().isoformat()
                    )
                    stats["nodes"] += 1
                
                # Import relationships
                for rel in relationships:
                    start_label = list(rel.start_node.labels)[0]
                    end_label = list(rel.end_node.labels)[0]
                    rel_type = rel.type
                    
                    session.run(
                        f"""
                        MATCH (start:{start_label} {{id: $start_id}})
                        MATCH (end:{end_label} {{id: $end_id}})
                        MERGE (start)-[r:{rel_type}]->(end)
                        ON CREATE SET r.created_at = $created_at
                        """,
                        start_id=rel.start_node.id,
                        end_id=rel.end_node.id,
                        created_at=datetime.now().isoformat()
                    )
                    stats["relationships"] += 1
        
        except Exception as e:
            stats["errors"].append(str(e))
        
        driver.close()
        return stats
    
    async def sync(self, dataset: str = None) -> dict:
        """Full sync: export from Cognee and import to TEZ."""
        print(f"Starting sync for dataset: {dataset or 'all'}")
        
        # Export from Cognee
        print("Exporting entities...")
        entities = await self.export_entities(dataset)
        
        print("Exporting graph...")
        nodes, relationships = await self.export_graph(dataset)
        
        # Import to TEZ
        print("Importing to Neo4j...")
        neo4j_stats = await self.import_to_neo4j(nodes, relationships)
        
        return {
            "synced_at": datetime.now().isoformat(),
            "entities_exported": len(entities),
            "nodes_imported": neo4j_stats["nodes"],
            "relationships_imported": neo4j_stats["relationships"],
            "errors": neo4j_stats["errors"]
        }


async def example_sync():
    """Run synchronization example."""
    sync = CogneeToTEZSync()
    result = await sync.sync(dataset="tez_experiments")
    print(json.dumps(result, indent=2))
```

#### 5.3.3 CLI Script

**File:** `scripts/sync_tez.py`

```bash
#!/usr/bin/env python3
"""CLI script for Cognee to TEZ data synchronization."""

import asyncio
import argparse
import json

from src.etl.tez_sync import CogneeToTEZSync


async def main():
    parser = argparse.ArgumentParser(description="Sync Cognee data to TEZ infrastructure")
    parser.add_argument("--dataset", type=str, help="Dataset name to sync")
    parser.add_argument("--database", type=str, default="tez", help="Target Neo4j database")
    parser.add_argument("--export-only", action="store_true", help="Export without importing")
    parser.add_argument("--dry-run", action="store_true", help="Preview without changes")
    parser.add_argument("--output", type=str, help="Output file for exported data")
    args = parser.parse_args()
    
    sync = CogneeToTEZSync()
    
    if args.dry_run:
        entities = await sync.export_entities(args.dataset)
        print(f"Would export {len(entities)} entities")
        return
    
    result = await sync.sync(dataset=args.dataset)
    
    if args.output:
        with open(args.output, "w") as f:
            json.dump(result, f, indent=2)
        print(f"Results saved to {args.output}")
    else:
        print(json.dumps(result, indent=2))


if __name__ == "__main__":
    asyncio.run(main())
```

#### 5.3.4 Data Sync Schedule (Cron)

```bash
# Sync every 6 hours
0 */6 * * * cd /LAB/@thesis/tez/experimental/cognee-experiments && /usr/bin/python3 scripts/sync_tez.py --dataset tez_experiments >> /var/log/cognee_sync.log 2>&1

# Full sync weekly
0 2 * * 0 cd /LAB/@thesis/tez/experimental/cognee-experiments && /usr/bin/python3 scripts/sync_tez.py >> /var/log/cognee_full_sync.log 2>&1
```

#### 5.3.5 Pros & Cons

| Pros | Cons |
|------|------|
| ✓ Continuous data flow | ✗ Complex ETL pipeline |
| ✓ Real-time sync capability | ✗ Data duplication overhead |
| ✓ Can run both systems in parallel | ✗ Sync lag possible |
| ✓ Gradual migration path | ✗ Requires maintenance |

---

## 6. Workflow Code Examples

### 6.1 Basic Workflow: Add → Cognify → Search

#### 6.1.1 Simple Text Ingestion

```python
import asyncio
import cognee

async def basic_workflow():
    """Basic Cognee workflow with single text input."""
    
    # 1. Prune (optional - clear previous data)
    await cognee.prune.prune_data()
    await cognee.prune.prune_system(metadata=True)
    
    # 2. Add data
    document_text = """
    Sceletium tortuosum (kanna) is a succulent plant native to South Africa.
    It contains alkaloids including mesembrine, which acts as a serotonin 
    reuptake inhibitor and phosphodiesterase 4 (PDE4) inhibitor.
    Clinical studies have shown anxiolytic and antidepressant effects.
    """
    
    await cognee.add(
        document_text,
        dataset_name="ethnopharma_research"
    )
    
    # 3. Cognify (process into knowledge graph)
    await cognee.cognify(datasets=["ethnopharma_research"])
    
    # 4. Search - semantic
    semantic_results = await cognee.search(
        query_text="What are the effects of mesembrine?",
        top_k=5
    )
    print("Semantic search results:")
    for result in semantic_results:
        print(f"  - {result}")
    
    # 5. Search - graph traversal
    graph_results = await cognee.search(
        query_text="Which plants contain mesembrine?",
        query_type="graph_completion",
        top_k=5
    )
    print("\nGraph traversal results:")
    for result in graph_results:
        print(f"  - {result}")

asyncio.run(basic_workflow())
```

#### 6.1.2 File Ingestion

```python
import asyncio
import cognee
from pathlib import Path

async def file_workflow():
    """Ingest and process PDF documents."""
    
    # Add PDF file
    pdf_path = Path("/path/to/research_paper.pdf")
    
    await cognee.add(
        str(pdf_path),
        dataset_name="research_papers"
    )
    
    # Add directory
    docs_dir = Path("/path/to/documents")
    
    await cognee.add(
        [str(f) for f in docs_dir.glob("*.pdf")],
        dataset_name="research_papers"
    )
    
    # Process
    await cognee.cognify(datasets=["research_papers"])
    
    # Search
    results = await cognee.search(
        query_text="Show me all research on kanna",
        top_k=10
    )
    
    for result in results:
        print(f"Source: {result.metadata.source}")
        print(f"Content: {result.text[:200]}...")
        print("-" * 80)

asyncio.run(file_workflow())
```

### 6.2 Advanced: Custom DataPoints and Tasks

#### 6.2.1 Define TEZ Domain DataPoints

**File:** `src/datapoints.py`

```python
"""TEZ domain entities as Cognee DataPoints."""

from typing import Any, List, Optional
from pydantic import SkipValidation
from cognee.infrastructure.engine import DataPoint
from cognee.infrastructure.engine.models.Edge import Edge


class Compound(DataPoint):
    """Chemical compound entity."""
    
    name: str
    smiles: Optional[str] = None
    molecular_weight: Optional[float] = None
    iupac_name: Optional[str] = None
    
    # Relationships
    found_in: SkipValidation[Any] = None  # Plant
    targets: SkipValidation[List[Any]] = []  # List[Target]
    produces_effect: SkipValidation[List[Any]] = []  # List[Effect]
    
    # Index fields for semantic search
    metadata: dict = {"index_fields": ["name", "iupac_name", "smiles"]}


class Plant(DataPoint):
    """Botanical entity."""
    
    name: str
    family: Optional[str] = None
    genus: Optional[str] = None
    species: Optional[str] = None
    traditional_use_description: Optional[str] = None
    
    # Relationships
    contains_compound: SkipValidation[List[Any]] = []  # List[Compound]
    grows_in: SkipValidation[List[Any]] = []  # List[Location]
    
    metadata: dict = {"index_fields": ["name", "family", "traditional_use_description"]}


class Target(DataPoint):
    """Biological target (protein, enzyme, receptor)."""
    
    name: str
    target_type: str  # "enzyme", "receptor", "ion_channel"
    uniprot_id: Optional[str] = None
    
    targeted_by: SkipValidation[List[Any]] = []  # List[Compound]
    involved_in: SkipValidation[List[Any]] = []  # List[Pathway]
    
    metadata: dict = {"index_fields": ["name", "target_type"]}


class Effect(DataPoint):
    """Pharmacological effect."""
    
    name: str
    effect_category: str  # "neurological", "cardiovascular"
    moa_description: Optional[str] = None  # Mechanism of action
    
    produced_by: SkipValidation[List[Any]] = []  # List[Compound]
    
    metadata: dict = {"index_fields": ["name", "effect_category", "moa_description"]}


class Document(DataPoint):
    """Source document."""
    
    title: str
    abstract: Optional[str] = None
    full_text: Optional[str] = None
    doi: Optional[str] = None
    publication_year: Optional[int] = None
    source_type: str = "article"
    
    mentions: SkipValidation[List[Any]] = []  # List[Any entity]
    
    metadata: dict = {"index_fields": ["title", "abstract", "doi"]}
```

#### 6.2.2 Custom Extraction Task

**File:** `src/tasks.py`

```python
"""Custom Cognee Tasks for TEZ ethnopharmacology domain."""

from typing import List
from pydantic import BaseModel
from cognee.infrastructure.llm.LLMGateway import LLMGateway
from cognee.infrastructure.engine import DataPoint
from src.datapoints import Compound, Plant, Target, Effect, Pathway, Document


class ExtractedEntities(BaseModel):
    """Structured output from entity extraction."""
    compounds: List[Compound]
    plants: List[Plant]
    targets: List[Target]
    effects: List[Effect]
    pathways: List[Pathway] = []


async def extract_ethnopharma_entities(text: str) -> ExtractedEntities:
    """
    Custom Task: Extract ethnopharmacology entities from text.
    
    Uses LLM to identify compounds, plants, targets, and effects.
    """
    system_prompt = """You are an expert in ethnopharmacology and natural products research.
    
    Extract the following entities from the provided text:
    
    1. **Compounds**: Chemical compounds, alkaloids, molecules found in plants
    2. **Plants**: Botanical names, common names, plant parts used
    3. **Targets**: Proteins, enzymes, receptors that compounds interact with
    4. **Effects**: Pharmacological effects, therapeutic uses, biological activities
    5. **Pathways**: Biological pathways involved (if mentioned)
    
    Guidelines:
    - Use scientific nomenclature (Latin names for plants, IUPAC for compounds)
    - Extract only facts explicitly stated in the text
    - Include relationships when clear (e.g., "Compound X found in Plant Y")
    - Note evidence type (clinical study, traditional use, in vitro, etc.)
    
    Return structured data with all identified entities and their properties.
    """
    
    return await LLMGateway.acreate_structured_output(
        text, system_prompt, ExtractedEntities
    )


async def extract_from_document(document_text: str, document_id: str) -> List[DataPoint]:
    """
    Full extraction pipeline for a document.
    
    1. Extract entities
    2. Add evidence weights
    3. Link to source document
    4. Return list of DataPoints
    """
    # Extract entities
    extracted = await extract_ethnopharma_entities(document_text)
    
    # Create document reference
    doc = Document(
        title=f"Source: {document_id}",
        doi=document_id,
        full_text=document_text
    )
    
    # Link entities to document
    all_entities = []
    
    for compound in extracted.compounds:
        compound.mentioned_in = doc
        all_entities.append(compound)
    
    for plant in extracted.plants:
        plant.mentioned_in = doc
        all_entities.append(plant)
    
    for target in extracted.targets:
        target.mentioned_in = doc
        all_entities.append(target)
    
    for effect in extracted.effects:
        effect.mentioned_in = doc
        all_entities.append(effect)
    
    all_entities.append(doc)
    
    return all_entities
```

#### 6.2.3 Pipeline for Document Processing

**File:** `src/pipeline.py`

```python
"""TEZ document processing pipeline using Cognee."""

from typing import AsyncIterator, Optional
from cognee.modules.pipelines import Task, run_pipeline
from cognee.tasks.storage import add_data_points
from src.tasks import extract_from_document
from src.datapoints import DataPoint


async def process_tez_document(
    text: str,
    document_id: Optional[str] = None,
    dataset: str = "tez_corpus"
) -> AsyncIterator[dict]:
    """
    Process a TEZ document through the Cognee pipeline.
    
    Pipeline stages:
    1. Extract entities
    2. Add evidence weights
    3. Link to source document
    4. Store in knowledge graph
    
    Args:
        text: Document text to process
        document_id: Optional source document identifier
        dataset: Cognee dataset name
    
    Yields:
        Pipeline status updates
    """
    async for status in run_pipeline(
        tasks=[
            Task(extract_from_document, default_params={"document_id": document_id}),
            Task(add_data_points),
        ],
        data=text,
        datasets=[dataset]
    ):
        yield status


async def batch_process_documents(
    documents: list[dict],
    dataset: str = "tez_corpus"
) -> dict:
    """
    Process multiple documents in batch.
    
    Args:
        documents: List of {"id": str, "text": str} dicts
        dataset: Cognee dataset name
    
    Returns:
        Processing statistics
    """
    stats = {"processed": 0, "errors": 0, "total_time": 0}
    
    for doc in documents:
        try:
            async for status in process_tez_document(
                text=doc["text"],
                document_id=doc["id"],
                dataset=dataset
            ):
                if status.get("status") == "completed":
                    stats["processed"] += 1
        except Exception as e:
            stats["errors"] += 1
            print(f"Error processing {doc['id']}: {e}")
    
    return stats
```

### 6.3 Search Query Examples

#### 6.3.1 Semantic Search

```python
import asyncio
import cognee

async def semantic_search():
    """Semantic search using vector embeddings."""
    
    # Simple semantic search
    results = await cognee.search(
        query_text="Show me compounds with antidepressant effects",
        top_k=10,
        search_type="semantic"
    )
    
    for result in results:
        print(f"Score: {result.score:.4f}")
        print(f"Text: {result.text}")
        print(f"Source: {result.metadata.source}")
        print("-" * 80)


async def hybrid_search():
    """Hybrid search (vector + graph)."""
    
    results = await cognee.search(
        query_text="Which plants in South Africa contain PDE4 inhibitors?",
        top_k=10,
        search_type="hybrid"  # Combines vector and graph traversal
    )
    
    for result in results:
        print(f"Relevance: {result.relevance_score:.4f}")
        print(f"Graph depth: {result.graph_depth}")
        print(f"Content: {result.text}")
        print("-" * 80)


async def graph_traversal():
    """Direct graph traversal using Cypher."""
    
    results = await cognee.search(
        query_text="Find all targets of mesembrine",
        top_k=10,
        search_type="graph_completion"
    )
    
    for result in results:
        print(result)


async def filter_search():
    """Search with filters."""
    
    results = await cognee.search(
        query_text="Antidepressant compounds",
        top_k=10,
        filters={
            "source_type": "article",
            "publication_year": {"gte": 2020}
        }
    )
```

#### 6.3.2 Graph Analytics

```python
import asyncio
import cognee
from cognee.infrastructure.engine.graph import get_graph


async def graph_analytics():
    """Perform graph analytics on Cognee knowledge graph."""
    
    # Get graph
    graph = await get_graph()
    
    # Get node statistics
    node_types = {}
    for node in graph.nodes:
        label = node.label
        node_types[label] = node_types.get(label, 0) + 1
    
    print("Node types:")
    for label, count in node_types.items():
        print(f"  {label}: {count}")
    
    # Get relationship statistics
    rel_types = {}
    for rel in graph.relationships:
        type_name = rel.type
        rel_types[type_name] = rel_types.get(type_name, 0) + 1
    
    print("\nRelationship types:")
    for type_name, count in rel_types.items():
        print(f"  {type_name}: {count}")
    
    # Find connected components
    connected = await graph.find_connected_components()
    print(f"\nConnected components: {len(connected)}")
    
    # Find central entities
    centrality = await graph.calculate_centrality()
    print("\nTop 5 central entities:")
    for entity, score in centrality[:5]:
        print(f"  {entity}: {score:.4f}")


async def pathway_analysis():
    """Analyze biological pathways."""
    
    # Query specific pathway
    results = await cognee.search(
        query_text="Show me the serotonin reuptake pathway",
        query_type="pathway_analysis",
        top_k=20
    )
    
    for result in results:
        print(f"Entity: {result.entity}")
        print(f"Role: {result.role}")
        print(f"Connection: {result.connection}")
        print("-" * 40)
```

### 6.4 Docker Compose Configuration

Add **Neo4j** and **PostgreSQL with pgvector** to your `docker-compose.yml`:

```yaml
services:
  # ... existing services (liteLLM, redis, etc.) ...

  neo4j:
    image: neo4j:5-community
    container_name: tez-neo4j
    ports:
      - "7474:7474"  # HTTP
      - "7687:7687"  # Bolt
    environment:
      - NEO4J_AUTH=neo4j/${NEO4J_PASSWORD:-password}
      - NEO4J_PLUGINS=["apoc", "gds"]  # Optional plugins
    volumes:
      - neo4j_data:/data
      - neo4j_logs:/logs
    healthcheck:
      test: ["CMD-SHELL", "cypher-shell -u neo4j -p ${NEO4J_PASSWORD:-password} 'RETURN 1'"]
      interval: 10s
      timeout: 5s
      retries: 5

  postgres:
    image: pgvector/pgvector:pg16
    container_name: tez-postgres
    environment:
      POSTGRES_DB: cognee_vectors
      POSTGRES_USER: cognee
      POSTGRES_PASSWORD: ${POSTGRES_PASSWORD:-cognee_secure_password}
    ports:
      - "5432:5432"
    volumes:
      - postgres_data:/var/lib/postgresql/data
    healthcheck:
      test: ["CMD-SHELL", "pg_isready -U cognee -d cognee_vectors"]
      interval: 10s
      timeout: 5s
      retries: 5

volumes:
  neo4j_data:
  neo4j_logs:
  postgres_data:
```

Start the services:
```bash
docker compose up -d neo4j postgres
```

Verify Neo4j is running:
```bash
curl http://localhost:7474
cypher-shell -u neo4j -p password "RETURN 1"
```

Verify pgvector is installed:
```bash
docker exec tez-postgres psql -U cognee -d cognee_vectors -c "CREATE EXTENSION IF NOT EXISTS vector;"
docker exec tez-postgres psql -U cognee -d cognee_vectors -c "SELECT * FROM pg_extension WHERE extname = 'vector';"
```

**Note:** Uses local Neo4j and PostgreSQL/pgvector (not AuraDB cloud).

---

## 7. Data Sources

### 7.1 Supported Input Formats

Cognee uses **[Docling](https://github.com/docling-project/docling)** (IBM's document processing library) to parse documents. Docling provides comprehensive format support:

#### Document Formats

| Format | Extensions | Description |
|--------|-----------|-------------|
| **PDF** | `.pdf` | Full PDF support including tables, layout, reading order |
| **Microsoft Office** | `.docx`, `.xlsx`, `.pptx` | Office Open XML formats (MS Office 2007+) |
| **Markdown** | `.md`, `.markdown` | Plain text markup |
| **AsciiDoc** | `.adoc`, `.asciidoc` | Technical documentation format |
| **LaTeX** | `.tex` | Scientific document preparation |
| **HTML/XHTML** | `.html`, `.htm`, `.xhtml` | Web pages |
| **CSV** | `.csv` | Structured data files |
| **Plain Text** | `.txt` | Raw text content |

#### Image Formats (with OCR)

| Format | Extensions | Notes |
|--------|-----------|-------|
| PNG | `.png` | OCR-supported |
| JPEG | `.jpg`, `.jpeg` | OCR-supported |
| TIFF | `.tiff`, `.tif` | OCR-supported |
| BMP | `.bmp` | OCR-supported |
| WebP | `.webp` | OCR-supported |

#### Specialized Formats

| Format | Extensions | Description |
|--------|-----------|-------------|
| **WebVTT** | `.vtt` | Web Video Text Tracks (timed text) |
| **USPTO XML** | `.xml` | US Patent and Trademark Office XML |
| **JATS XML** | `.xml` | Journal Article Tag Suite XML |
| **Docling JSON** | `.json` | Docling's native document representation |
| **EPUB** | `.epub` | E-book format |

> **Note:** Cognee automatically detects file types using Docling's `guess_file_type()` utility. You don't need to specify loaders manually in most cases.

### 7.2 How `cognee.add()` Works

According to [Cognee documentation](https://docs.cognee.ai/core-concepts/main-operations/add), the `add()` operation:

1. **Normalizes content** – Converts files, URLs, or raw text into plain text
2. **Dataset organization** – Everything goes into a named dataset with its own ID, owner, and permissions
3. **Deduplication** – Uses content hashes to avoid storing duplicates
4. **Consistent storage** – All content is normalized and stored uniformly
5. **Ingestion-only** – No embeddings or graph creation yet (that happens in `cognify()`)

**Key Features:**
- ✅ **Flexible input**: Raw text, local files, directories, URLs, S3 URIs
- ✅ **Docling integration**: Supports any Docling-compatible format
- ✅ **Web scraping**: Custom extraction rules for URLs (requires `TAVILY_API_KEY` or custom rules)
- ✅ **Dataset isolation**: Each dataset has separate permissions and access control
- ✅ **Automatic chunking**: Large documents are split during `cognify()`, not `add()`

### 7.3 Ingestion Methods

#### 7.3.1 Raw Text

```python
import asyncio
import cognee

async def ingest_text():
    """Ingest raw text directly."""
    
    # Single text string
    await cognee.add(
        "Sceletium tortuosum is a succulent plant native to South Africa.",
        dataset_name="traditional_knowledge"
    )
    
    # Multiple text entries
    await cognee.add(
        [
            "Mesembrine is an alkaloid found in Sceletium.",
            "It acts as a serotonin reuptake inhibitor.",
            "Traditional use includes mood enhancement."
        ],
        dataset_name="ethnopharma_facts"
    )
```

#### 7.3.2 File Ingestion

```python
import asyncio
import cognee
from pathlib import Path

async def ingest_files():
    """Ingest from files using Docling-supported formats."""
    
    # Single file (any Docling format)
    await cognee.add(
        "/path/to/research_paper.pdf",
        dataset_name="research"
    )
    
    # Multiple files with different formats
    await cognee.add([
        "/path/to/paper.pdf",           # PDF
        "/path/to/dataset.csv",          # CSV
        "/path/to/report.docx",          # Word
        "file:///path/to/notes.txt",     # File URL format
        "/path/to/presentation.pptx"     # PowerPoint
    ], dataset_name="mixed_research")
    
    # Directory (manual glob - Cognee doesn't auto-recurse directories)
    docs_dir = Path("/path/to/documents")
    await cognee.add(
        [str(f) for f in docs_dir.glob("**/*") if f.is_file()],
        dataset_name="bulk_documents"
    )
```

#### 7.3.3 URLs and Web Scraping

```python
import asyncio
import cognee

async def ingest_urls():
    """Ingest from URLs with optional web scraping."""
    
    # Simple URL ingestion (requires TAVILY_API_KEY for content extraction)
    await cognee.add(
        "https://example.com/research-paper",
        dataset_name="web_corpus"
    )
    
    # Multiple URLs
    await cognee.add([
        "https://example.com/article-1",
        "https://example.com/article-2"
    ], dataset_name="web_corpus")
    
    # Custom extraction rules for web scraping
    extraction_rules = {
        "title": "h1",
        "description": "p",
        "links": "a[href*='more-info']"
    }
    
    await cognee.add(
        "https://example.com",
        dataset_name="scraped_content",
        extraction_rules=extraction_rules
    )
```

#### 7.3.4 S3 / Cloud Storage

```python
import asyncio
import cognee

async def ingest_s3():
    """Ingest from S3 buckets (S3 URI support)."""
    
    # S3 URI with wildcard
    await cognee.add(
        "s3://my-bucket/documents/*.pdf",
        dataset_name="cloud_corpus"
    )
    
    # Specific S3 file
    await cognee.add(
        "s3://my-bucket/documents/special-report.pdf",
        dataset_name="special_reports"
    )
```

### 7.4 Advanced Ingestion Options

#### 7.4.1 Custom Loaders (Docling)

While Cognee uses Docling internally, you typically don't need to specify loaders manually. However, you can influence processing:

```python
import asyncio
import cognee

async def advanced_ingestion():
    """Advanced ingestion with options."""
    
    # Ingest with custom metadata
    await cognee.add(
        "/path/to/document.pdf",
        dataset_name="research",
        metadata={
            "source": "manual_upload",
            "author": "researcher_01",
            "category": "ethnopharmacology",
            "created_at": "2026-02-22",
            "tags": ["kanna", "mesembrine", "south-africa"]
        }
    )
```

#### 7.4.2 Metadata Preservation
            "created_at": "2026-02-22",
            "tags": ["ethnopharmacology", "review"],
            "version": "1.0"
        }
    )
```

### 7.5 Data Source Summary

**From Cognee Documentation:**

1. **Automatic Format Detection**: Cognee uses Docling's file type detection – you don't need to specify loaders

2. **No Audio/Video**: Cognee does NOT have native audio/video loaders. For audio transcripts, convert to text first using Whisper or similar

3. **Best Practices**:
   - Organize data into datasets (e.g., `dataset_name="research_papers"`)
   - Add metadata for filtering during retrieval
   - Use web scraping (`extraction_rules`) for structured content extraction
   - S3 URIs work for bulk cloud storage ingestion

4. **Common Issues**:
   - CSV files: Sometimes Cognee treats them as text rather than structured data. For relationship-heavy CSVs, consider custom processing
   - File type misclassification: Rarely, text files containing "PDF-" strings may be misclassified as PDFs

5. **What Happens After `add()`**:
   - Content is normalized to plain text
   - Stored in dataset with content hash (deduplication)
   - **NO embeddings or graph yet** – that's `cognify()` job
   - You can add data incrementally, then cognify once

---

## 8. Testing & Verification

### 8.1 Unit Tests

**File:** `tests/test_basic.py`

```python
"""Unit tests for Cognee experimental setup."""

import pytest
import asyncio
import cognee
from src.datapoints import Compound, Plant


@pytest.mark.asyncio
async def test_basic_add_search():
    """Test basic add and search workflow."""
    
    # Prune previous data
    await cognee.prune.prune_data()
    await cognee.prune.prune_system(metadata=True)
    
    # Add test data
    await cognee.add(
        "Sceletium tortuosum contains mesembrine.",
        dataset_name="test_basic"
    )
    
    # Cognify
    await cognee.cognify(datasets=["test_basic"])
    
    # Search
    results = await cognee.search(
        query_text="What does Sceletium contain?",
        top_k=5
    )
    
    assert len(results) > 0


@pytest.mark.asyncio
async def test_compound_plant_relationship():
    """Test creating related entities."""
    
    await cognee.prune.prune_data()
    
    plant = Plant(
        name="Sceletium tortuosum",
        family="Aizoaceae"
    )
    
    compound = Compound(
        name="Mesembrine",
        smiles="COC1=CC=C2C(=C1)C(=O)C(C)N2C"
    )
    
    compound.found_in = plant
    
    await cognee.add(
        [plant, compound],
        dataset_name="test_relationships"
    )
    
    await cognee.cognify(datasets=["test_relationships"])
    
    results = await cognee.search("Sceletium")
    
    assert len(results) > 0


@pytest.mark.asyncio
async def test_dataset_isolation():
    """Test that datasets are isolated."""
    
    await cognee.add("Data for dataset A", dataset_name="dataset_a")
    await cognee.add("Data for dataset B", dataset_name="dataset_b")
    
    await cognee.cognify(datasets=["dataset_a", "dataset_b"])
    
    results_a = await cognee.search("dataset a", datasets=["dataset_a"])
    results_b = await cognee.search("dataset b", datasets=["dataset_b"])
    
    assert len(results_a) > 0
    assert len(results_b) > 0
```

### 8.2 Integration Tests

**File:** `tests/test_integration.py`

```python
"""Integration tests for TEZ Cognee setup."""

import pytest
import asyncio
import os
import cognee


@pytest.mark.integration
@pytest.mark.asyncio
async def test_litellm_integration():
    """Test LiteLLM proxy integration."""
    
    # Verify LiteLLM endpoint
    assert os.getenv("LLM_ENDPOINT") == "http://localhost:4000/v1"
    
    # Prune
    await cognee.prune.prune_data()
    
    # Add and cognify
    await cognee.add(
        "Test document for LiteLLM.",
        dataset_name="litellm_test"
    )
    
    await cognee.cognify(datasets=["litellm_test"])
    
    # Search (uses LiteLLM)
    results = await cognee.search(
        query_text="What is this document about?",
        top_k=5
    )
    
    assert len(results) > 0
    assert results[0].text is not None


@pytest.mark.integration
@pytest.mark.asyncio
async def test_neo4j_connection():
    """Test local Neo4j connection."""
    
    from neo4j import GraphDatabase
    import os
    
    # Get Neo4j config
    neo4j_uri = os.getenv("GRAPH_DATABASE_URL", "bolt://localhost:7687")
    neo4j_user = os.getenv("GRAPH_DATABASE_USERNAME", "neo4j")
    neo4j_password = os.getenv("GRAPH_DATABASE_PASSWORD")
    
    assert neo4j_uri.startswith("bolt://"), "Must use local Neo4j (bolt://)"
    
    # Verify Neo4j connection
    driver = GraphDatabase.driver(
        neo4j_uri,
        auth=(neo4j_user, neo4j_password)
    )
    
    with driver.session() as session:
        # Run simple query
        result = session.run("RETURN 1 as test")
        assert result.single()["test"] == 1
    
    driver.close()


@pytest.mark.integration
@pytest.mark.asyncio
async def test_full_workflow():
    """Test complete end-to-end workflow."""
    
    # Prune
    await cognee.prune.prune_data()
    await cognee.prune.prune_system(metadata=True)
    
    # Add data
    text = """
    Sceletium tortuosum (kanna) is a succulent plant native to South Africa.
    It contains alkaloids including mesembrine, which acts as a serotonin 
    reuptake inhibitor and PDE4 inhibitor. Clinical studies have shown
    anxiolytic and antidepressant effects.
    """
    
    await cognee.add(
        text,
        dataset_name="full_workflow_test"
    )
    
    # Cognify
    await cognee.cognify(datasets=["full_workflow_test"])
    
    # Search - semantic
    semantic_results = await cognee.search(
        query_text="What are the effects of mesembrine?",
        top_k=5
    )
    
    assert len(semantic_results) > 0
    
    # Search - graph
    graph_results = await cognee.search(
        query_text="Which plants contain mesembrine?",
        top_k=5
    )
    
    assert len(graph_results) > 0
```

### 8.3 Verification Scripts

#### 8.3.1 Quick Verification

**File:** `scripts/verify_setup.py`

```python
#!/usr/bin/env python3
"""Quick verification script for Cognee setup."""

import asyncio
import sys
import os


async def verify_system():
    """Verify Cognee system is working."""
    
    print("=" * 60)
    print("Cognee System Verification")
    print("=" * 60)
    
    # Check environment
    import sys
    print(f"\nPython: {sys.version}")
    print(f"Executable: {sys.executable}")
    
    # Verify we're in the right environment
    if "cognee-tez" not in sys.executable and "conda" not in sys.executable:
        print("\n⚠ WARNING: Not running in mamba/conda environment!")
        print("   Activate with: mamba activate cognee-tez")
    else:
        print("✓ Running in mamba/conda environment")
    
    try:
        import cognee
        
        print("✓ Cognee imported successfully")
        print(f"  Version: {cognee.__version__}")
        
    except ImportError as e:
        print(f"✗ Failed to import Cognee: {e}")
        print("\nDid you activate the environment?")
        print("  mamba activate cognee-tez")
        return False
    
    # Test prune
    try:
        print("\nTesting prune...")
        await cognee.prune.prune_data()
        print("✓ Prune successful")
    except Exception as e:
        print(f"✗ Prune failed: {e}")
        return False
    
    # Test add
    try:
        print("\nTesting add...")
        await cognee.add(
            "Test document for verification.",
            dataset_name="verification"
        )
        print("✓ Add successful")
    except Exception as e:
        print(f"✗ Add failed: {e}")
        return False
    
    # Test cognify
    try:
        print("\nTesting cognify...")
        await cognee.cognify(datasets=["verification"])
        print("✓ Cognify successful")
    except Exception as e:
        print(f"✗ Cognify failed: {e}")
        return False
    
    # Test search
    try:
        print("\nTesting search...")
        results = await cognee.search(
            query_text="What is this document about?",
            top_k=5
        )
        
        if len(results) > 0:
            print(f"✓ Search successful (found {len(results)} results)")
        else:
            print("✗ Search returned no results")
            return False
    except Exception as e:
        print(f"✗ Search failed: {e}")
        return False
    
    print("\n" + "=" * 60)
    print("✓ All verifications passed!")
    print("=" * 60)
    
    return True


async def verify_integration():
    """Verify local infrastructure integration (Neo4j + PostgreSQL + LiteLLM)."""
    
    print("\n" + "=" * 60)
    print("Local Infrastructure Verification")
    print("=" * 60)
    
    # Check LiteLLM
    litellm_endpoint = os.getenv("LLM_ENDPOINT")
    print(f"\nLiteLLM endpoint: {litellm_endpoint}")
    
    if not litellm_endpoint:
        print("✗ LLM_ENDPOINT not configured")
        return False
    else:
        print("✓ LiteLLM endpoint configured")
    
    # Check Local Neo4j
    neo4j_uri = os.getenv("GRAPH_DATABASE_URL", "bolt://localhost:7687")
    print(f"\nNeo4j URI: {neo4j_uri}")
    
    if not neo4j_uri:
        print("✗ GRAPH_DATABASE_URL not configured")
        return False
    elif neo4j_uri.startswith("bolt://"):
        print("✓ Local Neo4j (bolt://) configured")
    elif neo4j_uri.startswith("neo4j+s://"):
        print("⚠ Using AuraDB cloud (neo4j+s://) - expected local Neo4j")
    else:
        print("✗ Unknown Neo4j URI format")
        return False
    
    # Check vector DB (PostgreSQL + pgvector)
    vector_db = os.getenv("VECTOR_DB_PROVIDER")
    print(f"\nVector DB provider: {vector_db}")
    
    if vector_db == "pgvector":
        print("✓ PostgreSQL + pgvector configured")
        
        # Verify PostgreSQL connection
        try:
            import psycopg2
            conn = psycopg2.connect(
                host=os.getenv("PGVECTOR_HOST", "localhost"),
                port=os.getenv("PGVECTOR_PORT", "5432"),
                database=os.getenv("PGVECTOR_DB", "cognee_vectors"),
                user=os.getenv("PGVECTOR_USER", "cognee"),
                password=os.getenv("PGVECTOR_PASSWORD")
            )
            cursor = conn.cursor()
            cursor.execute("SELECT * FROM pg_extension WHERE extname = 'vector'")
            if cursor.fetchone():
                print("✓ pgvector extension is installed")
            else:
                print("⚠ pgvector extension not installed - run: CREATE EXTENSION vector;")
            conn.close()
        except Exception as e:
            print(f"✗ PostgreSQL connection failed: {e}")
            return False
    elif not vector_db:
        print("✗ VECTOR_DB_PROVIDER not configured")
        return False
    else:
        print(f"⚠ Using {vector_db} - PostgreSQL + pgvector recommended for TEZ")
    
    print("\n✓ Integration verification passed!")
    
    return True


async def main():
    """Run all verifications."""
    
    print("\n" + "=" * 60)
    print("COGNEE LOCAL INFRASTRUCTURE VERIFICATION")
    print("=" * 60)
    print("Backend: Local Neo4j + PostgreSQL/pgvector + LiteLLM")
    print("=" * 60)
    
    system_ok = await verify_system()
    integration_ok = await verify_integration()
    
    if system_ok and integration_ok:
        print("\n" + "=" * 60)
        print("✓ ALL VERIFICATIONS PASSED")
        print("=" * 60)
        sys.exit(0)
    else:
        print("\n" + "=" * 60)
        print("✗ SOME VERIFICATIONS FAILED")
        print("=" * 60)
        sys.exit(1)


if __name__ == "__main__":
    asyncio.run(main())
```

#### 8.3.2 Run Verification

```bash
# Run quick verification
python scripts/verify_setup.py

# Result:
# ============================================================
# Cognee System Verification
# ============================================================
# ✓ Cognee imported successfully
#   Version: 0.5.2
#
# Testing prune...
# ✓ Prune successful
#
# Testing add...
# ✓ Add successful
#
# Testing cognify...
# ✓ Cognify successful
#
# Testing search...
# ✓ Search successful (found 5 results)
#
# ============================================================
# ✓ All verifications passed!
# ============================================================
```

---

## 9. Next Steps & Considerations

### 9.1 Production Deployment Checklist

#### 9.1.1 Infrastructure

- [ ] Neo4j database `cognee_experiments` created and isolated
- [ ] Vector DB (Milvus/Qdrant) configured with appropriate schema
- [ ] LiteLLM proxy connected and tested
- [ ] Backup strategy for Neo4j and vector DB
- [ ] Monitoring and alerting configured

#### 9.1.2 Security

- [ ] Environment variables secured in vault
- [ ] Neo4j authentication enabled
- [ ] API keys rotated regularly
- [ ] Access control implemented
- [ ] Audit logging enabled

#### 9.1.3 Performance

- [ ] Vector index optimized for embedding dimensions
- [ ] Graph database indexes on key properties
- [ ] Connection pooling configured
- [ ] Caching layer implemented
- [ ] Load testing completed

#### 9.1.4 Monitoring

- [ ] Logging infrastructure in place
- [ ] Metrics collection (latency, error rates)
- [ ] Alerting thresholds defined
- [ ] Health check endpoints exposed
- [ ] Documentation complete

### 9.2 Scaling Strategy

#### 9.2.1 Horizontal Scaling

```bash
# Use Docker Compose for scaling
docker compose up -d --scale backend=3

# Or use Kubernetes
kubectl apply -f k8s/cognee-deployment.yaml
```

#### 9.2.2 Database Scaling

**Neo4j:**
- Use causal cluster for production
- Read replicas for search queries
- Monitor heap size and page cache

**Milvus:**
- Install with high availability
- Separate data nodes from query nodes
- Optimize segment size and index parameters

### 9.3 Performance Tuning

#### 9.3.1 Vector Search Optimization

```python
# Configure vector index
from pymilvus import Collection, FieldSchema, CollectionSchema, DataType

collection = Collection("cognee_entities")

# Create index
index_params = {
    "metric_type": "COSINE",
    "index_type": "IVF_FLAT",
    "params": {"nlist": 128}
}

collection.create_index(
    field_name="embedding",
    index_params=index_params
)

# Load collection
collection.load()
```

#### 9.3.2 Graph Query Optimization

```cypher
// Create indexes on frequently queried properties
CREATE INDEX entity_name IF NOT EXISTS
FOR (e:Entity)
ON (e.name)

CREATE INDEX compound_name IF NOT EXISTS
FOR (c:Compound)
ON (c.name)

// Use UNION for multi-hop queries
MATCH (c:Compound {name: "mesembrine"})-[:TARGETS]->(t:Target)
RETURN c.name, t.name

// Use UNWIND for batch operations
UNWIND $ids AS id
MATCH (n:Entity {id: id})
RETURN n
```

### 9.4 Data Governance

#### 9.4.1 Versioning

```bash
# Version data exports
python scripts/export.py --dataset tez_experiments --version v1.0

# Track provenance
{
    "export_id": "v1.0-2026-02-22",
    "timestamp": "2026-02-22T12:00:00Z",
    "dataset": "tez_experiments",
    "entities_count": 1247,
    "graph_size": 8943
}
```

#### 9.4.2 Data Quality

```python
"""Data quality checks."""

import asyncio
import cognee


async def check_data_quality():
    """Run data quality checks."""
    
    # Check for missing fields
    results = await cognee.search(
        query_text="SHOW ALL COMPANIES WITH MISSING SMILES",
        query_type="graph_completion"
    )
    
    # Validate graph structure
    graph = await cognee.get_graph()
    
    # Check for orphaned entities
    orphans = await graph.find_orphaned_entities()
    
    # Generate quality report
    report = {
        "total_entities": len(graph.nodes),
        "total_relationships": len(graph.relationships),
        "orphans": len(orphans),
        "quality_score": 1.0 - (len(orphans) / len(graph.nodes)) if graph.nodes else 1.0
    }
    
    print(f"Data quality report: {report}")
```

### 9.5 Future Enhancements

#### 9.5.1 Advanced Features

- [ ] Multi-modal RAG (images, tables)
- [ ] Real-time streaming ingestion
- [ ] Active learning feedback loop
- [ ] Graph neural network augmentations
- [ ] Temporal relationship tracking

#### 9.5.2 UI / Visualization

```python
# Create interactive graph visualization
import networkx as nx
import plotly.graph_objects as go

async def visualize_graph():
    """Create interactive 3D graph visualization."""
    
    graph = await cognee.get_graph()
    
    # Convert to NetworkX
    nx_graph = nx.DiGraph()
    
    for node in graph.nodes:
        nx_graph.add_node(
            node.id,
            label=node.label,
            name=node.properties.get("name", "")
        )
    
    for rel in graph.relationships:
        nx_graph.add_edge(
            rel.start_node.id,
            rel.end_node.id,
            type=rel.type
        )
    
    # Create 3D visualization
    pos = nx.spring_layout(nx_graph, dim=3)
    
    # Plot with Plotly
    fig = go.Figure()
    
    # Add nodes
    for node in nx_graph.nodes():
        x, y, z = pos[node]
        fig.add_trace(go.Scatter3d(
            x=[x], y=[y], z=[z],
            mode="markers+text",
            text=[nx_graph.nodes[node].get("name", "")],
            marker=dict(size=8)
        ))
    
    # Add edges
    for edge in nx_graph.edges():
        x0, y0, z0 = pos[edge[0]]
        x1, y1, z1 = pos[edge[1]]
        fig.add_trace(go.Scatter3d(
            x=[x0, x1, None],
            y=[y0, y1, None],
            z=[z0, z1, None],
            mode="lines",
            line=dict(color="gray", width=1)
        ))
    
    fig.show()
```

---

## Conclusion

This roadmap provides a comprehensive guide for building a Cognee-based Graph RAG system in the TEZ experimental environment. The three integration options allow for flexible experimentation and gradual migration from prototype to production.

### Quick Start Summary

1. **Setup Environment** (5 min)
   ```bash
   cd /LAB/@thesis/tez/experimental/cognee-experiments
   mamba env create -f environment.yml
   mamba activate cognee-tez
   ```

2. **Configure** (5 min)
   ```bash
   cp .env.example .env
   # Edit .env with your Neo4j/PostgreSQL/LiteLLM credentials
   ```

3. **Verify** (2 min)
   ```bash
   python scripts/verify_setup.py
   ```

4. **Experiment**
   ```bash
   python examples/01_basic_ingestion.py
   ```

### Key Principles

- **Database Isolation:** Always use `cognee_experiments` database, never `tez`
- **LiteLLM Integration:** Leverage TEZ's LiteLLM proxy for cost-effective LLM access
- **Gradual Migration:** Start with Option 1, move to Option 2/3 as needed
- **Test Early:** Write tests for DataPoints, tasks, and full workflows
- **Document Patterns:** Capture successful patterns for reuse

### Support & Resources

- **Project Docs:** `/LAB/@thesis/tez/experimental/cognee-experiments/docs/`
- **SSOT:** `/LAB/@doc/babel/cognee`
- **TEZ Stack:** `/LAB/@thesis/tez/AGENTS.md`
- **Cognee GitHub:** https://github.com/topoteretes/cognee

---

## Appendix A: Mamba Troubleshooting

### Issue: "mamba: command not found"

**Solution:** Install micromamba (lightweight version):
```bash
# Install micromamba
"${SHELL}" <(curl -L micro.mamba.pm/install.sh)

# Restart shell or source rc file
source ~/.bashrc  # or ~/.zshrc

# Now use micromamba instead of mamba
micromamba env create -f environment.yml
```

### Issue: "PackagesNotFoundError"

**Solution:** Some packages might not be in conda-forge. Use pip fallback:
```yaml
# In environment.yml, move problematic packages to pip section:
dependencies:
  - python=3.11
  - pip
  - psycopg2-binary
  - pip:
      - cognee==0.5.2  # Use pip for this
```

### Issue: "Solving environment: failed"

**Solution:** Clear cache and retry:
```bash
mamba clean --all
mamba env create -f environment.yml --force
```

### Issue: Wrong Python version in environment

**Solution:** Check which Python is being used:
```bash
which python
# Should show: .../envs/cognee-tez/bin/python

# If wrong, reactivate:
mamba deactivate
mamba activate cognee-tez
```

### Issue: "ImportError: No module named 'cognee'"

**Solution:** Environment not activated:
```bash
# Check current environment
conda info --envs

# Activate correct one
mamba activate cognee-tez

# Verify
python -c "import cognee; print(cognee.__version__)"
```

### Issue: psycopg2 installation fails

**Solution:** Use psycopg2-binary (pre-built) instead of psycopg2:
```yaml
# environment.yml
dependencies:
  - psycopg2-binary  # NOT psycopg2
```

If still failing, install system PostgreSQL development libraries:
```bash
# Ubuntu/Debian
sudo apt-get install libpq-dev

# macOS with Homebrew
brew install postgresql

# Then recreate environment
mamba env remove -n cognee-tez
mamba env create -f environment.yml
```

### Issue: Slow environment creation

**Solution:** Use mamba instead of conda, and use lock files:
```bash
# Create lock file once
conda env export > environment-lock.yml

# Others can use lock file for faster installs
mamba env create -f environment-lock.yml
```

---

**Document Status:** Version 1.3 - Mamba Edition  
**Next Review:** 2026-05-22  
**Maintainer:** TEZ Core Team

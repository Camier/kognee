# TEZ - Graph RAG Experiments

Multi-project ethnopharmacology RAG: Neo4j knowledge graph + Milvus vector search + LiteLLM proxy.

## Projects

| Project | Stack | Port | Test |
|---------|-------|------|------|
| graph_rag | Python 3.11+ / FastAPI + Neo4j + Milvus | :8000 | `pytest` (80% gate) |
| frontend | Node 20+ / Nuxt 3 + Vue 3 + Pinia | :3000 | `npm run test` |

## Build / Test Commands

### Backend (graph_rag)

```bash
cd graph_rag
pip install -e ".[dev]"          # Core + dev dependencies

# Linting
ruff check src/ tests/            # Check code
ruff format src/ tests/           # Format code

# Type checking
mypy src/ --ignore-missing-imports

# Testing
pytest tests/test_file.py::test_function -v  # Single test
pytest -m unit                   # Unit tests only
pytest -m integration            # Integration tests only
pytest -m "not slow"            # Skip slow tests
pytest tests/ -v --cov=src --cov-fail-under=80  # Full suite
```

### Frontend (frontend)

```bash
cd frontend
npm ci                           # Clean install
npm run lint                     # ESLint
npm run lint:fix                # ESLint auto-fix
npm run test                    # Vitest unit tests
npm run test:e2e                # Playwright E2E
npm run build                   # Production build
npm run dev                     # Dev server
```

### Infrastructure

```bash
docker compose up -d neo4j milvus redis
curl http://localhost:8000/health      # Backend health
```

## Code Style Guidelines

### Python (graph_rag)

| Convention | Rule |
|------------|------|
| **Formatting** | ruff format |
| **Linting** | ruff check |
| **Type Check** | mypy strict (`--ignore-missing-imports`) |
| **Imports** | Absolute via `graph_rag.src` |
| **Pydantic** | v2 only |
| **Testing** | pytest with fixtures in `conftest.py` |

**Required patterns:**
```python
# Import torch at function level
def generate_embeddings(text: str) -> list[float]:
    import torch  # Lazy import
    ...

# Use UNWIND for batch Cypher
query = """
UNWIND $records AS record
MERGE (e:Entity {id: record.id})
"""

# Scripts must support --dry-run
class DataImporter:
    def run(self, dry_run: bool = False) -> None:
        if dry_run:
            self._preview()
        else:
            self._execute()
```

### TypeScript/JavaScript (frontend)

| Convention | Rule |
|------------|------|
| **Formatting** | Prettier (via ESLint) |
| **Linting** | ESLint flat config |
| **Framework** | Vue 3 script-setup only |
| **State** | Pinia stores only |
| **SSR** | Disabled (`ssr: false`) |

**Required patterns:**
```typescript
// Type-based props
const props = defineProps<{ query: string; results: SearchResult[] }>();

// Pinia store
export const useQueryStore = defineStore('query', () => {
  const history = ref<Query[]>([]);
  return { history };
});
```

## Cross-Cutting Rules

| Rule | Description |
|------|-------------|
| **Zero mocks** | No `vi.mock`, `jest.mock`, `unittest.mock` |
| **No type suppression** | No `as any`, `@ts-ignore` |
| **No secrets** | `.env` in `.gitignore`, secrets in `~/.007` |
| **Scoped edits** | One subproject per task |

## Anti-Patterns

- `import torch` at module level (use function-level)
- Individual Cypher queries in loops (use `UNWIND`)
- Scripts without `--dry-run` support
- Direct LLM API calls (use LiteLLM at `:4000/v1`)
- Enabling SSR in frontend
- State outside Pinia stores
- Hardcoded entity colors

## Environment Variables

| Variable | Default | Description |
|----------|---------|-------------|
| `NEO4J_URI` | `bolt://localhost:7687` | Neo4j |
| `NEO4J_DATABASE` | `tez` | Database name |
| `MILVUS_HOST` | `localhost:19530` | Milvus |
| `LITELLM_API_BASE` | `http://localhost:4000/v1` | LLM proxy |

## CI/CD

| Workflow | Checks |
|----------|--------|
| `ci-backend.yml` | ruff, pip-compile, mypy strict, pytest 80% |
| `ci-frontend.yml` | ESLint, TypeScript, build, Playwright E2E |

## Search Scope

**Scan:** `frontend/`, `graph_rag/`
**Avoid:** `infra/milvus/volumes/**`, `data/extractions/**`, `*.venv/**`, `node_modules/**`

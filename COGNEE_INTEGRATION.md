# Cognee Integration with TEZ Graph RAG

## Installation Summary

Cognee 0.5.2 installed successfully with minimal dependencies.

## Core API Functions

| Function | Purpose | Key Parameters |
|----------|---------|----------------|
| `add(data, dataset_name)` | Ingest data (text, files, URLs) | data, dataset_name, preferred_loaders |
| `cognify(datasets)` | Process into knowledge graph | datasets, graph_model, chunker |
| `search(query, query_type)` | Query knowledge graph | query_text, query_type, top_k |
| `datasets()` | List/manage datasets | - |
| `delete(data_id, dataset_id)` | Remove data | data_id, dataset_id |
| `update(data_id, data)` | Update data | data_id, data |

## Workflow Pattern

```python
# 1. Add data
await cognee.add("/path/to/document.pdf", "dataset_name")

# 2. Process into knowledge graph
await cognee.cognify("dataset_name")

# 3. Query the graph
results = await cognee.search("What is the topic?", top_k=10)
```

## Integration Points with TEZ Infrastructure

### Current TEZ Stack
- **Neo4j** (:7687) - Graph database
- **Milvus** (:19530) - Vector search
- **LiteLLM** (:4000) - LLM proxy

### Cognee Configuration
Cognee uses:
- **LanceDB** - Vector storage (default: local file)
- **Relational DB** - Default SQLite (configurable)
- **LLM API** - Via LLM_API_KEY env var

### Integration Options

**Option 1: Use Cognee as-is (simplest)**
- Keep Cognee's internal databases
- Use Cognee's search API directly from TEZ frontend
- LiteLLM proxy configured via LLM_API_KEY

**Option 2: Sync to TEZ databases (advanced)**
- Configure Cognee to use Neo4j/Milvus
- Custom graph model mapping
- Requires Cognee config customization

**Option 3: Hybrid approach**
- Cognee for initial RAG processing
- Export results to TEZ for graph viz/analytics
- Separate indexing strategies

## Next Steps

1. **Configure LLM access** (requirement for cognify)
   - Set `LLM_API_KEY` environment variable
   - Or configure LiteLLM proxy endpoint

2. **Test basic ingestion**
   - Add sample document
   - Run cognify
   - Query results

3. **Integration design decision**
   - Choose integration approach (Options 1-3 above)
   - Document data flow requirements

4. **Documentation**
   - Add examples to experimental/cognee-experiments/
   - Create sample scripts for common use cases

## Environment Notes

- **Multi-user mode**: Enabled by default (0.5.0+)
  - Set `ENABLE_BACKEND_ACCESS_CONTROL=false` to disable
- **Vector DB**: LanceDB (local file storage)
- **Relational DB**: SQLite (configurable via `relational_config`)

## Dependencies Added

```
cognee==0.5.2
uvicorn==0.40.0  # Fixed version conflict
```

## Known Issues

- Missing optional dependencies (warnings shown):
  - `protego>=0.1` - robots.txt parsing
  - `playwright>=1.9.0` - web scraping

- MiniMax via LiteLLM (`openai/minimax/...`) can fail during `cognify` structured-output
tool calls in some environments when using the default Instructor backend.
  If this occurs, switch `STRUCTURED_OUTPUT_FRAMEWORK=baml` (and install `cognee[baml]`)
  and set dedicated BAML routing env vars (do not rely on `LLM_*` values):

  ```bash
  BAML_LLM_PROVIDER=openai
  BAML_LLM_MODEL=openai/minimax/minimax-m2.5
  BAML_LLM_ENDPOINT=http://localhost:4000/v1
  BAML_LLM_API_KEY=sk-litellm-...
  ```

  If these are missing, BAML defaults may try `gpt-5-mini` and cause auth/routing failures.

Install if needed: `pip install protego playwright`

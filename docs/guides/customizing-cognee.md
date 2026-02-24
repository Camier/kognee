---
source: https://docs.cognee.ai/guides/customizing-cognee
---

# Customizing Cognee

This section provides guides for customizing Cognee, including custom tasks, pipelines, and advanced configuration.

---

## Custom Prompts

A minimal guide to shaping graph extraction with a custom LLM prompt. You'll pass your prompt via `custom_prompt` to `cognee.cognify()` to control entity types, relationship labels, and extraction rules.

### Prerequisites

Before you start:
- Complete Quickstart to understand basic operations
- Ensure you have LLM Providers configured
- Have some text or files to process

---

### Code in Action

```python
import asyncio
import cognee
from cognee.api.v1.search import SearchType

custom_prompt = """
Extract only people and cities as entities.
Connect people to cities with the relationship "lives_in".
Ignore all other entities.
"""

async def main():
    await cognee.add([
        "Alice moved to Paris in 2010, while Bob has always lived in New York.",
        "Andreas was born in Venice, but later settled in Lisbon.",
        "Diana and Tom were born and raised in Helsingy. Diana currently resides in Berlin, while Tom never moved."
    ])
    await cognee.cognify(custom_prompt=custom_prompt)

    res = await cognee.search(
        query_type=SearchType.GRAPH_COMPLETION,
        query_text="Where does Alice live?",
    )
    print(res)

if __name__ == "__main__":
    asyncio.run(main())
```

> **Note:** This simple example uses a few strings for demonstration. In practice, you can add multiple documents, files, or entire datasets - the custom prompt processing works the same way across all your data.

---

### What Just Happened

#### Step 1: Add Your Data

```python
await cognee.add([
    "Alice moved to Paris in 2010, while Bob has always lived in New York.",
    "Andreas was born in Venice, but later settled in Lisbon.",
    "Diana and Tom were born and raised in Helsingy. Diana currently resides in Berlin, while Tom never moved."
])
```

This adds text data to Cognee using the standard `add` function. The same approach works with multiple documents, files, or entire datasets.

---

#### Step 2: Write a Custom Prompt

```python
custom_prompt = """
Extract only people and cities as entities.
Connect people to cities with the relationship "lives_in".
Ignore all other entities.
"""
```

The custom prompt overrides the default system prompt used during entity/relationship extraction. It constrains node types, enforces relationship naming, and reduces noise.

> **Note:** `custom_prompt` is ignored when `temporal_cognify=True`.

---

#### Step 3: Cognify with Your Custom Prompt

```python
await cognee.cognify(custom_prompt=custom_prompt)
```

This processes your data using the custom prompt to control extraction behavior. You can also scope to specific datasets by passing the `datasets` parameter.

---

#### Step 4: Ask Questions

```python
res = await cognee.search(
    query_type=SearchType.GRAPH_COMPLETION,
    query_text="Where does Alice live?",
)
```

Use `SearchType.GRAPH_COMPLETION` to get answers that leverage your custom extraction rules.

---

### Additional Examples

Additional examples about Custom prompts are available on our [GitHub](https://github.com).

---

### Related Documentation

- **Core Concepts** — Understand knowledge graph fundamentals
- **Ontology Quickstart** — Learn about ontology integration
- **API Reference** — Explore API endpoints

---

## Memify Quickstart

### What Memify Does

- Pulls a subgraph (or whole graph) into a mini-pipeline
- Applies enrichment tasks to create new nodes/edges from existing context
- Defaults: extracts relevant chunks and adds coding rule associations

---

### Code in Action

```python
import asyncio
import cognee
from cognee import SearchType

async def main():
    # 1) Add two short chats and build a graph
    await cognee.add([
        "We follow PEP8. Add type hints and docstrings.",
        "Releases should not be on Friday. Susan must review PRs.",
    ], dataset_name="rules_demo")
    await cognee.cognify(datasets=["rules_demo"])  # builds graph

    # 2) Enrich the graph (uses default memify tasks)
    await cognee.memify(dataset="rules_demo")

    # 3) Query the new coding rules
    rules = await cognee.search(
        query_type=SearchType.CODING_RULES,
        query_text="List coding rules",
        node_name=["coding_agent_rules"],
    )
    print("Rules:", rules)

asyncio.run(main())
```

---

### What Just Happened

#### Step 1: Build Your Knowledge Graph

```python
await cognee.add([
    "We follow PEP8. Add type hints and docstrings.",
    "Releases should not be on Friday. Susan must review PRs.",
], dataset_name="rules_demo")
await cognee.cognify(datasets=["rules_demo"])
```

First, create your knowledge graph using the standard add → cognify workflow. Memify works on existing graphs, so you need this foundation first.

---

#### Step 2: Enrich with Memify

```python
await cognee.memify(dataset="rules_demo")
```

This runs the default memify tasks on your existing graph. No data parameter means it processes the existing graph, optionally filtering with node_name and node_type.

---

#### Step 3: Query Enriched Data

```python
rules = await cognee.search(
    query_type=SearchType.CODING_RULES,
    query_text="List coding rules",
    node_name=["coding_agent_rules"],
)
```

Search for the newly created derived facts using specialized search types like SearchType.CODING_RULES.

---

### Customizing Tasks (Optional)

```python
from cognee.modules.pipelines.tasks.task import Task
from cognee.tasks.memify.extract_subgraph_chunks import extract_subgraph_chunks
from cognee.tasks.codingagents.coding_rule_associations import add_rule_associations

await cognee.memify(
    extraction_tasks=[Task(extract_subgraph_chunks)],
    enrichment_tasks=[Task(add_rule_associations, rules_nodeset_name="coding_agent_rules")],
    dataset="rules_demo",
)
```

You can customize the memify pipeline by specifying your own extraction and enrichment tasks.

---

### What Happens Under the Hood

The default memify tasks are equivalent to:
- Extraction: Task(extract_subgraph_chunks) - pulls relevant chunks from your graph
- Enrichment: Task(add_rule_associations, rules_nodeset_name="coding_agent_rules") - creates new associations and rules

This creates derived knowledge without re-processing your original data.

---

### Additional Examples

Additional examples about Memify are available on our GitHub.

---

**Before you start:**
- Complete Quickstart to understand basic operations
- Ensure you have LLM Providers configured
- Have an existing knowledge graph (add → cognify completed)

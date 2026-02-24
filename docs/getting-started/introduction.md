<!-- Source: https://docs.cognee.ai/getting-started/introduction -->

# Introduction

Cognee organizes your data into AI memory.

Give Cognee your documents, and it creates a graph of raw information, extracted concepts, and meaningful relationships you can query.

## Why AI Memory Matters

When you call an LLM, each request is stateless: it doesn't remember what happened in the last call, and it doesn't know about the rest of your documents. That makes it hard to build applications that actually use your documents and carry context forward. You need a memory layer that can link your documents together and create the right context for every LLM call.

## How Cognee Works

When it comes to your data, Cognee knows what matters. There are three key operations in Cognee:

- **.add** — Prepare for cognification  
  Send in your data asynchronously. Cognee cleans and prepares your data so that the memory layer can be created.

- **.cognify** — Build a knowledge graph with embeddings  
  Cognee splits your documents into chunks, extract entities, relations, and links it all into a queryable graph, that serves as the basis for the memory layer.

- **.search** — Query with context  
  Queries combine vector similarity with graph traversal. Depending on the mode, cognee can fetch raw nodes, explore relationships, or generate natural-language answers through RAG. It always creates the right context for the LLM.

- **.memify** — Semantic enrichment of the graph (coming soon, stay tuned)  
  Enhance the knowledge graph with semantic understanding and deeper contextual relationships.

## Ready to Get Started?

**SET UP YOUR ENVIRONMENT**

[Installation Guide](https://docs.cognee.ai/getting-started/installation) — Set up your environment and install Cognee to start building AI memory.

**RUN YOUR FIRST EXAMPLE**

[Quickstart Tutorial](https://docs.cognee.ai/getting-started/quickstart) — Get started with Cognee by running your first knowledge graph example.

**KEEP EXPLORING**

[Core Concepts](https://docs.cognee.ai/core-concepts/overview) — Dive deeper into Cognee's powerful features and capabilities.

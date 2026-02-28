#!/usr/bin/env python3
"""Multi-hop discovery: traverse graph to find paths between concepts.

This POC implements multi-hop graph traversal to discover connections like:
"Kanna -> Fermentation -> mesembrine -> PDE4/SERT -> neuroinflammation -> addiction"

Usage:
    python discover_paths.py \
        --query "How does Kanna relate to addiction treatment?" \
        --max-hops 5 \
        --dataset ethnopharma_corpus \
        --out results/paths.json
"""

from __future__ import annotations

import argparse
import asyncio
import json
import logging
import os
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from dotenv import load_dotenv
from tenacity import retry, stop_after_attempt, wait_exponential, retry_if_exception_type, before_sleep_log

logger = logging.getLogger(__name__)
_COT_FALLBACK_LOGGED = False

# Timeout constants
SEARCH_TIMEOUT = int(os.getenv("SEARCH_TIMEOUT_SECONDS", "120"))

load_dotenv()

# Try to import common utilities, fallback for direct execution
try:
    from scripts.academic.academic_pipeline_common import (
        ensure_run_id,
        utc_timestamp,
        write_json,
    )
except ImportError:
    def ensure_run_id(run_id: str | None) -> str:
        if run_id:
            return run_id
        return datetime.now(timezone.utc).isoformat().replace(":", "-")

    def utc_timestamp() -> str:
        return datetime.now(timezone.utc).isoformat()

    def write_json(path: Path, payload: Any) -> None:
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open("w", encoding="utf-8") as handle:
            json.dump(payload, handle, indent=2, ensure_ascii=False)
            handle.write("\n")


@dataclass
class DiscoveryHop:
    """A single hop in the discovery path."""
    concept: str
    evidence: list[dict[str, Any]] = field(default_factory=list)
    relationships: list[str] = field(default_factory=list)


@dataclass
class DiscoveryPath:
    """A complete path discovered through multi-hop traversal."""
    query: str
    hops: list[DiscoveryHop]
    path_text: str
    confidence: float
    discovered_at: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())


@retry(
    stop=stop_after_attempt(3),
    wait=wait_exponential(multiplier=1, min=2, max=30),
    retry=retry_if_exception_type((ConnectionError, TimeoutError, asyncio.TimeoutError)),
    before_sleep=before_sleep_log(logger, logging.WARNING),
    reraise=True,
)
async def _search_with_retry(cognee, query_text: str, query_type, top_k: int, datasets: list[str] | None = None):
    """Cognee search with retry logic for transient network errors."""
    return await cognee.search(
        query_text=query_text,
        query_type=query_type,
        top_k=top_k,
        datasets=datasets,
    )


def _resolve_cot_query_type(search_type_cls: Any):
    """Resolve CoT query type with compatibility fallback."""
    global _COT_FALLBACK_LOGGED
    cot_query_type = getattr(search_type_cls, "GRAPH_COMPLETION_COT", None)
    if cot_query_type is not None:
        return cot_query_type
    if not _COT_FALLBACK_LOGGED:
        logger.warning("SearchType.GRAPH_COMPLETION_COT unavailable; falling back to GRAPH_COMPLETION")
        _COT_FALLBACK_LOGGED = True
    return search_type_cls.GRAPH_COMPLETION


async def discover_concepts(
    query: str,
    dataset: str | None = None,
    top_k: int = 10,
) -> list[dict[str, Any]]:
    """Discover relevant concepts for a query using GRAPH_COMPLETION."""
    import cognee
    from cognee.api.v1.search import SearchType

    try:
        results = await asyncio.wait_for(
            _search_with_retry(
                cognee,
                f"What are the key concepts, entities, and substances related to: {query}",
                SearchType.GRAPH_COMPLETION,
                top_k,
                [dataset] if dataset else None,
            ),
            timeout=SEARCH_TIMEOUT,
        )
    except asyncio.TimeoutError:
        logger.warning(f"GRAPH_COMPLETION search timed out for query: {query[:50]}")
        results = []

    return _normalize_results(results)


async def get_graph_context(
    concept: str,
    dataset: str | None = None,
    top_k: int = 5,
) -> dict[str, Any]:
    """Get graph context for a concept including related entities and relationships."""
    import cognee
    from cognee.api.v1.search import SearchType

    # Get related concepts via graph traversal
    try:
        graph_results = await asyncio.wait_for(
            _search_with_retry(
                cognee,
                f"What concepts and entities are connected to {concept}? List relationships.",
                SearchType.GRAPH_COMPLETION,
                top_k,
                [dataset] if dataset else None,
            ),
            timeout=SEARCH_TIMEOUT,
        )
    except asyncio.TimeoutError:
        logger.warning(f"GRAPH_COMPLETION timed out for concept: {concept[:50]}")
        graph_results = None

    # Get evidence chunks
    try:
        evidence = await asyncio.wait_for(
            _search_with_retry(
                cognee,
                concept,
                SearchType.CHUNKS,
                top_k,
                [dataset] if dataset else None,
            ),
            timeout=SEARCH_TIMEOUT,
        )
    except asyncio.TimeoutError:
        logger.warning(f"CHUNKS timed out for concept: {concept[:50]}")
        evidence = []

    return {
        "concept": concept,
        "graph_context": _extract_text(graph_results),
        "evidence": _normalize_results(evidence),
    }


async def trace_connection(
    start_concept: str,
    end_concept: str,
    dataset: str | None = None,
) -> dict[str, Any]:
    """Trace a direct connection between two concepts."""
    import cognee
    from cognee.api.v1.search import SearchType

    # Use chain-of-thought for reasoning about connections
    cot_query_type = _resolve_cot_query_type(SearchType)
    try:
        reasoning = await asyncio.wait_for(
            _search_with_retry(
                cognee,
                f"""Explain step by step how {start_concept} is connected to {end_concept}.
                What is the chain of evidence or biological/chemical pathway linking these concepts?
                List each intermediate concept.""",
                cot_query_type,
                5,
                [dataset] if dataset else None,
            ),
            timeout=SEARCH_TIMEOUT * 2,  # CoT takes longer
        )
    except asyncio.TimeoutError:
        logger.warning(f"GRAPH_COMPLETION_COT timed out for: {start_concept} -> {end_concept}")
        reasoning = None

    return {
        "start": start_concept,
        "end": end_concept,
        "reasoning": _extract_text(reasoning),
        "intermediate_concepts": _extract_concepts_from_reasoning(_extract_text(reasoning)),
    }


def _normalize_results(results: Any) -> list[dict[str, Any]]:
    """Normalize search results to a consistent format."""
    if not results:
        return []

    if isinstance(results, list):
        normalized = []
        for item in results:
            if isinstance(item, dict):
                normalized.append({
                    "text": item.get("text") or item.get("content") or str(item),
                    "id": item.get("id") or item.get("chunk_id") or "",
                    "document_id": item.get("document_id") or item.get("source_id") or "",
                    "score": item.get("score", 0),
                })
            elif hasattr(item, "text"):
                # Handle SearchResult objects
                normalized.append({
                    "text": getattr(item, "text", str(item)),
                    "id": getattr(item, "id", ""),
                    "document_id": getattr(item, "document_id", ""),
                    "score": getattr(item, "score", 0),
                })
            else:
                normalized.append({"text": str(item), "id": "", "document_id": "", "score": 0})
        return normalized

    return [{"text": str(results), "id": "", "document_id": "", "score": 0}]


def _extract_text(result: Any) -> str:
    """Extract text from various result formats."""
    if result is None:
        return ""

    if isinstance(result, str):
        return result

    if isinstance(result, list):
        texts = []
        for item in result:
            if isinstance(item, dict):
                text = item.get("text") or item.get("content") or item.get("answer", "")
                if text:
                    texts.append(str(text))
            elif hasattr(item, "text"):
                texts.append(getattr(item, "text", ""))
            else:
                texts.append(str(item))
        return " ".join(texts)

    if isinstance(result, dict):
        return result.get("text") or result.get("content") or result.get("answer", "")

    return str(result)


def _extract_concepts_from_reasoning(reasoning_text: str) -> list[str]:
    """Extract potential concepts from reasoning text."""
    import re

    if not reasoning_text:
        return []

    # Look for capitalized words, scientific terms, chemical names
    patterns = [
        r'\b([A-Z][a-z]+(?:\s+[a-z]+)?)\b',  # Capitalized words
        r'\b([A-Z]{2,})\b',  # Acronyms like PDE4, SERT
        r'\b(\d+[A-Za-z]+)\b',  # Chemical-like terms
    ]

    concepts = set()
    for pattern in patterns:
        matches = re.findall(pattern, reasoning_text)
        concepts.update(matches)

    # Filter out common words and short terms
    stop_words = {"The", "This", "These", "Those", "What", "How", "When", "Where", "Why",
                  "In", "On", "At", "To", "For", "And", "But", "Or", "Is", "Are", "Was", "Were"}

    return [c for c in sorted(concepts) if c not in stop_words and len(c) > 2][:20]


async def multi_hop_discovery(
    query: str,
    max_hops: int = 5,
    dataset: str | None = None,
    top_k: int = 10,
    seed_concepts: list[str] | None = None,
) -> dict[str, Any]:
    """Perform multi-hop discovery to find paths through the knowledge graph.

    Args:
        query: The discovery query (e.g., "How does Kanna relate to addiction treatment?")
        max_hops: Maximum number of hops to traverse
        dataset: Optional dataset to scope the search
        top_k: Number of results per search
        seed_concepts: Optional starting concepts (if None, will discover from query)

    Returns:
        Dictionary with discovered paths, concepts, and evidence
    """
    import cognee
    from cognee.api.v1.search import SearchType

    discovered_paths: list[dict[str, Any]] = []
    visited_concepts: set[str] = set()
    all_evidence: list[dict[str, Any]] = []

    # Step 1: Get initial concepts
    if seed_concepts:
        initial_concepts = seed_concepts
    else:
        print(f"Discovering initial concepts for: {query[:50]}...")
        initial_results = await discover_concepts(query, dataset, top_k)
        initial_concepts = _extract_concepts_from_reasoning(
            " ".join([r.get("text", "") for r in initial_results])
        )

        # Also try GRAPH_COMPLETION for concept discovery
        try:
            completion_result = await asyncio.wait_for(
                _search_with_retry(
                    cognee,
                    f"List the key concepts, substances, and biological mechanisms related to: {query}",
                    SearchType.GRAPH_COMPLETION,
                    top_k,
                    [dataset] if dataset else None,
                ),
                timeout=SEARCH_TIMEOUT,
            )
            additional_concepts = _extract_concepts_from_reasoning(_extract_text(completion_result))
            initial_concepts = list(set(initial_concepts + additional_concepts))[:15]
        except asyncio.TimeoutError:
            pass

    if not initial_concepts:
        # Fallback: use query words as seeds
        initial_concepts = [w for w in query.split() if len(w) > 3][:5]

    print(f"Initial concepts discovered: {initial_concepts[:10]}")

    # Step 2: Build graph context for each initial concept
    concept_graphs: dict[str, dict[str, Any]] = {}
    for concept in initial_concepts[:max_hops]:
        if concept.lower() in visited_concepts:
            continue
        visited_concepts.add(concept.lower())

        print(f"  Getting context for: {concept}")
        context = await get_graph_context(concept, dataset, top_k)
        concept_graphs[concept] = context
        all_evidence.extend(context.get("evidence", []))

    # Step 3: Trace connections between concept pairs
    connection_paths: list[dict[str, Any]] = []
    concepts_list = list(concept_graphs.keys())

    for i in range(len(concepts_list) - 1):
        for j in range(i + 1, min(i + 3, len(concepts_list))):  # Connect to next 2 concepts
            start = concepts_list[i]
            end = concepts_list[j]

            print(f"  Tracing: {start} -> {end}")
            try:
                connection = await trace_connection(start, end, dataset)
                if connection.get("reasoning"):
                    connection_paths.append(connection)

                    # Add intermediate concepts to visited set
                    for intermediate in connection.get("intermediate_concepts", []):
                        if intermediate.lower() not in visited_concepts:
                            visited_concepts.add(intermediate.lower())
            except Exception as e:
                logger.warning(f"Failed to trace {start} -> {end}: {e}")

    # Step 4: Build final synthesis
    print("Building final synthesis...")
    cot_query_type = _resolve_cot_query_type(SearchType)
    try:
        synthesis = await asyncio.wait_for(
            _search_with_retry(
                cognee,
                f"""Based on the discovered connections, explain the pathway:
                {query}

                Concepts found: {', '.join(concepts_list)}
                Key relationships: {'; '.join([p.get('reasoning', '')[:200] for p in connection_paths[:3]])}

                Provide a coherent explanation of how these concepts connect.""",
                cot_query_type,
                5,
                [dataset] if dataset else None,
            ),
            timeout=SEARCH_TIMEOUT * 2,
        )
    except asyncio.TimeoutError:
        synthesis = None
        logger.warning("Final synthesis timed out")

    # Deduplicate evidence
    seen_evidence = set()
    unique_evidence = []
    for e in all_evidence:
        text = e.get("text", "")[:100]
        if text and text not in seen_evidence:
            seen_evidence.add(text)
            unique_evidence.append(e)

    return {
        "query": query,
        "max_hops": max_hops,
        "dataset": dataset,
        "discovered_at": datetime.now(timezone.utc).isoformat(),
        "initial_concepts": initial_concepts,
        "concept_graphs": {
            k: {
                "concept": v["concept"],
                "graph_context": v["graph_context"][:500] if v.get("graph_context") else "",
                "evidence_count": len(v.get("evidence", [])),
            }
            for k, v in concept_graphs.items()
        },
        "connection_paths": [
            {
                "start": p["start"],
                "end": p["end"],
                "reasoning": p["reasoning"][:1000] if p.get("reasoning") else "",
                "intermediate_concepts": p.get("intermediate_concepts", []),
            }
            for p in connection_paths
        ],
        "all_concepts_discovered": sorted(visited_concepts),
        "synthesis": _extract_text(synthesis),
        "evidence": unique_evidence[:top_k * 3],  # Limit evidence in output
        "statistics": {
            "total_concepts": len(visited_concepts),
            "total_paths": len(connection_paths),
            "total_evidence": len(unique_evidence),
        },
    }


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Multi-hop discovery: find paths between concepts in the knowledge graph."
    )
    parser.add_argument(
        "--query", "-q",
        required=True,
        help="Discovery query (e.g., 'How does Kanna relate to addiction treatment?')",
    )
    parser.add_argument(
        "--max-hops",
        type=int,
        default=5,
        help="Maximum number of hops to traverse (default: 5)",
    )
    parser.add_argument(
        "--dataset", "-d",
        default=None,
        help="Dataset to search (e.g., 'ethnopharma_corpus')",
    )
    parser.add_argument(
        "--top-k",
        type=int,
        default=10,
        help="Number of results per search (default: 10)",
    )
    parser.add_argument(
        "--seed-concepts",
        nargs="+",
        default=None,
        help="Optional starting concepts (space-separated)",
    )
    parser.add_argument(
        "--run-id",
        default="",
        help="Optional run identifier",
    )
    parser.add_argument(
        "--out",
        type=Path,
        required=True,
        help="Output JSON file",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Generate placeholder results without calling Cognee",
    )
    return parser


async def run_discovery(args: argparse.Namespace) -> dict[str, Any]:
    """Run the discovery process."""
    if args.dry_run:
        return {
            "query": args.query,
            "max_hops": args.max_hops,
            "dataset": args.dataset,
            "discovered_at": datetime.now(timezone.utc).isoformat(),
            "dry_run": True,
            "message": "Dry run - no actual discovery performed",
            "sample_path": f"Kanna -> Fermentation -> mesembrine -> PDE4/SERT -> neuroinflammation -> addiction",
        }

    return await multi_hop_discovery(
        query=args.query,
        max_hops=args.max_hops,
        dataset=args.dataset,
        top_k=args.top_k,
        seed_concepts=args.seed_concepts,
    )


def main() -> int:
    args = build_parser().parse_args()

    run_id = ensure_run_id(args.run_id)

    try:
        result = asyncio.run(run_discovery(args))
    except Exception as exc:
        print(f"Discovery failed: {exc}")
        return 2

    # Add metadata
    result["run_id"] = run_id

    write_json(args.out, result)

    print(f"Discovery complete -> {args.out}")
    print(f"  Concepts discovered: {result.get('statistics', {}).get('total_concepts', 'N/A')}")
    print(f"  Paths found: {result.get('statistics', {}).get('total_paths', 'N/A')}")
    print(f"  Evidence items: {result.get('statistics', {}).get('total_evidence', 'N/A')}")

    return 0


if __name__ == "__main__":
    raise SystemExit(main())

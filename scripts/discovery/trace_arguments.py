#!/usr/bin/env python3
"""Trace and build argument chains across sections and papers.

This module provides utilities for:
1. Tracing argument chains between concepts
2. Building evidence networks around concepts
3. Connecting findings across papers
4. Building structured reasoning chains (via 'chain' subcommand)

The 'chain' subcommand produces output matching the architecture schema:
{
  "reasoning_chains": [{
    "chain_id": "RC-001",
    "thesis_claim": "...",
    "structure": {
      "premise_1": {"statement": "...", "evidence": ["doi:..."], "confidence": 0.91},
      "inference": {"statement": "...", "logical_form": "abductive", "confidence": 0.72}
    },
    "gaps": [{"description": "...", "severity": "moderate", "suggestion": "..."}]
  }],
  "alternative_chains": [...]
}
"""

from __future__ import annotations

import argparse
import asyncio
import json
import logging
import os
import re
from datetime import datetime, timezone
from enum import Enum
from pathlib import Path
from typing import Any

from dotenv import load_dotenv
from tenacity import retry, stop_after_attempt, wait_exponential, retry_if_exception_type, before_sleep_log

logger = logging.getLogger(__name__)
_COT_FALLBACK_LOGGED = False

SEARCH_TIMEOUT = int(os.getenv("SEARCH_TIMEOUT_SECONDS", "120"))
load_dotenv()

# Try to import common utilities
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

# =============================================================================
# Logical Form Detection (for structured reasoning chains)
# =============================================================================

class LogicalForm(str, Enum):
    """Types of logical inference."""
    DEDUCTIVE = "deductive"
    INDUCTIVE = "inductive"
    ABDUCTIVE = "abductive"


class GapSeverity(str, Enum):
    """Severity levels for reasoning gaps."""
    MINOR = "minor"
    MODERATE = "moderate"
    CRITICAL = "critical"


def _detect_logical_form(statement: str) -> LogicalForm:
    """Detect the logical form of a statement."""
    lower_stmt = statement.lower()

    # Abductive indicators (best explanation)
    abductive_patterns = [
        r'\bmay\b', r'\bcould\b', r'\bmight\b', r'\bpossibly\b',
        r'\bpotential\b', r'\bsuggests?\b', r'\bexplains?\b',
    ]
    for pattern in abductive_patterns:
        if re.search(pattern, lower_stmt):
            return LogicalForm.ABDUCTIVE

    # Deductive indicators (necessary conclusion)
    deductive_patterns = [
        r'\btherefore\b', r'\bmust\b', r'\bnecessarily\b',
        r'\bproves?\b', r'\bdemonstrates?\b',
    ]
    for pattern in deductive_patterns:
        if re.search(pattern, lower_stmt):
            return LogicalForm.DEDUCTIVE

    # Default to abductive for scientific claims
    return LogicalForm.ABDUCTIVE


def _extract_dois(text: str) -> list[str]:
    """Extract DOI references from text."""
    if not text:
        return []
    doi_pattern = r'(?:doi:|https?://doi\.org/)?(10\.\d{4,}/[^\s<>"\'\)\]\}]+)'
    return list(set(re.findall(doi_pattern, text, re.IGNORECASE)))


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


@retry(
    stop=stop_after_attempt(3),
    wait=wait_exponential(multiplier=1, min=2, max=30),
    retry=retry_if_exception_type((ConnectionError, TimeoutError, asyncio.TimeoutError)),
    before_sleep=before_sleep_log(logger, logging.WARNING),
    reraise=True,
)
async def _search_with_retry(cognee, query_text: str, query_type, top_k: int, datasets: list[str] | None = None):
    """Cognee search with retry logic."""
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


# =============================================================================
# Cypher queries for argument tracing
# =============================================================================
ARGUMENT_CHAIN_QUERY = """
// Find evidence chains connecting concepts
MATCH path = (c1:DocumentChunk)-[:MENTIONS*1..4]-(concept:Entity)-[:MENTIONS*1..4]-(c2:DocumentChunk)
WHERE c1 <> c2
AND c1.text CONTAINS $start_concept
AND c2.text CONTAINS $end_concept
RETURN
    c1.text as start_evidence,
    [node in nodes(path) WHERE node:Entity | node.name] as concepts_in_chain,
    c2.text as end_evidence,
    length(path) as chain_length
ORDER BY chain_length
LIMIT $limit
"""

EVIDENCE_NETWORK_QUERY = """
// Find all evidence connected to a central concept
MATCH (c:DocumentChunk)-[:MENTIONS]->(e:Entity)
WHERE e.name CONTAINS $concept
WITH e, collect(DISTINCT {chunk: c.text, document: c.document_id}) as evidence
RETURN e.name as entity, evidence
ORDER BY size(evidence) DESC
LIMIT $limit
"""


async def trace_argument_chain(
    start_concept: str,
    end_concept: str,
    dataset: str | None = None,
    max_length: int = 4,
    limit: int = 10,
) -> dict[str, Any]:
    """Trace an argument chain between two concepts."""
    import cognee
    from cognee.api.v1.search import SearchType

    # First try with INSIGHTS for semantic chains
    semantic_chain = await cognee.search(
        query_text=f"How does {start_concept} relate to {end_concept}? Trace the logical connection.",
        query_type=SearchType.GRAPH_COMPLETION,
        datasets=[dataset] if dataset else None,
        top_k=limit,
    )

    # Then try GRAPH_COMPLETION_COT for step-by-step reasoning
    cot_query_type = _resolve_cot_query_type(SearchType)
    reasoning_chain = await cognee.search(
        query_text=f"""Explain the connection between {start_concept} and {end_concept} step by step.
What is the chain of evidence or reasoning that links these concepts?""",
        query_type=cot_query_type,
        datasets=[dataset] if dataset else None,
        top_k=5,
    )

    return {
        "start_concept": start_concept,
        "end_concept": end_concept,
        "traced_at": datetime.now(timezone.utc).isoformat(),
        "semantic_chain": semantic_chain,
        "reasoning_chain": reasoning_chain,
    }


async def build_evidence_network(
    central_concept: str,
    dataset: str | None = None,
    depth: int = 2,
    limit: int = 20,
) -> dict[str, Any]:
    """Build a network of evidence around a central concept."""
    import cognee
    from cognee.api.v1.search import SearchType

    # Discover related concepts
    related = await cognee.search(
        query_text=f"What concepts, entities, and findings are related to {central_concept}?",
        query_type=SearchType.GRAPH_COMPLETION,
        datasets=[dataset] if dataset else None,
        top_k=limit,
    )

    # Get evidence for each direction
    evidence = await cognee.search(
        query_text=f"Find all evidence and findings about {central_concept}",
        query_type=SearchType.CHUNKS,
        datasets=[dataset] if dataset else None,
        top_k=limit,
    )

    return {
        "central_concept": central_concept,
        "network_depth": depth,
        "built_at": datetime.now(timezone.utc).isoformat(),
        "related_concepts": related,
        "supporting_evidence": evidence,
    }


async def connect_findings_across_papers(
    topic: str,
    dataset: str | None = None,
    synthesis_type: str = "comparative",
) -> dict[str, Any]:
    """Connect and synthesize findings across multiple papers on a topic."""
    import cognee
    from cognee.api.v1.search import SearchType

    synthesis_prompts = {
        "comparative": f"""Compare and connect findings about {topic} across different studies.
What are the consistent findings? What are the contradictions?
How do different papers build on or challenge each other?""",

        "chronological": f"""Trace the evolution of research on {topic} across papers.
How has understanding developed over time?
What are the key milestones and turning points?""",

        "thematic": f"""Organize findings about {topic} by themes.
What are the main research themes?
How do findings within each theme connect across papers?""",

        "gap_analysis": f"""Analyze the research on {topic} to identify gaps.
What questions remain unanswered?
What methodological limitations exist?
What future research is needed?""",
    }

    prompt = synthesis_prompts.get(synthesis_type, synthesis_prompts["comparative"])

    # Get evidence first
    evidence = await cognee.search(
        query_text=topic,
        query_type=SearchType.CHUNKS,
        datasets=[dataset] if dataset else None,
        top_k=30,
    )

    # Synthesize
    synthesis = await cognee.search(
        query_text=prompt,
        query_type=SearchType.GRAPH_COMPLETION,
        datasets=[dataset] if dataset else None,
        top_k=15,
    )

    return {
        "topic": topic,
        "synthesis_type": synthesis_type,
        "synthesized_at": datetime.now(timezone.utc).isoformat(),
        "evidence_count": len(evidence) if isinstance(evidence, list) else 1,
        "synthesis": synthesis,
    }


# =============================================================================
# Structured Reasoning Chain Construction
# =============================================================================

async def build_structured_reasoning_chain(
    thesis_claim: str,
    dataset: str | None = None,
    max_steps: int = 5,
    chain_id: str = "RC-001",
) -> dict[str, Any]:
    """Build a structured reasoning chain supporting a thesis claim.

    This produces output matching the discovery pipeline architecture schema
    with premises, inference, logical form, confidence scores, and gaps.

    Non-blocking: always produces at least one chain from any input.
    """
    import cognee
    from cognee.api.v1.search import SearchType

    premises: dict[str, dict[str, Any]] = {}
    gaps: list[dict[str, Any]] = []
    all_evidence: list[str] = []

    # Step 1: Discover relevant evidence and concepts
    cot_query_type = _resolve_cot_query_type(SearchType)
    try:
        discovery_result = await asyncio.wait_for(
            _search_with_retry(
                cognee,
                f"""Analyze the evidence related to this thesis: {thesis_claim}

                Identify:
                1. Key premises or findings that support or relate to this claim
                2. Evidence sources (studies, experiments, observations)
                3. Entities and mechanisms involved
                4. Any gaps or limitations in the evidence

                Structure your response as distinct premises.""",
                cot_query_type,
                15,
                [dataset] if dataset else None,
            ),
            timeout=SEARCH_TIMEOUT * 2,
        )
        discovery_text = _extract_text(discovery_result)
    except (asyncio.TimeoutError, Exception) as e:
        logger.warning(f"Discovery search failed: {e}")
        discovery_text = ""

    # Step 2: Extract evidence chunks
    try:
        evidence_result = await asyncio.wait_for(
            _search_with_retry(
                cognee,
                thesis_claim,
                SearchType.CHUNKS,
                10,
                [dataset] if dataset else None,
            ),
            timeout=SEARCH_TIMEOUT,
        )
        evidence_text = _extract_text(evidence_result)
        evidence_dois = _extract_dois(evidence_text)
    except (asyncio.TimeoutError, Exception) as e:
        logger.warning(f"Evidence search failed: {e}")
        evidence_text = ""
        evidence_dois = []

    # Step 3: Parse premises from discovery text
    if discovery_text:
        # Split into potential premises
        sentences = re.split(r'(?:^|\n)(?:\d+[.)]\s*|[-*]\s*|Premise\s*\d*[:.]?\s*)', discovery_text, flags=re.IGNORECASE)
        sentences = [s.strip() for s in sentences if s.strip() and len(s.strip()) > 20]

        for i, sentence in enumerate(sentences[:max_steps]):
            # Extract evidence for this premise
            premise_dois = _extract_dois(sentence)
            if not premise_dois:
                premise_dois = evidence_dois[:3]  # Use general evidence

            confidence = 0.5 + (0.1 * len(premise_dois))  # Boost for evidence
            confidence = min(0.95, max(0.3, confidence))

            premises[f"premise_{i + 1}"] = {
                "statement": sentence[:500],
                "evidence": premise_dois[:5],
                "confidence": round(confidence, 2),
            }
            all_evidence.extend(premise_dois)

    # Ensure at least one premise exists (non-blocking)
    if not premises:
        premises["premise_1"] = {
            "statement": f"Limited evidence available for: {thesis_claim[:100]}",
            "evidence": evidence_dois[:3],
            "confidence": 0.3,
        }
        gaps.append({
            "description": "Limited evidence discovered for thesis claim",
            "severity": "moderate",
            "suggestion": "Manual search for additional sources recommended",
        })

    # Step 4: Generate inference
    premise_statements = [p["statement"] for p in premises.values()]
    inference_prompt = f"""Based on these premises, what conclusion can be drawn?

Thesis: {thesis_claim}

Premises:
{chr(10).join(f'- {s[:200]}...' if len(s) > 200 else f'- {s}' for s in premise_statements)}

Provide a concise inference that follows from these premises."""

    try:
        inference_result = await asyncio.wait_for(
            _search_with_retry(
                cognee,
                inference_prompt,
                cot_query_type,
                5,
                [dataset] if dataset else None,
            ),
            timeout=SEARCH_TIMEOUT,
        )
        inference_text = _extract_text(inference_result)
    except (asyncio.TimeoutError, Exception) as e:
        logger.warning(f"Inference generation failed: {e}")
        inference_text = f"Based on available evidence, {thesis_claim.lower()}"

    # Detect logical form
    logical_form = _detect_logical_form(inference_text)

    # Calculate inference confidence
    unique_evidence = list(set(all_evidence))
    inference_confidence = 0.4 + (0.1 * len(unique_evidence))
    if logical_form == LogicalForm.ABDUCTIVE:
        inference_confidence -= 0.1  # Abductive is less certain
    inference_confidence = min(0.9, max(0.2, inference_confidence))

    inference = {
        "statement": inference_text[:500],
        "logical_form": logical_form.value,
        "evidence": unique_evidence[:5],
        "confidence": round(inference_confidence, 2),
    }

    # Step 5: Identify gaps
    for name, premise in premises.items():
        if premise["confidence"] < 0.5:
            gaps.append({
                "description": f"Low confidence in premise: {premise['statement'][:80]}...",
                "severity": "minor",
                "suggestion": "Seek additional evidence to strengthen this premise",
            })
        if not premise["evidence"]:
            gaps.append({
                "description": f"No direct evidence cited: {premise['statement'][:80]}...",
                "severity": "moderate",
                "suggestion": "Find primary sources to support this claim",
            })

    # Deduplicate gaps
    seen_gaps = set()
    unique_gaps = []
    for gap in gaps:
        key = gap["description"][:50]
        if key not in seen_gaps:
            seen_gaps.add(key)
            unique_gaps.append(gap)

    # Step 6: Generate alternative chains
    alternative_chains: list[dict[str, Any]] = []

    # Find low-confidence premises as divergence points
    divergence_points = [
        name for name, premise in premises.items()
        if premise["confidence"] < 0.8
    ]

    if divergence_points and len(premises) >= 2:
        alt_point = divergence_points[0]
        original = premises[alt_point]

        # Generate alternative premise
        alt_prompt = f"""Consider an alternative perspective on: {original['statement'][:150]}

What is a different interpretation or explanation?"""

        try:
            alt_result = await asyncio.wait_for(
                _search_with_retry(
                    cognee,
                    alt_prompt,
                    SearchType.GRAPH_COMPLETION,
                    3,
                    [dataset] if dataset else None,
                ),
                timeout=SEARCH_TIMEOUT,
            )
            alt_text = _extract_text(alt_result)
        except (asyncio.TimeoutError, Exception):
            alt_text = f"Alternative interpretation of {alt_point}"

        alternative_chains.append({
            "chain_id": f"{chain_id}-ALT1",
            "divergence_point": alt_point,
            "alternative_premise": {
                "statement": alt_text[:300],
                "evidence": original["evidence"][:3],
                "confidence": max(0.3, original["confidence"] - 0.1),
            },
        })

    # Build final structure
    structure = dict(premises)
    structure["inference"] = inference

    return {
        "chain_id": chain_id,
        "thesis_claim": thesis_claim,
        "structure": structure,
        "gaps": unique_gaps[:5],  # Limit to 5 gaps
        "_metadata": {
            "premise_count": len(premises),
            "gap_count": len(unique_gaps),
            "alternative_count": len(alternative_chains),
            "evidence_count": len(unique_evidence),
        },
    }, alternative_chains


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Trace argument chains across papers")

    subparsers = parser.add_subparsers(dest="command", required=True)

    # trace command
    trace_parser = subparsers.add_parser("trace", help="Trace chain between concepts")
    trace_parser.add_argument("--start", "-s", required=True, help="Start concept")
    trace_parser.add_argument("--end", "-e", required=True, help="End concept")
    trace_parser.add_argument("--dataset", "-d", default=None)
    trace_parser.add_argument("--limit", type=int, default=10)
    trace_parser.add_argument("--out", type=Path, required=True)

    # network command
    network_parser = subparsers.add_parser("network", help="Build evidence network")
    network_parser.add_argument("--concept", "-c", required=True, help="Central concept")
    network_parser.add_argument("--dataset", "-d", default=None)
    network_parser.add_argument("--limit", type=int, default=20)
    network_parser.add_argument("--out", type=Path, required=True)

    # connect command
    connect_parser = subparsers.add_parser("connect", help="Connect findings across papers")
    connect_parser.add_argument("--topic", "-t", required=True, help="Topic to connect")
    connect_parser.add_argument("--dataset", "-d", default=None)
    connect_parser.add_argument("--type", choices=["comparative", "chronological", "thematic", "gap_analysis"],
                                default="comparative")
    connect_parser.add_argument("--out", type=Path, required=True)

    # chain command - produces structured reasoning chains
    chain_parser = subparsers.add_parser(
        "chain",
        help="Build structured reasoning chain from thesis claim",
        description="Build a structured reasoning chain with premises, inference, gaps, and alternatives. "
                    "Output matches the discovery pipeline architecture schema."
    )
    chain_parser.add_argument(
        "--thesis", "-t",
        required=True,
        help="Thesis claim to build reasoning chain for"
    )
    chain_parser.add_argument(
        "--dataset", "-d",
        default=None,
        help="Dataset to search (e.g., 'ethnopharma_corpus')"
    )
    chain_parser.add_argument(
        "--max-steps",
        type=int,
        default=5,
        help="Maximum number of premise steps (default: 5)"
    )
    chain_parser.add_argument(
        "--chain-id",
        default="RC-001",
        help="ID for the reasoning chain"
    )
    chain_parser.add_argument(
        "--out",
        type=Path,
        required=True,
        help="Output JSON file"
    )
    chain_parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Generate placeholder results without calling Cognee"
    )

    return parser


async def main() -> int:
    args = build_parser().parse_args()

    if args.command == "trace":
        result = await trace_argument_chain(
            start_concept=args.start,
            end_concept=args.end,
            dataset=args.dataset,
            limit=args.limit,
        )
        args.out.parent.mkdir(parents=True, exist_ok=True)
        args.out.write_text(json.dumps(result, indent=2, ensure_ascii=False) + "\n")
        print(f"Argument analysis complete -> {args.out}")

    elif args.command == "network":
        result = await build_evidence_network(
            central_concept=args.concept,
            dataset=args.dataset,
            limit=args.limit,
        )
        args.out.parent.mkdir(parents=True, exist_ok=True)
        args.out.write_text(json.dumps(result, indent=2, ensure_ascii=False) + "\n")
        print(f"Argument analysis complete -> {args.out}")

    elif args.command == "connect":
        result = await connect_findings_across_papers(
            topic=args.topic,
            dataset=args.dataset,
            synthesis_type=args.type,
        )
        args.out.parent.mkdir(parents=True, exist_ok=True)
        args.out.write_text(json.dumps(result, indent=2, ensure_ascii=False) + "\n")
        print(f"Argument analysis complete -> {args.out}")

    elif args.command == "chain":
        # Build structured reasoning chain
        if args.dry_run:
            chain = {
                "chain_id": args.chain_id,
                "thesis_claim": args.thesis,
                "structure": {
                    "premise_1": {
                        "statement": "[Dry run] Placeholder premise",
                        "evidence": [],
                        "confidence": 0.5,
                    },
                    "inference": {
                        "statement": "[Dry run] Placeholder inference",
                        "logical_form": "abductive",
                        "evidence": [],
                        "confidence": 0.5,
                    },
                },
                "gaps": [],
                "_metadata": {
                    "dry_run": True,
                },
            }
            alternatives = []
        else:
            try:
                chain, alternatives = await build_structured_reasoning_chain(
                    thesis_claim=args.thesis,
                    dataset=args.dataset,
                    max_steps=args.max_steps,
                    chain_id=args.chain_id,
                )
            except Exception as e:
                # Non-blocking: produce minimal valid chain
                logger.error(f"Chain building failed: {e}")
                chain = {
                    "chain_id": args.chain_id,
                    "thesis_claim": args.thesis,
                    "structure": {
                        "premise_1": {
                            "statement": f"Error during processing: {str(e)[:100]}",
                            "evidence": [],
                            "confidence": 0.1,
                        },
                        "inference": {
                            "statement": "Manual review required",
                            "logical_form": "abductive",
                            "evidence": [],
                            "confidence": 0.1,
                        },
                    },
                    "gaps": [{
                        "description": "Processing error",
                        "severity": "critical",
                        "suggestion": "Retry or manually construct chain",
                    }],
                }
                alternatives = []

        # Build output matching architecture schema
        output = {
            "run_id": ensure_run_id(None),
            "constructed_at": utc_timestamp(),
            "reasoning_chains": [chain],
            "alternative_chains": alternatives,
        }

        # Remove internal metadata from final output
        if "_metadata" in chain:
            metadata = chain.pop("_metadata")
            output["statistics"] = metadata

        write_json(args.out, output)

        print(f"Reasoning chain constructed -> {args.out}")
        metadata = output.get("statistics", {})
        print(f"  Premises: {metadata.get('premise_count', 'N/A')}")
        print(f"  Gaps: {metadata.get('gap_count', 'N/A')}")
        print(f"  Alternatives: {metadata.get('alternative_count', 'N/A')}")

    else:
        print(f"Unknown command: {args.command}")
        return 1

    return 0


if __name__ == "__main__":
    exit(asyncio.run(main()))

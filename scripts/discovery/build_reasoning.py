#!/usr/bin/env python3
"""Build structured reasoning chains from discovered correlations.

This module implements Stage 3 of the discovery pipeline, constructing
argument chains with:
- Premise extraction from correlations
- Logical form detection (deductive/inductive/abductive)
- Confidence scoring
- Gap identification
- Alternative chain generation

Always produces at least one chain (non-blocking behavior).

Usage:
    python scripts/discovery/build_reasoning.py \
        --correlations discovery_output/correlations.json \
        --argument-type thesis_supporting \
        --out discovery_output/reasoning_chains.json

    # Or with direct query (no correlations file needed):
    python scripts/discovery/build_reasoning.py \
        --query "Sceletium tortuosum has potential as addiction treatment" \
        --dataset ethnopharma_corpus \
        --out discovery_output/reasoning_chains.json
"""

from __future__ import annotations

import argparse
import asyncio
import json
import logging
import os
import re
from dataclasses import dataclass, field
from datetime import datetime, timezone
from enum import Enum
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


class LogicalForm(str, Enum):
    """Types of logical inference."""
    DEDUCTIVE = "deductive"  # Conclusion follows necessarily from premises
    INDUCTIVE = "inductive"  # Conclusion is probable based on premises
    ABDUCTIVE = "abductive"  # Conclusion is the best explanation for premises


class GapSeverity(str, Enum):
    """Severity levels for reasoning gaps."""
    MINOR = "minor"
    MODERATE = "moderate"
    CRITICAL = "critical"


@dataclass
class Premise:
    """A premise in a reasoning chain."""
    statement: str
    evidence: list[str] = field(default_factory=list)
    confidence: float = 0.0
    source_type: str = "correlation"  # correlation, evidence, inference


@dataclass
class Inference:
    """The inference/conclusion step in a reasoning chain."""
    statement: str
    logical_form: LogicalForm
    evidence: list[str] = field(default_factory=list)
    confidence: float = 0.0


@dataclass
class Gap:
    """A gap or weakness in the reasoning chain."""
    description: str
    severity: GapSeverity
    suggestion: str


@dataclass
class ReasoningChain:
    """A complete reasoning chain with premises leading to an inference."""
    chain_id: str
    thesis_claim: str
    premises: dict[str, Premise]
    inference: Inference
    gaps: list[Gap] = field(default_factory=list)


@dataclass
class AlternativeChain:
    """An alternative reasoning path diverging from the main chain."""
    chain_id: str
    parent_chain_id: str
    divergence_point: str
    alternative_premise: Premise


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


def _extract_dois(text: str) -> list[str]:
    """Extract DOI references from text."""
    doi_pattern = r'(?:doi:|https?://doi\.org/|https?://dx\.doi\.org/)?(10\.\d{4,}/[^\s<>"\'\)\]\}]+)'
    matches = re.findall(doi_pattern, text, re.IGNORECASE)
    return list(set(matches))


def _detect_logical_form(premises: list[Premise], inference_statement: str) -> LogicalForm:
    """Detect the logical form of an inference based on premises and conclusion.

    Deductive: Conclusion follows necessarily (uses words like "therefore", "must", "necessarily")
    Inductive: Conclusion is probable (uses words like "likely", "suggests", "probably")
    Abductive: Best explanation (uses words like "may", "could", "might explain", "possibly")
    """
    combined = inference_statement.lower()

    # Check for abductive indicators (best explanation)
    abductive_patterns = [
        r'\bmay\b', r'\bcould\b', r'\bmight\b', r'\bpossibly\b',
        r'\bpotential\b', r'\bsuggests?\b', r'\bexplains?\b',
        r'\bindicates?\b', r'\bpotentially\b', r'\bhypoth\w*\b'
    ]
    for pattern in abductive_patterns:
        if re.search(pattern, combined):
            return LogicalForm.ABDUCTIVE

    # Check for deductive indicators (necessary conclusion)
    deductive_patterns = [
        r'\btherefore\b', r'\bmust\b', r'\bnecessarily\b',
        r'\bdefinitely\b', r'\bconsequently\b', r'\bproves?\b',
        r'\bdemonstrates?\b', r'\bconfirms?\b'
    ]
    for pattern in deductive_patterns:
        if re.search(pattern, combined):
            return LogicalForm.DEDUCTIVE

    # Check for inductive indicators (probabilistic)
    inductive_patterns = [
        r'\blikely\b', r'\bprobably\b', r'\boften\b', r'\btypically\b',
        r'\bgenerally\b', r'\bfrequently\b', r'\busually\b',
        r'\bmost\b', r'\bmany\b', r'\bpattern\b'
    ]
    for pattern in inductive_patterns:
        if re.search(pattern, combined):
            return LogicalForm.INDUCTIVE

    # Default to abductive for scientific claims (best explanation based on evidence)
    return LogicalForm.ABDUCTIVE


def _calculate_confidence(premise: Premise, evidence_count: int, evidence_strength: float = 0.5) -> float:
    """Calculate confidence score for a premise or inference.

    Factors:
    - Number of evidence sources
    - Evidence quality/strength
    - Source type (direct evidence > inference > correlation)
    """
    base_confidence = 0.5

    # Boost for multiple evidence sources
    evidence_boost = min(0.3, evidence_count * 0.05)

    # Adjust for source type
    source_modifier = {
        "evidence": 0.15,
        "correlation": 0.05,
        "inference": -0.05,
    }.get(premise.source_type, 0.0)

    # Factor in evidence strength if provided
    strength_factor = evidence_strength * 0.2

    confidence = base_confidence + evidence_boost + source_modifier + strength_factor
    return min(1.0, max(0.1, round(confidence, 2)))


def _identify_gaps(
    premises: dict[str, Premise],
    inference: Inference,
    correlations: list[dict[str, Any]],
) -> list[Gap]:
    """Identify gaps or weaknesses in the reasoning chain."""
    gaps = []

    # Check for low-confidence premises
    for name, premise in premises.items():
        if premise.confidence < 0.5:
            gaps.append(Gap(
                description=f"Low confidence in premise: {premise.statement[:100]}",
                severity=GapSeverity.MINOR,
                suggestion="Seek additional evidence sources to strengthen this premise",
            ))

    # Check for missing evidence
    for name, premise in premises.items():
        if not premise.evidence:
            gaps.append(Gap(
                description=f"No direct evidence cited for: {premise.statement[:100]}",
                severity=GapSeverity.MODERATE,
                suggestion="Find and cite primary sources to support this claim",
            ))

    # Check for logical leap (abductive with low confidence)
    if inference.logical_form == LogicalForm.ABDUCTIVE and inference.confidence < 0.7:
        gaps.append(Gap(
            description="Inference relies on abductive reasoning with limited support",
            severity=GapSeverity.MODERATE,
            suggestion="Consider alternative explanations or gather more supporting evidence",
        ))

    # Check for missing connections between correlations
    correlation_types = [c.get("type") for c in correlations]
    if "cross_domain" in correlation_types and "temporal" not in correlation_types:
        gaps.append(Gap(
            description="Cross-domain connections lack temporal evidence of causality",
            severity=GapSeverity.MINOR,
            suggestion="Investigate chronological development of the relationship",
        ))

    # Limit gaps to most significant ones
    severity_order = {GapSeverity.CRITICAL: 0, GapSeverity.MODERATE: 1, GapSeverity.MINOR: 2}
    gaps.sort(key=lambda g: severity_order[g.severity])
    return gaps[:5]  # Return top 5 gaps


def _premise_to_dict(premise: Premise) -> dict[str, Any]:
    """Convert Premise to dictionary format."""
    return {
        "statement": premise.statement,
        "evidence": premise.evidence,
        "confidence": premise.confidence,
    }


def _chain_to_dict(chain: ReasoningChain) -> dict[str, Any]:
    """Convert ReasoningChain to dictionary format matching target schema."""
    structure: dict[str, Any] = {}

    for name, premise in chain.premises.items():
        structure[name] = _premise_to_dict(premise)

    structure["inference"] = {
        "statement": chain.inference.statement,
        "logical_form": chain.inference.logical_form.value,
        "evidence": chain.inference.evidence,
        "confidence": chain.inference.confidence,
    }

    return {
        "chain_id": chain.chain_id,
        "thesis_claim": chain.thesis_claim,
        "structure": structure,
        "gaps": [
            {
                "description": gap.description,
                "severity": gap.severity.value,
                "suggestion": gap.suggestion,
            }
            for gap in chain.gaps
        ],
    }


def _alternative_to_dict(alt: AlternativeChain) -> dict[str, Any]:
    """Convert AlternativeChain to dictionary format."""
    return {
        "chain_id": alt.chain_id,
        "divergence_point": alt.divergence_point,
        "alternative_premise": _premise_to_dict(alt.alternative_premise),
    }


async def extract_premises_from_correlations(
    correlations: list[dict[str, Any]],
    thesis_claim: str,
    dataset: str | None = None,
    max_premises: int = 5,
) -> list[Premise]:
    """Extract structured premises from correlation data.

    Converts raw correlations into premise statements with evidence.
    """
    import cognee
    from cognee.api.v1.search import SearchType

    premises: list[Premise] = []

    for i, correlation in enumerate(correlations[:max_premises]):
        entities = correlation.get("entities", [])
        interpretation = correlation.get("interpretation", "")
        evidence_list = correlation.get("evidence", [])
        strength = correlation.get("strength", 0.5)

        # Build premise statement
        if interpretation:
            statement = interpretation
        elif entities:
            statement = f"Relationship exists between {', '.join(entities[:3])}"
        else:
            statement = correlation.get("description", f"Correlation {i + 1}")

        # Extract evidence sources
        evidence_refs: list[str] = []
        for ev in evidence_list:
            if isinstance(ev, dict):
                source = ev.get("source", ev.get("doi", ""))
                if source:
                    evidence_refs.append(source)
            elif isinstance(ev, str):
                dois = _extract_dois(ev)
                evidence_refs.extend(dois)

        # If no evidence found, try to find some via search
        if not evidence_refs and dataset:
            try:
                search_result = await asyncio.wait_for(
                    _search_with_retry(
                        cognee,
                        f"Evidence for: {statement[:100]}",
                        SearchType.CHUNKS,
                        3,
                        [dataset] if dataset else None,
                    ),
                    timeout=SEARCH_TIMEOUT,
                )
                text = _extract_text(search_result)
                evidence_refs = _extract_dois(text)[:3]
            except (asyncio.TimeoutError, Exception) as e:
                logger.warning(f"Failed to find evidence for premise: {e}")

        confidence = _calculate_confidence(
            Premise(statement=statement, source_type="correlation"),
            len(evidence_refs),
            strength,
        )

        premises.append(Premise(
            statement=statement,
            evidence=evidence_refs[:5],  # Limit evidence
            confidence=confidence,
            source_type="correlation",
        ))

    return premises


async def generate_inference(
    premises: list[Premise],
    thesis_claim: str,
    dataset: str | None = None,
) -> Inference:
    """Generate an inference statement from premises supporting the thesis."""
    import cognee
    from cognee.api.v1.search import SearchType

    premise_statements = [p.statement for p in premises]
    evidence_refs = []
    for p in premises:
        evidence_refs.extend(p.evidence)

    prompt = f"""Based on the following premises, what conclusion can be drawn regarding: {thesis_claim}

Premises:
{chr(10).join(f'- {s}' for s in premise_statements)}

Provide a concise inference statement that follows from these premises."""

    cot_query_type = _resolve_cot_query_type(SearchType)
    try:
        result = await asyncio.wait_for(
            _search_with_retry(
                cognee,
                prompt,
                cot_query_type,
                5,
                [dataset] if dataset else None,
            ),
            timeout=SEARCH_TIMEOUT * 2,
        )
        inference_text = _extract_text(result)
    except (asyncio.TimeoutError, Exception) as e:
        logger.warning(f"Failed to generate inference via CoT: {e}")
        # Fallback: construct inference from thesis and premises
        inference_text = f"Based on the evidence, {thesis_claim.lower()}"

    logical_form = _detect_logical_form(premises, inference_text)
    confidence = _calculate_confidence(
        Premise(statement=inference_text, source_type="inference"),
        len(set(evidence_refs)),
        0.6,
    )

    return Inference(
        statement=inference_text,
        logical_form=logical_form,
        evidence=list(set(evidence_refs))[:5],
        confidence=confidence,
    )


async def generate_alternative_chains(
    main_chain: ReasoningChain,
    correlations: list[dict[str, Any]],
    dataset: str | None = None,
    max_alternatives: int = 2,
) -> list[AlternativeChain]:
    """Generate alternative reasoning chains that diverge from the main chain."""
    import cognee
    from cognee.api.v1.search import SearchType

    alternatives: list[AlternativeChain] = []

    # Find premises with lower confidence as divergence points
    divergence_candidates = [
        (name, premise)
        for name, premise in main_chain.premises.items()
        if premise.confidence < 0.8
    ]

    if not divergence_candidates:
        # Use the second premise as default divergence point
        premise_items = list(main_chain.premises.items())
        if len(premise_items) >= 2:
            divergence_candidates = [premise_items[1]]

    for i, (div_name, div_premise) in enumerate(divergence_candidates[:max_alternatives]):
        # Find unused correlations that could provide alternative perspective
        used_evidence = set(div_premise.evidence)
        unused_correlations = [
            c for c in correlations
            if not any(ev in used_evidence for ev in _extract_dois(str(c)))
        ]

        if unused_correlations:
            alt_correlation = unused_correlations[0]
            alt_entities = alt_correlation.get("entities", [])
            alt_interpretation = alt_correlation.get("interpretation", "")

            if alt_interpretation:
                alt_statement = alt_interpretation
            elif alt_entities:
                alt_statement = f"Alternative pathway through {', '.join(alt_entities[:2])}"
            else:
                continue

            alt_evidence = _extract_dois(str(alt_correlation))
            alt_confidence = _calculate_confidence(
                Premise(statement=alt_statement, source_type="correlation"),
                len(alt_evidence),
                alt_correlation.get("strength", 0.5),
            )

            alternatives.append(AlternativeChain(
                chain_id=f"{main_chain.chain_id}-ALT{i + 1}",
                parent_chain_id=main_chain.chain_id,
                divergence_point=div_name,
                alternative_premise=Premise(
                    statement=alt_statement,
                    evidence=alt_evidence[:5],
                    confidence=alt_confidence,
                    source_type="correlation",
                ),
            ))

    return alternatives


async def build_reasoning_chain(
    thesis_claim: str,
    correlations: list[dict[str, Any]],
    dataset: str | None = None,
    max_steps: int = 5,
    chain_id: str = "RC-001",
) -> tuple[ReasoningChain, list[AlternativeChain]]:
    """Build a complete reasoning chain from correlations.

    Args:
        thesis_claim: The main claim to support
        correlations: List of discovered correlations
        dataset: Optional dataset for additional searches
        max_steps: Maximum number of premise steps
        chain_id: ID for this reasoning chain

    Returns:
        Tuple of (main reasoning chain, alternative chains)
    """
    # Step 1: Extract premises from correlations
    premises_list = await extract_premises_from_correlations(
        correlations,
        thesis_claim,
        dataset,
        max_premises=max_steps,
    )

    # Ensure at least one premise exists (non-blocking)
    if not premises_list:
        premises_list = [Premise(
            statement=f"Limited evidence available for: {thesis_claim[:100]}",
            evidence=[],
            confidence=0.3,
            source_type="inference",
        )]

    # Build premise dictionary
    premises: dict[str, Premise] = {}
    for i, premise in enumerate(premises_list):
        premises[f"premise_{i + 1}"] = premise

    # Step 2: Generate inference
    inference = await generate_inference(premises_list, thesis_claim, dataset)

    # Step 3: Identify gaps
    gaps = _identify_gaps(premises, inference, correlations)

    # Build main chain
    main_chain = ReasoningChain(
        chain_id=chain_id,
        thesis_claim=thesis_claim,
        premises=premises,
        inference=inference,
        gaps=gaps,
    )

    # Step 4: Generate alternatives
    alternatives = await generate_alternative_chains(main_chain, correlations, dataset)

    return main_chain, alternatives


async def build_reasoning_from_query(
    query: str,
    dataset: str | None = None,
    max_steps: int = 5,
) -> tuple[ReasoningChain, list[AlternativeChain]]:
    """Build reasoning chain directly from a query (without pre-computed correlations).

    This is a fallback path when correlations.json is not available.
    """
    import cognee
    from cognee.api.v1.search import SearchType

    # Extract thesis claim from query
    thesis_claim = query

    # Discover correlations on-the-fly
    cot_query_type = _resolve_cot_query_type(SearchType)
    try:
        discovery_result = await asyncio.wait_for(
            _search_with_retry(
                cognee,
                f"""Analyze the evidence and relationships related to: {query}

                Identify:
                1. Key entities and their relationships
                2. Evidence supporting or opposing the claim
                3. Cross-domain connections
                4. Temporal progression of findings""",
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

    # Convert discovery text to pseudo-correlations
    correlations: list[dict[str, Any]] = []

    if discovery_text:
        # Extract entities and create correlations
        entities = re.findall(r'\b([A-Z][a-z]+(?:\s+[a-z]+)?)\b', discovery_text)
        entities = [e for e in entities if len(e) > 3 and e not in ["The", "This", "These", "Based", "Evidence"]][:10]

        # Create a correlation from the discovery
        correlations.append({
            "correlation_id": "CORR-Q-001",
            "type": "query_derived",
            "entities": entities[:5],
            "strength": 0.6,
            "evidence": [{"source": doi} for doi in _extract_dois(discovery_text)[:3]],
            "interpretation": discovery_text[:500],
        })

        # Split into multiple correlations if text is long
        sentences = re.split(r'[.!?]+', discovery_text)
        for i, sentence in enumerate(sentences[1:4]):
            if len(sentence.strip()) > 20:
                correlations.append({
                    "correlation_id": f"CORR-Q-{i + 2:03d}",
                    "type": "evidence",
                    "entities": _extract_dois(sentence) or entities[:2],
                    "strength": 0.5,
                    "evidence": [{"source": doi} for doi in _extract_dois(sentence)[:2]],
                    "interpretation": sentence.strip()[:200],
                })

    # Ensure at least one correlation exists
    if not correlations:
        correlations = [{
            "correlation_id": "CORR-FALLBACK-001",
            "type": "minimal",
            "entities": query.split()[:3],
            "strength": 0.3,
            "evidence": [],
            "interpretation": f"Analysis of: {query}",
        }]

    return await build_reasoning_chain(
        thesis_claim=thesis_claim,
        correlations=correlations,
        dataset=dataset,
        max_steps=max_steps,
    )


def load_correlations(path: Path) -> dict[str, Any]:
    """Load correlations from JSON file."""
    if not path.exists():
        return {}

    with path.open("r", encoding="utf-8") as f:
        return json.load(f)


def build_parser() -> argparse.ArgumentParser:
    """Build CLI argument parser."""
    parser = argparse.ArgumentParser(
        description="Build structured reasoning chains from discovered correlations."
    )

    # Input options (correlations file OR direct query)
    input_group = parser.add_mutually_exclusive_group(required=True)
    input_group.add_argument(
        "--correlations", "-c",
        type=Path,
        help="Path to correlations.json from Stage 2",
    )
    input_group.add_argument(
        "--query", "-q",
        help="Direct query (will discover correlations on-the-fly)",
    )

    # Other options
    parser.add_argument(
        "--dataset", "-d",
        default=None,
        help="Dataset to search (e.g., 'ethnopharma_corpus')",
    )
    parser.add_argument(
        "--argument-type",
        choices=["thesis_supporting", "thesis_opposing", "exploratory"],
        default="thesis_supporting",
        help="Type of argument to construct",
    )
    parser.add_argument(
        "--max-steps",
        type=int,
        default=5,
        help="Maximum number of premise steps (default: 5)",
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
        help="Output JSON file for reasoning chains",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Generate placeholder results without calling Cognee",
    )
    parser.add_argument(
        "--verbose", "-v",
        action="store_true",
        help="Enable verbose logging",
    )

    return parser


async def run_build_reasoning(args: argparse.Namespace) -> dict[str, Any]:
    """Execute reasoning chain construction."""
    run_id = ensure_run_id(args.run_id)

    if args.dry_run:
        return {
            "run_id": run_id,
            "constructed_at": utc_timestamp(),
            "dry_run": True,
            "reasoning_chains": [{
                "chain_id": "RC-001-DRY",
                "thesis_claim": args.query or "Dry run - no query provided",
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
            }],
            "alternative_chains": [],
        }

    # Load or discover correlations
    if args.correlations:
        print(f"Loading correlations from: {args.correlations}")
        correlations_data = load_correlations(args.correlations)
        correlations = correlations_data.get("correlations", [])
        thesis_claim = correlations_data.get("query", args.query or "Analysis of evidence")

        if not correlations:
            print("Warning: No correlations found in input file")
            correlations = []

        main_chain, alternatives = await build_reasoning_chain(
            thesis_claim=thesis_claim,
            correlations=correlations,
            dataset=args.dataset,
            max_steps=args.max_steps,
        )
    else:
        # Build directly from query
        print(f"Building reasoning chain from query: {args.query[:50]}...")
        main_chain, alternatives = await build_reasoning_from_query(
            query=args.query,
            dataset=args.dataset,
            max_steps=args.max_steps,
        )

    # Build output structure
    output = {
        "run_id": run_id,
        "constructed_at": utc_timestamp(),
        "argument_type": args.argument_type,
        "reasoning_chains": [_chain_to_dict(main_chain)],
        "alternative_chains": [_alternative_to_dict(alt) for alt in alternatives],
        "statistics": {
            "main_chain_premises": len(main_chain.premises),
            "gaps_identified": len(main_chain.gaps),
            "alternatives_generated": len(alternatives),
            "inference_type": main_chain.inference.logical_form.value,
        },
    }

    return output


def main() -> int:
    """Main entry point."""
    args = build_parser().parse_args()

    if args.verbose:
        logging.basicConfig(level=logging.DEBUG)
    else:
        logging.basicConfig(level=logging.INFO)

    try:
        result = asyncio.run(run_build_reasoning(args))
    except Exception as exc:
        print(f"Reasoning chain construction failed: {exc}")
        # Non-blocking: return minimal valid output
        result = {
            "run_id": ensure_run_id(args.run_id),
            "constructed_at": utc_timestamp(),
            "status": "degraded",
            "error": str(exc),
            "reasoning_chains": [{
                "chain_id": "RC-001-FALLBACK",
                "thesis_claim": args.query or "Error recovery",
                "structure": {
                    "premise_1": {
                        "statement": "Unable to construct full reasoning chain",
                        "evidence": [],
                        "confidence": 0.1,
                    },
                    "inference": {
                        "statement": "Manual review required due to processing error",
                        "logical_form": "abductive",
                        "evidence": [],
                        "confidence": 0.1,
                    },
                },
                "gaps": [{
                    "description": "Processing error prevented full analysis",
                    "severity": "critical",
                    "suggestion": "Retry or manually construct reasoning chain",
                }],
            }],
            "alternative_chains": [],
        }

        write_json(args.out, result)
        print(f"Reasoning chains (degraded) -> {args.out}")
        return 10  # EXIT_PARTIAL

    write_json(args.out, result)

    print(f"Reasoning chains constructed -> {args.out}")
    stats = result.get("statistics", {})
    print(f"  Premises: {stats.get('main_chain_premises', 'N/A')}")
    print(f"  Gaps identified: {stats.get('gaps_identified', 'N/A')}")
    print(f"  Alternatives: {stats.get('alternatives_generated', 'N/A')}")
    print(f"  Inference type: {stats.get('inference_type', 'N/A')}")

    return 0


if __name__ == "__main__":
    raise SystemExit(main())

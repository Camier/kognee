#!/usr/bin/env python3
"""Draft academic sections from synthesized evidence.

Optionally analyzes coherence and suggests enhancements to reduce AI markers
and improve text flow.
"""

from __future__ import annotations

import argparse
import asyncio
import json
import logging
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

logger = logging.getLogger(__name__)
_COT_FALLBACK_LOGGED = False

# Humanized prompt variants that avoid AI-style language
SECTION_PROMPTS = {
    "literature_review": """Write a literature review about {topic} using the retrieved sources.
- Cite relevant studies directly in the text
- Point out where studies agree or disagree
- Note any gaps in the research
- Use plain language; avoid words like 'delve', 'crucial', 'leverage', 'moreover'""",

    "introduction": """Write an introduction for {topic} using the retrieved sources.
- Give background that leads to the research question
- Explain why this matters
- Point out what we don't yet know
- Write naturally; avoid formulaic academic phrases""",

    "discussion": """Write a discussion section about {topic} using the retrieved sources.
- Explain what the findings mean
- Compare with what others have found
- Note limitations honestly
- Use direct, simple language""",

    "mechanism": """Explain how {topic} works, step by step, using the retrieved sources.
- Break down the mechanism clearly
- Cite the key evidence for each step
- Use concrete terms rather than vague ones
- Write as if explaining to a colleague""",

    # Humanized prompts that explicitly discourage AI patterns
    "humanized_review": """Review the literature on {topic}.

What have researchers found? Where do they agree or disagree? What's still unclear?

Cite sources as you go. Write in a direct, conversational academic style.
Do not use: delve, crucial, leverage, moreover, transformative, underscores, highlights.
Instead use: examine, important, use, also, shows, suggests, points to.""",
}


def extract_draft_text(draft_result: Any) -> str:
    """Extract text from various draft result formats."""
    if isinstance(draft_result, str):
        return draft_result
    elif isinstance(draft_result, dict):
        # Cognee returns 'answer' or 'text' fields
        return draft_result.get("answer", draft_result.get("text", ""))
    elif isinstance(draft_result, list):
        texts = []
        for item in draft_result:
            if isinstance(item, str):
                texts.append(item)
            elif isinstance(item, dict):
                texts.append(item.get("text", item.get("content", "")))
        return " ".join(texts)
    return str(draft_result)


def analyze_coherence(draft_data: dict[str, Any]) -> dict[str, Any] | None:
    """Analyze draft coherence using enhance_coherence module.

    Returns None if analysis fails (non-blocking).
    """
    try:
        from scripts.discovery.enhance_coherence import analyze_draft_json
        return analyze_draft_json(draft_data)
    except ImportError:
        logger.warning("enhance_coherence module not available")
        return None
    except Exception as e:
        logger.warning(f"Coherence analysis failed: {e}")
        return None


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


async def draft_section(
    topic: str,
    section_type: str = "literature_review",
    dataset: str | None = None,
    top_k: int = 10,
    use_cot: bool = False,
    analyze_coherence_flag: bool = False,
) -> dict:
    """Draft an academic section from evidence.

    Args:
        topic: Topic to write about
        section_type: Type of section (literature_review, introduction, etc.)
        dataset: Optional Cognee dataset to search
        top_k: Number of evidence chunks to retrieve
        use_cot: Use chain-of-thought reasoning
        analyze_coherence_flag: Run coherence analysis on the draft

    Returns:
        Dict with draft, evidence count, and optional coherence analysis
    """
    import cognee
    from cognee.api.v1.search import SearchType

    prompt_template = SECTION_PROMPTS.get(section_type, SECTION_PROMPTS["literature_review"])
    full_prompt = prompt_template.format(topic=topic)

    # First retrieve evidence
    evidence = await cognee.search(
        query_text=topic,
        query_type=SearchType.CHUNKS,
        datasets=[dataset] if dataset else None,
        top_k=top_k,
    )

    # Then synthesize
    query_type = _resolve_cot_query_type(SearchType) if use_cot else SearchType.GRAPH_COMPLETION

    draft = await cognee.search(
        query_text=full_prompt,
        query_type=query_type,
        datasets=[dataset] if dataset else None,
        top_k=top_k,
    )

    result = {
        "topic": topic,
        "section_type": section_type,
        "drafted_at": datetime.now(timezone.utc).isoformat(),
        "evidence_count": len(evidence) if isinstance(evidence, list) else 1,
        "draft": draft,
        "draft_text": extract_draft_text(draft),
    }

    # Optional coherence analysis
    if analyze_coherence_flag:
        coherence_result = analyze_coherence(result)
        if coherence_result:
            result["coherence_analysis"] = coherence_result.get("coherence_analysis", {})
            # Add summary stats
            analysis = result["coherence_analysis"]
            result["coherence_score"] = analysis.get("overall_score", 0)
            result["issues_count"] = len(analysis.get("issues", []))
            result["suggestions_count"] = len(analysis.get("suggestions", []))

    return result


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Draft academic sections with optional coherence analysis",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Section types:
  literature_review  - Synthesize findings from multiple sources
  introduction       - Background, significance, and research gaps
  discussion         - Interpret findings and relate to literature
  mechanism          - Step-by-step explanation of how something works
  humanized_review   - Literature review with explicit anti-AI-language prompts

Examples:
  # Basic draft
  python draft_section.py --topic "kanna addiction" --out draft.json

  # With coherence analysis
  python draft_section.py --topic "kanna addiction" --analyze-coherence --out draft.json

  # Humanized style
  python draft_section.py --topic "kanna addiction" --type humanized_review --out draft.json
        """,
    )
    parser.add_argument("--topic", "-t", required=True, help="Topic to write about")
    parser.add_argument("--type", choices=SECTION_PROMPTS.keys(),
                        default="literature_review", help="Section type")
    parser.add_argument("--dataset", "-d", default=None,
                        help="Cognee dataset to search")
    parser.add_argument("--top-k", type=int, default=10,
                        help="Number of evidence chunks to retrieve")
    parser.add_argument("--cot", action="store_true",
                        help="Use chain-of-thought reasoning")
    parser.add_argument("--analyze-coherence", action="store_true",
                        help="Run coherence analysis on generated draft")
    parser.add_argument("--out", type=Path, required=True,
                        help="Output JSON file path")
    return parser


async def main() -> int:
    args = build_parser().parse_args()

    result = await draft_section(
        topic=args.topic,
        section_type=args.type,
        dataset=args.dataset,
        top_k=args.top_k,
        use_cot=args.cot,
        analyze_coherence_flag=args.analyze_coherence,
    )

    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(result, indent=2, ensure_ascii=False) + "\n")

    print(f"Section drafted -> {args.out}")

    # Print coherence summary if analyzed
    if args.analyze_coherence and "coherence_score" in result:
        score = result["coherence_score"]
        issues = result.get("issues_count", 0)
        suggestions = result.get("suggestions_count", 0)
        print(f"Coherence score: {score:.2f}")
        print(f"Issues found: {issues}, Suggestions: {suggestions}")

    return 0


if __name__ == "__main__":
    exit(asyncio.run(main()))

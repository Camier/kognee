#!/usr/bin/env python3
"""Generate claim-evidence maps from section queries using Cognee."""

from __future__ import annotations

import ast
import argparse
import asyncio
from pathlib import Path
from typing import Any

from dotenv import load_dotenv

try:
    from .academic_pipeline_common import (
        EXIT_RUNTIME,
        EXIT_VALIDATION,
        ensure_run_id,
        normalize_doi,
        utc_timestamp,
        write_json,
    )
except ImportError:  # pragma: no cover - supports direct script execution
    from academic_pipeline_common import (
        EXIT_RUNTIME,
        EXIT_VALIDATION,
        ensure_run_id,
        normalize_doi,
        utc_timestamp,
        write_json,
    )

load_dotenv()


def _load_queries(query_file: Path, default_section: str) -> list[dict[str, str]]:
    import json

    with query_file.open("r", encoding="utf-8") as handle:
        payload = json.load(handle)

    queries: list[dict[str, str]] = []

    if isinstance(payload, list):
        for item in payload:
            if isinstance(item, str):
                text = item.strip()
                if text:
                    queries.append({"section": default_section, "query_text": text})
                continue

            if isinstance(item, dict):
                text = str(item.get("query_text") or "").strip()
                section = str(item.get("section") or default_section).strip()
                if text:
                    queries.append({"section": section, "query_text": text})
                continue
        return queries

    if isinstance(payload, dict):
        if "queries" in payload and isinstance(payload["queries"], list):
            for item in payload["queries"]:
                if not isinstance(item, dict):
                    continue
                text = str(item.get("query_text") or "").strip()
                section = str(item.get("section") or default_section).strip()
                if text:
                    queries.append({"section": section, "query_text": text})
            return queries

    raise ValueError("Unsupported query file format. Expected list or object with 'queries'.")


def _extract_support_items(chunks: Any) -> list[dict[str, Any]]:
    if not isinstance(chunks, list):
        return []

    support: list[dict[str, Any]] = []
    for idx, item in enumerate(chunks, start=1):
        metadata: dict[str, Any] = {}
        if isinstance(item, dict):
            meta = item.get("metadata")
            if isinstance(meta, dict):
                metadata = meta

            source_id = (
                item.get("source_id")
                or item.get("document_id")
                or item.get("id")
                or metadata.get("source_id")
                or metadata.get("document_id")
                or f"chunk-source-{idx}"
            )
            locator = (
                item.get("locator")
                or item.get("chunk_id")
                or metadata.get("chunk_id")
                or f"chunk:{idx}"
            )
            doi = normalize_doi(
                str(item.get("doi") or metadata.get("doi") or "")
            )
            raw_score = item.get("score") or metadata.get("score") or 0
            try:
                confidence = float(raw_score)
            except (TypeError, ValueError):
                confidence = 0.0
        else:
            source_id = f"chunk-source-{idx}"
            locator = f"chunk:{idx}"
            doi = ""
            confidence = 0.0

        support.append(
            {
                "source_id": str(source_id),
                "locator": str(locator),
                "doi": doi,
                "confidence": confidence,
            }
        )

    return support


def _extract_claim_text(raw_answer: Any, query_text: str) -> str:
    def collect_fragments(value: Any) -> list[str]:
        if value is None:
            return []

        if isinstance(value, str):
            text = value.strip()
            if not text:
                return []
            # Some providers return a stringified Python list like "['text']".
            if text.startswith(("[", "(")) and text.endswith(("]", ")")):
                try:
                    parsed = ast.literal_eval(text)
                except (SyntaxError, ValueError):
                    pass
                else:
                    if isinstance(parsed, (list, tuple)):
                        return collect_fragments(list(parsed))
            return [text]

        if isinstance(value, dict):
            fragments: list[str] = []
            for key in ("text", "answer", "content", "output"):
                if key in value:
                    fragments.extend(collect_fragments(value[key]))
            return fragments

        if isinstance(value, (list, tuple)):
            fragments: list[str] = []
            for item in value:
                fragments.extend(collect_fragments(item))
            return fragments

        text = str(value).strip()
        return [text] if text else []

    fragments = collect_fragments(raw_answer)
    if fragments:
        unique_parts: list[str] = []
        seen: set[str] = set()
        for fragment in fragments:
            normalized = " ".join(fragment.split())
            if not normalized:
                continue
            key = normalized.lower()
            if key in seen:
                continue
            seen.add(key)
            unique_parts.append(normalized)
        if unique_parts:
            return " ".join(unique_parts)

    return f"No synthesis returned for query: {query_text}"


async def _generate_live(
    queries: list[dict[str, str]],
    dataset: str,
    top_k: int,
) -> list[dict[str, Any]]:
    import cognee
    from cognee.api.v1.search import SearchType

    claims: list[dict[str, Any]] = []
    claim_index = 1

    for query in queries:
        query_text = query["query_text"]
        section = query["section"]

        chunk_results = await cognee.search(
            query_text=query_text,
            query_type=SearchType.CHUNKS,
            top_k=top_k,
        )
        support = _extract_support_items(chunk_results)

        synthesis = await cognee.search(
            query_text=(
                "Using only retrieved evidence, provide a concise factual statement for: "
                f"{query_text}"
            ),
            query_type=SearchType.GRAPH_COMPLETION,
            top_k=top_k,
        )

        claim_text = _extract_claim_text(synthesis, query_text)
        status = "verified" if support else "unverified"
        claims.append(
            {
                "claim_id": f"C-{claim_index:03d}",
                "claim_text": claim_text,
                "section": section,
                "query_text": query_text,
                "dataset": dataset,
                "support": support,
                "status": status,
            }
        )
        claim_index += 1

    return claims


def _generate_dry_run(
    queries: list[dict[str, str]],
    dataset: str,
) -> list[dict[str, Any]]:
    claims: list[dict[str, Any]] = []
    for idx, query in enumerate(queries, start=1):
        claims.append(
            {
                "claim_id": f"C-{idx:03d}",
                "claim_text": f"DRY-RUN claim placeholder for: {query['query_text']}",
                "section": query["section"],
                "query_text": query["query_text"],
                "dataset": dataset,
                "support": [],
                "status": "unverified",
            }
        )
    return claims


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Generate claim-evidence artifacts for academic writing workflow."
    )
    parser.add_argument("--query-file", type=Path, required=True, help="Query file path")
    parser.add_argument("--section", default="unspecified", help="Default section name")
    parser.add_argument("--dataset", default="ethnopharma_corpus", help="Cognee dataset")
    parser.add_argument("--top-k", type=int, default=5, help="Top-k retrieval")
    parser.add_argument("--run-id", default="", help="Optional run identifier")
    parser.add_argument("--out", type=Path, required=True, help="Output JSON file")
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Generate placeholder claims without calling Cognee",
    )
    return parser


def main() -> int:
    args = build_parser().parse_args()

    try:
        queries = _load_queries(args.query_file, args.section)
    except Exception as exc:
        print(f"✗ Invalid query input: {exc}")
        return EXIT_VALIDATION

    if not queries:
        print("✗ Query file did not contain usable query entries")
        return EXIT_VALIDATION

    run_id = ensure_run_id(args.run_id)

    try:
        if args.dry_run:
            claims = _generate_dry_run(queries, args.dataset)
        else:
            claims = asyncio.run(_generate_live(queries, args.dataset, args.top_k))
    except Exception as exc:
        print(f"✗ Failed to generate claims: {exc}")
        return EXIT_RUNTIME

    payload = {
        "run_id": run_id,
        "generated_at": utc_timestamp(),
        "dataset": args.dataset,
        "queries": queries,
        "claims": claims,
    }
    write_json(args.out, payload)

    print(f"✓ Wrote claims map: {args.out}")
    print(f"  Claims: {len(claims)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

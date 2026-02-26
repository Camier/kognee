#!/usr/bin/env python3
"""Build deterministic citation handoff payload from verified claims."""

from __future__ import annotations

import argparse
from pathlib import Path
from typing import Any

try:
    from .academic_pipeline_common import (
        EXIT_RUNTIME,
        EXIT_VALIDATION,
        ensure_run_id,
        normalize_doi,
        read_claim_payload,
        utc_timestamp,
        write_json,
    )
except ImportError:
    from academic_pipeline_common import (
        EXIT_RUNTIME,
        EXIT_VALIDATION,
        ensure_run_id,
        normalize_doi,
        read_claim_payload,
        utc_timestamp,
        write_json,
    )


def _load_bibliography(path: Path) -> list[dict[str, Any]]:
    import json

    with path.open("r", encoding="utf-8") as handle:
        payload = json.load(handle)

    if isinstance(payload, list):
        rows = payload
    elif isinstance(payload, dict):
        refs = payload.get("references")
        if isinstance(refs, list):
            rows = refs
        else:
            raise ValueError("Bibliography JSON object must include a 'references' list")
    else:
        raise ValueError("Bibliography SSOT must be a list or an object")

    normalized_rows: list[dict[str, Any]] = []
    for idx, row in enumerate(rows, start=1):
        if not isinstance(row, dict):
            raise ValueError(f"Bibliography row {idx} must be an object")

        source_id = str(row.get("source_id") or row.get("id") or "").strip()
        external_key = str(
            row.get("external_key") or row.get("key") or row.get("id") or ""
        ).strip()
        doi = normalize_doi(str(row.get("doi") or ""))

        normalized_rows.append(
            {
                "source_id": source_id,
                "doi": doi,
                "external_key": external_key,
                "title": row.get("title", ""),
                "year": row.get("year"),
                "authors": row.get("authors", []),
            }
        )

    return normalized_rows


def _build_index(
    bibliography: list[dict[str, Any]],
) -> tuple[dict[str, dict[str, Any]], dict[str, dict[str, Any]]]:
    by_doi: dict[str, dict[str, Any]] = {}
    by_source_id: dict[str, dict[str, Any]] = {}
    for row in bibliography:
        doi = str(row.get("doi") or "").strip()
        source_id = str(row.get("source_id") or "").strip()
        if doi:
            by_doi[doi] = row
        if source_id:
            by_source_id[source_id] = row
    return by_doi, by_source_id


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Build citation handoff payload from verified claims."
    )
    parser.add_argument("--claims", type=Path, required=True, help="Claims JSON input")
    parser.add_argument(
        "--bibliography-ssot",
        type=Path,
        required=True,
        help="External bibliography source-of-truth JSON",
    )
    parser.add_argument("--out", type=Path, required=True, help="Output handoff JSON")
    return parser


def main() -> int:
    args = build_parser().parse_args()

    try:
        run_id, claims, _ = read_claim_payload(args.claims)
        bibliography = _load_bibliography(args.bibliography_ssot)
    except Exception as exc:
        print(f"✗ Failed to read inputs: {exc}")
        return EXIT_RUNTIME

    doi_index, source_index = _build_index(bibliography)

    references_by_key: dict[str, dict[str, Any]] = {}
    unresolved: list[dict[str, str]] = []

    for claim in claims:
        if not isinstance(claim, dict):
            continue
        if str(claim.get("status") or "") != "verified":
            continue

        claim_id = str(claim.get("claim_id") or "UNKNOWN")
        support = claim.get("support")
        if not isinstance(support, list):
            continue

        for idx, item in enumerate(support, start=1):
            if not isinstance(item, dict):
                continue
            source_id = str(item.get("source_id") or "").strip()
            doi = normalize_doi(str(item.get("doi") or ""))

            match = None
            if doi and doi in doi_index:
                match = doi_index[doi]
            elif source_id and source_id in source_index:
                match = source_index[source_id]

            if match is None:
                unresolved.append(
                    {
                        "claim_id": claim_id,
                        "support_index": str(idx),
                        "source_id": source_id,
                        "doi": doi,
                        "reason": "No matching bibliography reference",
                    }
                )
                continue

            external_key = str(match.get("external_key") or "").strip()
            if not external_key:
                unresolved.append(
                    {
                        "claim_id": claim_id,
                        "support_index": str(idx),
                        "source_id": source_id,
                        "doi": doi,
                        "reason": "Matched bibliography row missing external_key",
                    }
                )
                continue

            references_by_key[external_key] = {
                "source_id": str(match.get("source_id") or source_id),
                "doi": str(match.get("doi") or doi),
                "title": str(match.get("title") or ""),
                "year": match.get("year"),
                "authors": match.get("authors") if isinstance(match.get("authors"), list) else [],
                "external_key": external_key,
            }

    references = sorted(references_by_key.values(), key=lambda item: item["external_key"])
    payload = {
        "run_id": ensure_run_id(run_id),
        "generated_at": utc_timestamp(),
        "references": references,
        "summary": {
            "reference_count": len(references),
            "unresolved_count": len(unresolved),
            "valid": len(unresolved) == 0 and len(references) > 0,
        },
        "unresolved": unresolved,
    }
    write_json(args.out, payload)

    if unresolved:
        print(f"✗ Citation handoff failed: {len(unresolved)} unresolved references")
        return EXIT_VALIDATION
    if not references:
        print("✗ Citation handoff failed: no references resolved from verified claims")
        return EXIT_VALIDATION

    print(f"✓ Citation handoff built: {len(references)} references")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

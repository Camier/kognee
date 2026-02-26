#!/usr/bin/env python3
"""Verify DOI format and optional Crossref metadata resolution for claims."""

from __future__ import annotations

import argparse
from pathlib import Path
from typing import Any
from urllib.parse import quote

import requests

try:
    from .academic_pipeline_common import (
        EXIT_RUNTIME,
        EXIT_VALIDATION,
        ensure_run_id,
        is_valid_doi,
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
        is_valid_doi,
        normalize_doi,
        read_claim_payload,
        utc_timestamp,
        write_json,
    )


def _lookup_crossref(doi: str, timeout: float) -> tuple[bool, str]:
    url = f"https://api.crossref.org/works/{quote(doi, safe='')}"
    response = requests.get(
        url,
        timeout=timeout,
        headers={"User-Agent": "kognee-doi-verifier/1.0 (academic-workflow)"},
    )
    if response.status_code == 200:
        return True, "resolved"
    if response.status_code == 404:
        return False, "not_found"
    return False, f"http_{response.status_code}"


def _check_claim_support_dois(
    claim: dict[str, Any],
    *,
    offline: bool,
    timeout: float,
    require_doi: bool,
) -> tuple[list[dict[str, str]], dict[str, Any]]:
    issues: list[dict[str, str]] = []
    normalized_claim = dict(claim)

    claim_id = str(claim.get("claim_id") or "UNKNOWN")
    status = str(claim.get("status") or "").lower()
    support = claim.get("support")
    if not isinstance(support, list):
        return (
            [
                {
                    "severity": "error",
                    "code": "invalid_support_type",
                    "message": f"{claim_id}: support must be a list",
                }
            ],
            {**normalized_claim, "status": "blocked", "support": []},
        )

    for idx, item in enumerate(support, start=1):
        if not isinstance(item, dict):
            issues.append(
                {
                    "severity": "error",
                    "code": "invalid_support_item",
                    "message": f"{claim_id}: support[{idx}] must be an object",
                }
            )
            status = "blocked"
            continue

        raw_doi = str(item.get("doi") or "")
        doi = normalize_doi(raw_doi)
        item["doi"] = doi

        if not doi:
            if require_doi:
                issues.append(
                    {
                        "severity": "error",
                        "code": "missing_doi",
                        "message": f"{claim_id}: support[{idx}] missing DOI",
                    }
                )
                status = "blocked"
            continue

        if not is_valid_doi(doi):
            issues.append(
                {
                    "severity": "error",
                    "code": "invalid_doi_format",
                    "message": f"{claim_id}: support[{idx}] DOI is malformed ({doi})",
                }
            )
            status = "blocked"
            continue

        if offline:
            continue

        try:
            ok, note = _lookup_crossref(doi, timeout)
        except requests.RequestException as exc:
            issues.append(
                {
                    "severity": "error",
                    "code": "crossref_lookup_failed",
                    "message": f"{claim_id}: support[{idx}] DOI lookup error: {exc}",
                }
            )
            status = "blocked"
            continue

        if not ok:
            issues.append(
                {
                    "severity": "error",
                    "code": "crossref_not_resolved",
                    "message": f"{claim_id}: support[{idx}] DOI unresolved ({note})",
                }
            )
            status = "blocked"

    normalized_claim["status"] = status
    normalized_claim["support"] = support
    return issues, normalized_claim


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Validate DOI values in claim support records."
    )
    parser.add_argument("--claims", type=Path, required=True, help="Claims JSON input")
    parser.add_argument("--out", type=Path, required=True, help="DOI report output JSON")
    parser.add_argument(
        "--offline",
        action="store_true",
        help="Skip Crossref lookups and only validate DOI format",
    )
    parser.add_argument(
        "--timeout",
        type=float,
        default=8.0,
        help="HTTP timeout in seconds for Crossref lookup",
    )
    parser.add_argument(
        "--require-doi",
        action="store_true",
        help="Require DOI in each support item",
    )
    parser.add_argument(
        "--claims-out",
        type=Path,
        default=None,
        help="Optional output path for normalized claims payload",
    )
    return parser


def main() -> int:
    args = build_parser().parse_args()

    try:
        run_id, claims, payload = read_claim_payload(args.claims)
    except Exception as exc:
        print(f"✗ Failed to read claims file: {exc}")
        return EXIT_RUNTIME

    issues: list[dict[str, str]] = []
    normalized_claims: list[dict[str, Any]] = []
    for claim in claims:
        if not isinstance(claim, dict):
            issues.append(
                {
                    "severity": "error",
                    "code": "invalid_claim_type",
                    "message": "Each claim entry must be an object",
                }
            )
            continue
        claim_issues, normalized_claim = _check_claim_support_dois(
            claim,
            offline=args.offline,
            timeout=args.timeout,
            require_doi=args.require_doi,
        )
        issues.extend(claim_issues)
        normalized_claims.append(normalized_claim)

    errors = sum(1 for issue in issues if issue["severity"] == "error")
    report = {
        "run_id": ensure_run_id(run_id),
        "checked_at": utc_timestamp(),
        "offline_mode": args.offline,
        "summary": {
            "total_claims": len(normalized_claims),
            "errors": errors,
            "valid": errors == 0,
        },
        "issues": issues,
        "normalized_claims": normalized_claims,
    }
    write_json(args.out, report)

    if args.claims_out is not None:
        normalized_payload = dict(payload)
        normalized_payload["run_id"] = report["run_id"]
        normalized_payload["claims"] = normalized_claims
        write_json(args.claims_out, normalized_payload)

    if errors > 0:
        print(f"✗ DOI verification failed: {errors} errors")
        return EXIT_VALIDATION

    print(f"✓ DOI verification passed: {len(normalized_claims)} claims")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

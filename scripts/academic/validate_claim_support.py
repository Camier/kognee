#!/usr/bin/env python3
"""Validate claim-to-support integrity for academic writing artifacts."""

from __future__ import annotations

import argparse
from pathlib import Path
from typing import Any

try:
    from .academic_pipeline_common import (
        ALLOWED_STATUSES,
        EXIT_RUNTIME,
        EXIT_VALIDATION,
        ensure_run_id,
        read_claim_payload,
        utc_timestamp,
        write_json,
    )
except ImportError:  # pragma: no cover - supports direct script execution
    from academic_pipeline_common import (
        ALLOWED_STATUSES,
        EXIT_RUNTIME,
        EXIT_VALIDATION,
        ensure_run_id,
        read_claim_payload,
        utc_timestamp,
        write_json,
    )


def _validate_claim(
    claim: dict[str, Any], *, require_all_verified: bool
) -> tuple[list[dict[str, str]], dict[str, Any]]:
    issues: list[dict[str, str]] = []
    normalized = dict(claim)

    claim_id = str(claim.get("claim_id") or "").strip()
    claim_text = str(claim.get("claim_text") or "").strip()
    status = str(claim.get("status") or "").strip().lower()
    support = claim.get("support")

    if not claim_id:
        issues.append(
            {
                "severity": "error",
                "code": "missing_claim_id",
                "message": "Claim is missing claim_id",
            }
        )
        claim_id = "UNKNOWN"

    if not claim_text:
        issues.append(
            {
                "severity": "error",
                "code": "missing_claim_text",
                "message": f"{claim_id}: claim_text is empty",
            }
        )

    if status not in ALLOWED_STATUSES:
        issues.append(
            {
                "severity": "error",
                "code": "invalid_status",
                "message": f"{claim_id}: unsupported status '{status}'",
            }
        )
        status = "blocked"

    if not isinstance(support, list):
        issues.append(
            {
                "severity": "error",
                "code": "invalid_support_type",
                "message": f"{claim_id}: support must be a list",
            }
        )
        support = []

    if status == "verified" and len(support) == 0:
        issues.append(
            {
                "severity": "error",
                "code": "verified_without_support",
                "message": f"{claim_id}: verified claim must include support records",
            }
        )
        status = "blocked"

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

        source_id = str(item.get("source_id") or "").strip()
        locator = str(item.get("locator") or "").strip()
        if not source_id:
            issues.append(
                {
                    "severity": "error",
                    "code": "missing_source_id",
                    "message": f"{claim_id}: support[{idx}] missing source_id",
                }
            )
            status = "blocked"
        if not locator:
            issues.append(
                {
                    "severity": "error",
                    "code": "missing_locator",
                    "message": f"{claim_id}: support[{idx}] missing locator",
                }
            )
            status = "blocked"

    if require_all_verified and status != "verified":
        issues.append(
            {
                "severity": "error",
                "code": "non_verified_claim",
                "message": f"{claim_id}: non-verified claims are not allowed in strict mode",
            }
        )

    normalized["status"] = status
    normalized["support"] = support
    normalized["claim_id"] = claim_id
    return issues, normalized


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Validate claim support structure and status consistency."
    )
    parser.add_argument("--claims", type=Path, required=True, help="Claims JSON input")
    parser.add_argument("--out", type=Path, required=True, help="Validation report JSON")
    parser.add_argument(
        "--require-all-verified",
        action="store_true",
        help="Fail validation if any claim status is not 'verified'",
    )
    parser.add_argument(
        "--claims-out",
        type=Path,
        default=None,
        help="Optional path to write normalized claims payload",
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
        claim_issues, normalized = _validate_claim(
            claim, require_all_verified=args.require_all_verified
        )
        issues.extend(claim_issues)
        normalized_claims.append(normalized)

    error_count = sum(1 for issue in issues if issue["severity"] == "error")
    warning_count = sum(1 for issue in issues if issue["severity"] == "warn")

    report = {
        "run_id": ensure_run_id(run_id),
        "checked_at": utc_timestamp(),
        "summary": {
            "total_claims": len(normalized_claims),
            "verified": sum(1 for c in normalized_claims if c.get("status") == "verified"),
            "unverified": sum(
                1 for c in normalized_claims if c.get("status") == "unverified"
            ),
            "blocked": sum(1 for c in normalized_claims if c.get("status") == "blocked"),
            "errors": error_count,
            "warnings": warning_count,
            "valid": error_count == 0,
        },
        "issues": issues,
        "normalized_claims": normalized_claims,
    }
    write_json(args.out, report)

    claims_out = args.claims_out
    if claims_out is not None:
        normalized_payload = dict(payload)
        normalized_payload["run_id"] = report["run_id"]
        normalized_payload["claims"] = normalized_claims
        write_json(claims_out, normalized_payload)

    if error_count > 0:
        print(f"✗ Claim validation failed: {error_count} errors")
        return EXIT_VALIDATION

    print(f"✓ Claim validation passed: {len(normalized_claims)} claims")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

#!/usr/bin/env python3
"""Run policy compliance checks before manuscript export."""

from __future__ import annotations

import argparse
import json
from pathlib import Path
import re
from typing import Any

try:
    from .academic_pipeline_common import (
        EXIT_OK,
        EXIT_RUNTIME,
        EXIT_VALIDATION,
        ensure_run_id,
        read_claim_payload,
        utc_timestamp,
        write_json,
    )
except ImportError:
    from academic_pipeline_common import (
        EXIT_OK,
        EXIT_RUNTIME,
        EXIT_VALIDATION,
        ensure_run_id,
        read_claim_payload,
        utc_timestamp,
        write_json,
    )


DEFAULT_POLICY: dict[str, Any] = {
    "policy_name": "default-academic-v1",
    "require_ai_disclosure": True,
    "forbid_ai_authorship": True,
    "require_verified_claims": True,
}

AI_AUTHOR_PATTERNS = [
    re.compile(r"\bchatgpt\b", re.IGNORECASE),
    re.compile(r"\bgpt[-\s]?\d*", re.IGNORECASE),
    re.compile(r"\bclaude\b", re.IGNORECASE),
    re.compile(r"\bgemini\b", re.IGNORECASE),
    re.compile(r"\bcopilot\b", re.IGNORECASE),
    re.compile(r"\bopenai\b", re.IGNORECASE),
    re.compile(r"\banthropic\b", re.IGNORECASE),
    re.compile(r"\bllm\b", re.IGNORECASE),
    re.compile(r"\bartificial intelligence\b", re.IGNORECASE),
    re.compile(r"\bai assistant\b", re.IGNORECASE),
]


def _load_json_object(path: Path) -> dict[str, Any]:
    with path.open("r", encoding="utf-8") as handle:
        payload = json.load(handle)
    if not isinstance(payload, dict):
        raise ValueError(f"Expected JSON object in {path}")
    return payload


def _load_policy(path: Path | None) -> dict[str, Any]:
    policy = dict(DEFAULT_POLICY)
    if path is None:
        return policy

    loaded = _load_json_object(path)
    for key in DEFAULT_POLICY:
        if key in loaded:
            policy[key] = loaded[key]
    if "policy_name" in loaded:
        policy["policy_name"] = loaded["policy_name"]
    return policy


def _extract_author_names(submission: dict[str, Any]) -> list[str]:
    authors = submission.get("authors")
    if isinstance(authors, str):
        return [authors.strip()] if authors.strip() else []

    names: list[str] = []
    if isinstance(authors, list):
        for item in authors:
            if isinstance(item, str):
                name = item.strip()
                if name:
                    names.append(name)
                continue
            if isinstance(item, dict):
                name = str(item.get("name") or item.get("full_name") or "").strip()
                if name:
                    names.append(name)
    return names


def _contains_ai_author_name(name: str) -> bool:
    return any(pattern.search(name) is not None for pattern in AI_AUTHOR_PATTERNS)


def _extract_disclosure_text(submission: dict[str, Any]) -> str:
    keys = [
        "ai_disclosure",
        "disclosure",
        "disclosure_text",
        "ai_assistance_disclosure",
    ]
    for key in keys:
        value = submission.get(key)
        if isinstance(value, str) and value.strip():
            return value.strip()
    return ""


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Run compliance checks for academic writing artifacts."
    )
    parser.add_argument("--claims", type=Path, required=True, help="Claims JSON input")
    parser.add_argument(
        "--submission",
        type=Path,
        required=True,
        help="Submission metadata JSON (authors + disclosure)",
    )
    parser.add_argument(
        "--policy",
        type=Path,
        default=None,
        help="Optional policy JSON override",
    )
    parser.add_argument("--out", type=Path, required=True, help="Compliance report JSON")
    return parser


def main() -> int:
    args = build_parser().parse_args()

    try:
        run_id, claims, _ = read_claim_payload(args.claims)
        submission = _load_json_object(args.submission)
        policy = _load_policy(args.policy)
    except Exception as exc:
        print(f"✗ Failed to load compliance inputs: {exc}")
        return EXIT_RUNTIME

    issues: list[dict[str, str]] = []
    checklist: list[dict[str, str | bool]] = []

    authors = _extract_author_names(submission)
    disclosure = _extract_disclosure_text(submission)
    claim_statuses = [str(c.get("status") or "").lower() for c in claims if isinstance(c, dict)]
    verified_count = sum(1 for status in claim_statuses if status == "verified")
    unverified_count = sum(1 for status in claim_statuses if status == "unverified")
    blocked_count = sum(1 for status in claim_statuses if status == "blocked")

    require_disclosure = bool(policy.get("require_ai_disclosure", True))
    forbid_ai_authorship = bool(policy.get("forbid_ai_authorship", True))
    require_verified_claims = bool(policy.get("require_verified_claims", True))

    if require_disclosure and not disclosure:
        issues.append(
            {
                "severity": "error",
                "code": "missing_disclosure",
                "message": "Policy requires AI assistance disclosure text",
            }
        )
        checklist.append(
            {
                "check": "ai_disclosure_present",
                "passed": False,
                "message": "Disclosure missing",
            }
        )
    else:
        checklist.append(
            {
                "check": "ai_disclosure_present",
                "passed": True,
                "message": "Disclosure present or not required",
            }
        )

    ai_authors = [name for name in authors if _contains_ai_author_name(name)]
    if forbid_ai_authorship and ai_authors:
        issues.append(
            {
                "severity": "error",
                "code": "ai_listed_as_author",
                "message": f"AI-like author names found: {', '.join(ai_authors)}",
            }
        )
        checklist.append(
            {
                "check": "no_ai_authorship",
                "passed": False,
                "message": "AI entity appears in author list",
            }
        )
    else:
        checklist.append(
            {
                "check": "no_ai_authorship",
                "passed": True,
                "message": "Author list has no AI entities or policy does not forbid it",
            }
        )

    if require_verified_claims and any(status != "verified" for status in claim_statuses):
        issues.append(
            {
                "severity": "error",
                "code": "non_verified_claims_present",
                "message": "Policy requires all claims to be verified",
            }
        )
        checklist.append(
            {
                "check": "all_claims_verified",
                "passed": False,
                "message": "One or more claims are not verified",
            }
        )
    else:
        checklist.append(
            {
                "check": "all_claims_verified",
                "passed": True,
                "message": "All claims verified or policy does not require it",
            }
        )

    if len(claim_statuses) == 0:
        issues.append(
            {
                "severity": "error",
                "code": "no_claims",
                "message": "Claims payload is empty",
            }
        )

    errors = sum(1 for issue in issues if issue["severity"] == "error")
    report = {
        "run_id": ensure_run_id(run_id),
        "checked_at": utc_timestamp(),
        "policy": policy,
        "summary": {
            "total_claims": len(claim_statuses),
            "verified_claims": verified_count,
            "unverified_claims": unverified_count,
            "blocked_claims": blocked_count,
            "errors": errors,
            "valid": errors == 0,
        },
        "checklist": checklist,
        "issues": issues,
        "submission_metadata": {
            "title": str(submission.get("title") or ""),
            "authors": authors,
            "disclosure_present": bool(disclosure),
        },
    }
    write_json(args.out, report)

    if errors > 0:
        print(f"✗ Compliance gate failed: {errors} errors")
        return EXIT_VALIDATION

    print("✓ Compliance gate passed")
    return EXIT_OK


if __name__ == "__main__":
    raise SystemExit(main())

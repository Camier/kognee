#!/usr/bin/env python3
"""Shared utilities for academic writing pipeline scripts."""

from __future__ import annotations

from datetime import datetime, timezone
import json
from pathlib import Path
import re
from typing import Any

EXIT_OK = 0
EXIT_VALIDATION = 1
EXIT_RUNTIME = 2

ALLOWED_STATUSES = {"verified", "unverified", "blocked"}
DOI_RE = re.compile(r"^10\.[0-9]{4,9}/[-._;()/:A-Za-z0-9]+$")


def utc_timestamp() -> str:
    """Return an ISO-8601 UTC timestamp string."""
    return datetime.now(timezone.utc).isoformat()


def normalize_doi(raw: str | None) -> str:
    """Normalize DOI from URL/prefixed variants to canonical token form."""
    if raw is None:
        return ""

    doi = str(raw).strip()
    if not doi:
        return ""

    doi = re.sub(r"^\s*https?://(dx\.)?doi\.org/", "", doi, flags=re.IGNORECASE)
    doi = re.sub(r"^\s*doi:\s*", "", doi, flags=re.IGNORECASE)
    return doi.strip()


def load_json(path: Path) -> Any:
    with path.open("r", encoding="utf-8") as handle:
        return json.load(handle)


def write_json(path: Path, payload: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8") as handle:
        json.dump(payload, handle, indent=2, ensure_ascii=False)
        handle.write("\n")


def read_claim_payload(path: Path) -> tuple[str, list[dict[str, Any]], dict[str, Any]]:
    """Read claims payload and return run_id, claims, and full payload."""
    payload = load_json(path)

    if isinstance(payload, dict):
        run_id = str(payload.get("run_id") or "")
        claims = payload.get("claims")
        if not isinstance(claims, list):
            raise ValueError("Claims payload must contain a list under 'claims'")
        return run_id, claims, payload

    if isinstance(payload, list):
        # Backward-compatible shape: bare list of claims
        return "", payload, {"claims": payload}

    raise ValueError("Claims payload must be either an object or a list")


def ensure_run_id(run_id: str | None) -> str:
    if run_id:
        return run_id
    return utc_timestamp().replace(":", "-")


def is_valid_doi(doi: str) -> bool:
    return DOI_RE.match(doi) is not None

#!/usr/bin/env python3
"""Orchestrate the academic writing validation pipeline end-to-end."""

from __future__ import annotations

import argparse
from pathlib import Path
import subprocess
import sys
from typing import Any

try:
    from .academic_pipeline_common import (
        EXIT_OK,
        EXIT_RUNTIME,
        EXIT_VALIDATION,
        ensure_run_id,
        load_json,
        utc_timestamp,
        write_json,
    )
except ImportError:  # pragma: no cover - supports direct script execution
    from academic_pipeline_common import (
        EXIT_OK,
        EXIT_RUNTIME,
        EXIT_VALIDATION,
        ensure_run_id,
        load_json,
        utc_timestamp,
        write_json,
    )

REPO_ROOT = Path(__file__).resolve().parents[2]


def _resolve_default_path(relative_path: str) -> Path:
    return REPO_ROOT / relative_path


def _resolve_matrix_relative_path(path_value: str, *, matrix_path: Path) -> Path:
    candidate = Path(path_value)
    if candidate.is_absolute():
        return candidate.resolve()

    repo_candidate = _resolve_default_path(path_value).resolve()
    if repo_candidate.exists():
        return repo_candidate
    return (matrix_path.parent / candidate).resolve()


def _require_bool(value: Any, *, field_name: str) -> bool:
    if isinstance(value, bool):
        return value
    raise ValueError(f"Expected boolean for '{field_name}', got {type(value).__name__}")


def _resolve_study_profile(*, matrix_path: Path, study_type: str) -> dict[str, Any]:
    payload = load_json(matrix_path)
    if not isinstance(payload, dict):
        raise ValueError("Gate matrix must be a JSON object")

    profiles = payload.get("profiles")
    if not isinstance(profiles, dict) or not profiles:
        raise ValueError("Gate matrix must define a non-empty 'profiles' object")

    study_types = payload.get("study_types")
    if not isinstance(study_types, list) or not study_types:
        raise ValueError("Gate matrix must define a non-empty 'study_types' list")

    normalized_study_type = study_type.strip().lower()
    selected_study_type: dict[str, Any] | None = None
    available_study_types: list[str] = []
    for candidate in study_types:
        if not isinstance(candidate, dict):
            continue
        candidate_id = candidate.get("id")
        if not isinstance(candidate_id, str) or not candidate_id.strip():
            continue
        candidate_id = candidate_id.strip()
        available_study_types.append(candidate_id)
        if candidate_id.lower() == normalized_study_type:
            selected_study_type = candidate

    if selected_study_type is None:
        choices = ", ".join(sorted(available_study_types))
        raise ValueError(
            f"Unknown study type '{study_type}'. Available study types: {choices or '(none)'}"
        )

    profile_name = selected_study_type.get("recommended_profile")
    if not isinstance(profile_name, str) or not profile_name.strip():
        raise ValueError(
            f"Study type '{selected_study_type['id']}' does not define a valid recommended_profile"
        )
    profile_name = profile_name.strip()

    profile = profiles.get(profile_name)
    if not isinstance(profile, dict):
        raise ValueError(
            f"Study type '{selected_study_type['id']}' references unknown profile '{profile_name}'"
        )

    policy_file = profile.get("policy_file")
    if not isinstance(policy_file, str) or not policy_file.strip():
        raise ValueError(f"Profile '{profile_name}' must define a non-empty 'policy_file'")
    policy_path = _resolve_matrix_relative_path(policy_file.strip(), matrix_path=matrix_path)
    if not policy_path.exists():
        raise ValueError(f"Policy file not found for profile '{profile_name}': {policy_path}")

    require_doi = _require_bool(profile.get("require_doi"), field_name="require_doi")
    require_all_verified = _require_bool(
        profile.get("require_all_verified"), field_name="require_all_verified"
    )
    return {
        "matrix_path": str(matrix_path),
        "study_type": selected_study_type["id"],
        "resolved_profile": profile_name,
        "resolved_policy": str(policy_path),
        "require_doi": require_doi,
        "require_all_verified": require_all_verified,
    }


def _run_stage(
    *,
    stage_name: str,
    command: list[str],
    timeout_seconds: int,
) -> dict[str, Any]:
    print(f"→ {stage_name}")
    print(f"  $ {' '.join(command)}")
    try:
        result = subprocess.run(
            command,
            text=True,
            capture_output=True,
            check=False,
            timeout=timeout_seconds,
        )
        stage_result = {
            "stage": stage_name,
            "status": "passed" if result.returncode == 0 else "failed",
            "exit_code": result.returncode,
            "stdout": result.stdout,
            "stderr": result.stderr,
        }
    except subprocess.TimeoutExpired as exc:
        stage_result = {
            "stage": stage_name,
            "status": "failed",
            "exit_code": EXIT_RUNTIME,
            "stdout": exc.stdout or "",
            "stderr": f"Stage timed out after {timeout_seconds}s",
        }

    if stage_result["status"] == "passed":
        print(f"  ✓ {stage_name} passed")
    else:
        print(f"  ✗ {stage_name} failed (exit {stage_result['exit_code']})")

    return stage_result


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Run claim generation, validation, compliance, and citation handoff."
    )
    parser.add_argument(
        "--query-file",
        type=Path,
        default=_resolve_default_path("academic_pipeline/templates/queries.json"),
        help="Input query JSON file",
    )
    parser.add_argument(
        "--submission",
        type=Path,
        default=_resolve_default_path(
            "academic_pipeline/templates/submission_metadata.json"
        ),
        help="Submission metadata JSON for compliance stage",
    )
    parser.add_argument(
        "--bibliography-ssot",
        type=Path,
        default=_resolve_default_path(
            "academic_pipeline/templates/bibliography_ssot.json"
        ),
        help="Bibliography source-of-truth JSON for citation handoff",
    )
    parser.add_argument(
        "--policy",
        type=Path,
        default=None,
        help="Optional compliance policy JSON override",
    )
    parser.add_argument(
        "--study-type",
        default="",
        help="Study design identifier from gate matrix (e.g. rct, qualitative)",
    )
    parser.add_argument(
        "--gate-matrix",
        type=Path,
        default=_resolve_default_path(
            "academic_pipeline/templates/study_design_gate_matrix.fr.json"
        ),
        help="Study design gate matrix JSON (used when --study-type is provided)",
    )
    parser.add_argument(
        "--output-dir",
        type=Path,
        default=_resolve_default_path("academic_pipeline/latest"),
        help="Directory for pipeline artifacts",
    )
    parser.add_argument("--dataset", default="ethnopharma_corpus", help="Cognee dataset name")
    parser.add_argument("--top-k", type=int, default=5, help="Top-k retrieval for claim mapping")
    parser.add_argument("--section", default="unspecified", help="Default section label")
    parser.add_argument("--run-id", default="", help="Optional run identifier")
    parser.add_argument(
        "--stage-timeout",
        type=int,
        default=900,
        help="Timeout (seconds) per stage subprocess",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Generate placeholder claims without calling Cognee",
    )
    parser.add_argument(
        "--offline",
        action="store_true",
        help="Skip Crossref HTTP during DOI checks",
    )
    parser.add_argument(
        "--require-doi",
        action="store_true",
        help="Require DOI on each support record during DOI checks",
    )
    parser.add_argument(
        "--require-all-verified",
        action="store_true",
        help="Require all claims to be verified at claim validation stage",
    )
    parser.add_argument(
        "--skip-compliance",
        action="store_true",
        help="Skip compliance stage",
    )
    parser.add_argument(
        "--skip-citation-handoff",
        action="store_true",
        help="Skip citation handoff stage",
    )
    return parser


def _append_if(condition: bool, args: list[str], token: str) -> None:
    if condition:
        args.append(token)


def main() -> int:
    args = build_parser().parse_args()

    run_id = ensure_run_id(args.run_id)
    output_dir = args.output_dir.resolve()
    output_dir.mkdir(parents=True, exist_ok=True)

    python_bin = sys.executable
    scripts_dir = REPO_ROOT / "scripts" / "academic"

    claims_raw = output_dir / "claims.raw.json"
    claim_validation = output_dir / "claim_validation.json"
    claims_validated = output_dir / "claims.validated.json"
    doi_report = output_dir / "doi_report.json"
    claims_doi_checked = output_dir / "claims.doi_checked.json"
    compliance_report = output_dir / "compliance_report.json"
    citation_handoff = output_dir / "citation_handoff.json"
    summary_path = output_dir / "pipeline_summary.json"

    resolved_policy = args.policy.resolve() if args.policy is not None else None
    resolved_require_doi = bool(args.require_doi)
    resolved_require_all_verified = bool(args.require_all_verified)
    study_profile_context: dict[str, Any] = {
        "study_type": "",
        "gate_matrix": "",
        "resolved_profile": "",
    }
    if args.study_type.strip():
        try:
            matrix_path = args.gate_matrix.resolve()
            profile_context = _resolve_study_profile(
                matrix_path=matrix_path,
                study_type=args.study_type,
            )
        except (OSError, ValueError) as exc:
            print(f"✗ study_type resolution failed: {exc}")
            write_json(
                summary_path,
                {
                    "run_id": run_id,
                    "completed_at": utc_timestamp(),
                    "success": False,
                    "failed_stage": "study_type_resolution",
                    "execution_config": {
                        "study_type": args.study_type,
                        "gate_matrix": str(args.gate_matrix),
                        "resolved_profile": "",
                        "resolved_policy": str(resolved_policy) if resolved_policy else "",
                        "require_doi": resolved_require_doi,
                        "require_all_verified": resolved_require_all_verified,
                    },
                    "stage_results": [],
                },
            )
            return EXIT_VALIDATION

        study_profile_context = {
            "study_type": profile_context["study_type"],
            "gate_matrix": profile_context["matrix_path"],
            "resolved_profile": profile_context["resolved_profile"],
        }
        if resolved_policy is None:
            resolved_policy = Path(profile_context["resolved_policy"])
        resolved_require_doi = resolved_require_doi or bool(profile_context["require_doi"])
        resolved_require_all_verified = resolved_require_all_verified or bool(
            profile_context["require_all_verified"]
        )
        print(
            "ℹ study-type profile applied:"
            f" {study_profile_context['study_type']} -> {study_profile_context['resolved_profile']}"
        )

    stage_results: list[dict[str, Any]] = []

    execution_config = {
        "study_type": study_profile_context["study_type"],
        "gate_matrix": study_profile_context["gate_matrix"],
        "resolved_profile": study_profile_context["resolved_profile"],
        "resolved_policy": str(resolved_policy) if resolved_policy else "",
        "require_doi": resolved_require_doi,
        "require_all_verified": resolved_require_all_verified,
    }

    def write_summary(*, success: bool, failed_stage: str) -> None:
        payload: dict[str, Any] = {
            "run_id": run_id,
            "completed_at": utc_timestamp(),
            "success": success,
            "failed_stage": failed_stage,
            "execution_config": execution_config,
            "stage_results": stage_results,
        }
        if success:
            payload["artifacts"] = {
                "claims_raw": str(claims_raw),
                "claim_validation": str(claim_validation),
                "claims_validated": str(claims_validated),
                "doi_report": str(doi_report),
                "claims_doi_checked": str(claims_doi_checked),
                "compliance_report": str(compliance_report),
                "citation_handoff": str(citation_handoff),
            }
        write_json(summary_path, payload)

    stage_results.append(
        _run_stage(
            stage_name="generate_claims_map",
            timeout_seconds=args.stage_timeout,
            command=[
                python_bin,
                str(scripts_dir / "generate_claims_map.py"),
                "--query-file",
                str(args.query_file),
                "--section",
                args.section,
                "--dataset",
                args.dataset,
                "--top-k",
                str(args.top_k),
                "--run-id",
                run_id,
                "--out",
                str(claims_raw),
                *(["--dry-run"] if args.dry_run else []),
            ],
        )
    )
    if stage_results[-1]["status"] != "passed":
        write_summary(success=False, failed_stage="generate_claims_map")
        return EXIT_VALIDATION

    validate_cmd = [
        python_bin,
        str(scripts_dir / "validate_claim_support.py"),
        "--claims",
        str(claims_raw),
        "--out",
        str(claim_validation),
        "--claims-out",
        str(claims_validated),
    ]
    _append_if(resolved_require_all_verified, validate_cmd, "--require-all-verified")
    stage_results.append(
        _run_stage(
            stage_name="validate_claim_support",
            command=validate_cmd,
            timeout_seconds=args.stage_timeout,
        )
    )
    if stage_results[-1]["status"] != "passed":
        write_summary(success=False, failed_stage="validate_claim_support")
        return EXIT_VALIDATION

    doi_cmd = [
        python_bin,
        str(scripts_dir / "verify_doi_metadata.py"),
        "--claims",
        str(claims_validated),
        "--out",
        str(doi_report),
        "--claims-out",
        str(claims_doi_checked),
    ]
    _append_if(args.offline, doi_cmd, "--offline")
    _append_if(resolved_require_doi, doi_cmd, "--require-doi")
    stage_results.append(
        _run_stage(
            stage_name="verify_doi_metadata",
            command=doi_cmd,
            timeout_seconds=args.stage_timeout,
        )
    )
    if stage_results[-1]["status"] != "passed":
        write_summary(success=False, failed_stage="verify_doi_metadata")
        return EXIT_VALIDATION

    if args.skip_compliance:
        stage_results.append(
            {
                "stage": "run_compliance_gate",
                "status": "skipped",
                "exit_code": EXIT_OK,
                "stdout": "",
                "stderr": "",
            }
        )
        print("→ run_compliance_gate")
        print("  ↷ skipped")
    else:
        compliance_cmd = [
            python_bin,
            str(scripts_dir / "run_compliance_gate.py"),
            "--claims",
            str(claims_doi_checked),
            "--submission",
            str(args.submission),
            "--out",
            str(compliance_report),
        ]
        if resolved_policy is not None:
            compliance_cmd.extend(["--policy", str(resolved_policy)])
        stage_results.append(
            _run_stage(
                stage_name="run_compliance_gate",
                command=compliance_cmd,
                timeout_seconds=args.stage_timeout,
            )
        )
        if stage_results[-1]["status"] != "passed":
            write_summary(success=False, failed_stage="run_compliance_gate")
            return EXIT_VALIDATION

    if args.skip_citation_handoff:
        stage_results.append(
            {
                "stage": "build_citation_handoff",
                "status": "skipped",
                "exit_code": EXIT_OK,
                "stdout": "",
                "stderr": "",
            }
        )
        print("→ build_citation_handoff")
        print("  ↷ skipped")
    else:
        stage_results.append(
            _run_stage(
                stage_name="build_citation_handoff",
                command=[
                    python_bin,
                    str(scripts_dir / "build_citation_handoff.py"),
                    "--claims",
                    str(claims_doi_checked),
                    "--bibliography-ssot",
                    str(args.bibliography_ssot),
                    "--out",
                    str(citation_handoff),
                ],
                timeout_seconds=args.stage_timeout,
            )
        )
        if stage_results[-1]["status"] != "passed":
            write_summary(success=False, failed_stage="build_citation_handoff")
            return EXIT_VALIDATION

    write_summary(success=True, failed_stage="")

    print("✓ Academic pipeline completed")
    print(f"  Summary: {summary_path}")
    return EXIT_OK


if __name__ == "__main__":
    raise SystemExit(main())

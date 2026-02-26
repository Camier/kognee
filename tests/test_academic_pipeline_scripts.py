import json
from pathlib import Path
import subprocess
import sys

REPO_ROOT = Path(__file__).resolve().parents[1]
ACADEMIC_SCRIPTS_DIR = REPO_ROOT / "scripts" / "academic"
if str(ACADEMIC_SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(ACADEMIC_SCRIPTS_DIR))

from generate_claims_map import _extract_claim_text


def _write_json(path: Path, payload: object) -> None:
    path.write_text(json.dumps(payload, indent=2), encoding="utf-8")


def _read_json(path: Path) -> object:
    return json.loads(path.read_text(encoding="utf-8"))


def _run_script(script_name: str, *args: str) -> subprocess.CompletedProcess[str]:
    command = [sys.executable, str(ACADEMIC_SCRIPTS_DIR / script_name), *args]
    return subprocess.run(
        command,
        cwd=str(REPO_ROOT),
        text=True,
        capture_output=True,
        check=False,
    )


def test_extract_claim_text_flattens_stringified_lists_and_deduplicates() -> None:
    raw = [
        "['Mesembrine is a primary alkaloid.']",
        "['Mesembrine is a primary alkaloid.']",
    ]
    text = _extract_claim_text(raw, "dummy query")
    assert text == "Mesembrine is a primary alkaloid."


def test_extract_claim_text_handles_nested_dict_and_list_shapes() -> None:
    raw = [
        {"text": "Mesembrenone is also reported."},
        {"content": ["Mesembrenone is also reported.", "PDE4 interaction is noted."]},
    ]
    text = _extract_claim_text(raw, "dummy query")
    assert text == "Mesembrenone is also reported. PDE4 interaction is noted."


def test_generate_claims_map_dry_run(tmp_path: Path) -> None:
    queries_path = tmp_path / "queries.json"
    out_path = tmp_path / "claims.json"
    _write_json(
        queries_path,
        {
            "queries": [
                {"section": "intro", "query_text": "What is mesembrine?"},
                {"section": "discussion", "query_text": "How is it synthesized?"},
            ]
        },
    )

    result = _run_script(
        "generate_claims_map.py",
        "--query-file",
        str(queries_path),
        "--dataset",
        "ethnopharma_corpus",
        "--out",
        str(out_path),
        "--dry-run",
    )

    assert result.returncode == 0, result.stderr
    payload = _read_json(out_path)
    assert isinstance(payload, dict)
    claims = payload["claims"]
    assert len(claims) == 2
    assert all(claim["status"] == "unverified" for claim in claims)


def test_validate_claim_support_blocks_verified_without_support(tmp_path: Path) -> None:
    claims_path = tmp_path / "claims.json"
    report_path = tmp_path / "validation_report.json"
    normalized_claims_path = tmp_path / "claims_normalized.json"

    _write_json(
        claims_path,
        {
            "run_id": "run-1",
            "claims": [
                {
                    "claim_id": "C-001",
                    "claim_text": "Mesembrine has serotonergic activity.",
                    "status": "verified",
                    "support": [],
                }
            ],
        },
    )

    result = _run_script(
        "validate_claim_support.py",
        "--claims",
        str(claims_path),
        "--out",
        str(report_path),
        "--claims-out",
        str(normalized_claims_path),
    )

    assert result.returncode == 1, result.stdout
    report = _read_json(report_path)
    assert report["summary"]["valid"] is False
    assert report["summary"]["blocked"] == 1
    normalized = _read_json(normalized_claims_path)
    assert normalized["claims"][0]["status"] == "blocked"


def test_verify_doi_metadata_offline_blocks_invalid_doi(tmp_path: Path) -> None:
    claims_path = tmp_path / "claims.json"
    report_path = tmp_path / "doi_report.json"
    normalized_claims_path = tmp_path / "claims_with_doi_status.json"

    _write_json(
        claims_path,
        {
            "run_id": "run-2",
            "claims": [
                {
                    "claim_id": "C-001",
                    "claim_text": "Claim with invalid DOI support.",
                    "status": "verified",
                    "support": [
                        {
                            "source_id": "paper-1",
                            "locator": "chunk:1",
                            "doi": "not-a-doi",
                            "confidence": 0.9,
                        }
                    ],
                }
            ],
        },
    )

    result = _run_script(
        "verify_doi_metadata.py",
        "--claims",
        str(claims_path),
        "--out",
        str(report_path),
        "--claims-out",
        str(normalized_claims_path),
        "--offline",
        "--require-doi",
    )

    assert result.returncode == 1, result.stdout
    report = _read_json(report_path)
    issue_codes = {issue["code"] for issue in report["issues"]}
    assert "invalid_doi_format" in issue_codes
    normalized = _read_json(normalized_claims_path)
    assert normalized["claims"][0]["status"] == "blocked"


def test_build_citation_handoff_resolves_verified_claims(tmp_path: Path) -> None:
    claims_path = tmp_path / "claims.json"
    bibliography_path = tmp_path / "bibliography.json"
    out_path = tmp_path / "citation_handoff.json"

    _write_json(
        claims_path,
        {
            "run_id": "run-3",
            "claims": [
                {
                    "claim_id": "C-001",
                    "claim_text": "Supported claim.",
                    "status": "verified",
                    "support": [
                        {
                            "source_id": "paper-1",
                            "locator": "chunk:7",
                            "doi": "10.1234/demo.1",
                            "confidence": 0.91,
                        }
                    ],
                }
            ],
        },
    )
    _write_json(
        bibliography_path,
        [
            {
                "source_id": "paper-1",
                "doi": "https://doi.org/10.1234/demo.1",
                "external_key": "smith2024",
                "title": "Demo Paper",
                "year": 2024,
                "authors": ["Alice Smith", "Bob Lee"],
            }
        ],
    )

    result = _run_script(
        "build_citation_handoff.py",
        "--claims",
        str(claims_path),
        "--bibliography-ssot",
        str(bibliography_path),
        "--out",
        str(out_path),
    )

    assert result.returncode == 0, result.stdout
    payload = _read_json(out_path)
    assert payload["summary"]["valid"] is True
    assert payload["summary"]["reference_count"] == 1
    assert payload["references"][0]["external_key"] == "smith2024"


def test_run_compliance_gate_blocks_missing_disclosure_and_ai_author(tmp_path: Path) -> None:
    claims_path = tmp_path / "claims.json"
    submission_path = tmp_path / "submission.json"
    out_path = tmp_path / "compliance.json"

    _write_json(
        claims_path,
        {
            "run_id": "run-4",
            "claims": [
                {
                    "claim_id": "C-001",
                    "claim_text": "Supported claim.",
                    "status": "verified",
                    "support": [{"source_id": "paper-1", "locator": "chunk:3"}],
                }
            ],
        },
    )
    _write_json(
        submission_path,
        {
            "title": "Academic Draft",
            "authors": ["Jane Doe", "ChatGPT"],
        },
    )

    result = _run_script(
        "run_compliance_gate.py",
        "--claims",
        str(claims_path),
        "--submission",
        str(submission_path),
        "--out",
        str(out_path),
    )

    assert result.returncode == 1, result.stdout
    report = _read_json(out_path)
    issue_codes = {issue["code"] for issue in report["issues"]}
    assert "missing_disclosure" in issue_codes
    assert "ai_listed_as_author" in issue_codes
    assert report["summary"]["valid"] is False


def test_run_compliance_gate_passes_with_lenient_policy(tmp_path: Path) -> None:
    claims_path = tmp_path / "claims.json"
    submission_path = tmp_path / "submission.json"
    policy_path = tmp_path / "policy.json"
    out_path = tmp_path / "compliance.json"

    _write_json(
        claims_path,
        {
            "run_id": "run-5",
            "claims": [
                {
                    "claim_id": "C-001",
                    "claim_text": "Needs more evidence.",
                    "status": "unverified",
                    "support": [],
                }
            ],
        },
    )
    _write_json(
        submission_path,
        {
            "title": "Draft",
            "authors": [{"name": "Jane Doe"}],
            "ai_disclosure": "LLM used for language editing.",
        },
    )
    _write_json(
        policy_path,
        {
            "policy_name": "lenient-v1",
            "require_ai_disclosure": True,
            "forbid_ai_authorship": True,
            "require_verified_claims": False,
        },
    )

    result = _run_script(
        "run_compliance_gate.py",
        "--claims",
        str(claims_path),
        "--submission",
        str(submission_path),
        "--policy",
        str(policy_path),
        "--out",
        str(out_path),
    )

    assert result.returncode == 0, result.stdout
    report = _read_json(out_path)
    assert report["summary"]["valid"] is True
    assert report["policy"]["policy_name"] == "lenient-v1"


def test_run_academic_pipeline_dry_run_success_with_skips(tmp_path: Path) -> None:
    queries_path = tmp_path / "queries.json"
    out_dir = tmp_path / "pipeline_out"

    _write_json(
        queries_path,
        {
            "queries": [
                {"section": "intro", "query_text": "What is mesembrine?"},
                {"section": "discussion", "query_text": "What are key mechanisms?"},
            ]
        },
    )

    result = _run_script(
        "run_academic_pipeline.py",
        "--query-file",
        str(queries_path),
        "--output-dir",
        str(out_dir),
        "--dry-run",
        "--offline",
        "--skip-compliance",
        "--skip-citation-handoff",
    )

    assert result.returncode == 0, result.stdout
    summary = _read_json(out_dir / "pipeline_summary.json")
    assert summary["success"] is True
    stages = {row["stage"]: row["status"] for row in summary["stage_results"]}
    assert stages["generate_claims_map"] == "passed"
    assert stages["validate_claim_support"] == "passed"
    assert stages["verify_doi_metadata"] == "passed"
    assert stages["run_compliance_gate"] == "skipped"
    assert stages["build_citation_handoff"] == "skipped"


def test_run_academic_pipeline_fails_on_strict_compliance(tmp_path: Path) -> None:
    queries_path = tmp_path / "queries.json"
    submission_path = tmp_path / "submission.json"
    out_dir = tmp_path / "pipeline_out"

    _write_json(
        queries_path,
        {
            "queries": [
                {"section": "intro", "query_text": "What is mesembrine?"},
            ]
        },
    )
    _write_json(
        submission_path,
        {
            "title": "Draft",
            "authors": ["Jane Doe"],
            "ai_disclosure": "LLM used for drafting.",
        },
    )

    result = _run_script(
        "run_academic_pipeline.py",
        "--query-file",
        str(queries_path),
        "--submission",
        str(submission_path),
        "--output-dir",
        str(out_dir),
        "--dry-run",
        "--offline",
        "--skip-citation-handoff",
    )

    assert result.returncode == 1, result.stdout
    summary = _read_json(out_dir / "pipeline_summary.json")
    assert summary["success"] is False
    assert summary["failed_stage"] == "run_compliance_gate"


def test_run_academic_pipeline_study_type_strict_enforces_verified_claims(
    tmp_path: Path,
) -> None:
    queries_path = tmp_path / "queries.json"
    matrix_path = tmp_path / "gate_matrix.json"
    out_dir = tmp_path / "pipeline_out"

    _write_json(
        queries_path,
        {
            "queries": [
                {"section": "intro", "query_text": "What is mesembrine?"},
            ]
        },
    )
    _write_json(
        matrix_path,
        {
            "profiles": {
                "strict": {
                    "policy_file": "academic_pipeline/templates/policy.strict.json",
                    "require_doi": True,
                    "require_all_verified": True,
                }
            },
            "study_types": [
                {"id": "rct", "recommended_profile": "strict"},
            ],
        },
    )

    result = _run_script(
        "run_academic_pipeline.py",
        "--query-file",
        str(queries_path),
        "--gate-matrix",
        str(matrix_path),
        "--study-type",
        "rct",
        "--output-dir",
        str(out_dir),
        "--dry-run",
        "--offline",
        "--skip-compliance",
        "--skip-citation-handoff",
    )

    assert result.returncode == 1, result.stdout
    summary = _read_json(out_dir / "pipeline_summary.json")
    assert summary["success"] is False
    assert summary["failed_stage"] == "validate_claim_support"
    assert summary["execution_config"]["study_type"] == "rct"
    assert summary["execution_config"]["resolved_profile"] == "strict"
    assert summary["execution_config"]["require_all_verified"] is True
    assert summary["execution_config"]["require_doi"] is True


def test_run_academic_pipeline_study_type_lenient_with_policy_override(
    tmp_path: Path,
) -> None:
    queries_path = tmp_path / "queries.json"
    matrix_path = tmp_path / "gate_matrix.json"
    custom_policy_path = tmp_path / "custom_policy.json"
    out_dir = tmp_path / "pipeline_out"

    _write_json(
        queries_path,
        {
            "queries": [
                {"section": "intro", "query_text": "What is mesembrine?"},
            ]
        },
    )
    _write_json(
        matrix_path,
        {
            "profiles": {
                "draft_lenient": {
                    "policy_file": "academic_pipeline/templates/policy.lenient.json",
                    "require_doi": False,
                    "require_all_verified": False,
                }
            },
            "study_types": [
                {"id": "qualitative", "recommended_profile": "draft_lenient"},
            ],
        },
    )
    _write_json(
        custom_policy_path,
        {
            "policy_name": "custom-local",
            "require_ai_disclosure": True,
            "forbid_ai_authorship": True,
            "require_verified_claims": False,
        },
    )

    result = _run_script(
        "run_academic_pipeline.py",
        "--query-file",
        str(queries_path),
        "--gate-matrix",
        str(matrix_path),
        "--study-type",
        "qualitative",
        "--policy",
        str(custom_policy_path),
        "--output-dir",
        str(out_dir),
        "--dry-run",
        "--offline",
        "--skip-compliance",
        "--skip-citation-handoff",
    )

    assert result.returncode == 0, result.stdout
    summary = _read_json(out_dir / "pipeline_summary.json")
    assert summary["success"] is True
    assert summary["execution_config"]["study_type"] == "qualitative"
    assert summary["execution_config"]["resolved_profile"] == "draft_lenient"
    assert summary["execution_config"]["resolved_policy"] == str(custom_policy_path.resolve())
    assert summary["execution_config"]["require_all_verified"] is False
    assert summary["execution_config"]["require_doi"] is False

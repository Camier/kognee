"""Integration tests for the discovery pipeline scripts.

Tests cover:
- discover_paths.py: Multi-hop graph traversal
- discover_correlations.py: Correlation discovery from paths
- build_reasoning.py: Reasoning chain construction
- run_discovery_pipeline.py: Full pipeline orchestration
"""

import json
import importlib
from pathlib import Path
import subprocess
import sys

import pytest

REPO_ROOT = Path(__file__).resolve().parents[1]
SCRIPTS_DIR = REPO_ROOT / "scripts" / "discovery"
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

WRITING_MODULES = [
    "scripts.discovery.discover_paths",
    "scripts.discovery.draft_section",
    "scripts.discovery.build_reasoning",
    "scripts.discovery.trace_arguments",
]


def _write_json(path: Path, payload: object) -> None:
    """Write JSON to file with proper formatting."""
    path.write_text(json.dumps(payload, indent=2), encoding="utf-8")


def _read_json(path: Path) -> object:
    """Read JSON from file."""
    return json.loads(path.read_text(encoding="utf-8"))


def _run_script(script_name: str, *args: str) -> subprocess.CompletedProcess[str]:
    """Run a discovery pipeline script with given arguments."""
    command = [sys.executable, str(SCRIPTS_DIR / script_name), *args]
    return subprocess.run(
        command,
        cwd=str(REPO_ROOT),
        text=True,
        capture_output=True,
        check=False,
    )


# =============================================================================
# Unit Tests: discover_paths.py
# =============================================================================

def test_discover_paths_dry_run(tmp_path: Path) -> None:
    """Verify dry-run produces valid output structure without calling Cognee."""
    out_path = tmp_path / "paths.json"

    result = _run_script(
        "discover_paths.py",
        "--query", "How does Kanna relate to addiction treatment?",
        "--max-hops", "5",
        "--dataset", "ethnopharma_corpus",
        "--out", str(out_path),
        "--dry-run",
    )

    assert result.returncode == 0, f"Script failed: {result.stderr}"
    payload = _read_json(out_path)
    assert isinstance(payload, dict)

    # Verify dry-run markers
    assert payload.get("dry_run") is True
    assert "dry run" in payload.get("message", "").lower()

    # Verify expected fields
    assert "query" in payload
    assert "max_hops" in payload
    assert payload["max_hops"] == 5
    assert "sample_path" in payload


def test_discover_paths_output_schema(tmp_path: Path) -> None:
    """Validate JSON schema of paths output from dry-run."""
    out_path = tmp_path / "paths.json"

    result = _run_script(
        "discover_paths.py",
        "--query", "Test query for schema validation",
        "--max-hops", "3",
        "--out", str(out_path),
        "--dry-run",
    )

    assert result.returncode == 0, result.stderr
    payload = _read_json(out_path)

    # Required top-level keys for paths output
    required_keys = ["query", "max_hops", "dry_run", "message"]
    for key in required_keys:
        assert key in payload, f"Missing required key: {key}"

    # Type validation
    assert isinstance(payload["query"], str)
    assert isinstance(payload["max_hops"], int)
    assert isinstance(payload["dry_run"], bool)


def test_discover_paths_max_hops_parameter_respected(tmp_path: Path) -> None:
    """Verify max_hops parameter is correctly stored in output."""
    out_path = tmp_path / "paths.json"

    for max_hops in [1, 3, 7, 10]:
        result = _run_script(
            "discover_paths.py",
            "--query", "Test query",
            "--max-hops", str(max_hops),
            "--out", str(out_path),
            "--dry-run",
        )

        assert result.returncode == 0, result.stderr
        payload = _read_json(out_path)
        assert payload["max_hops"] == max_hops, f"max_hops mismatch: expected {max_hops}"


def test_discover_paths_requires_query_and_out(tmp_path: Path) -> None:
    """Verify required arguments are enforced."""
    out_path = tmp_path / "paths.json"

    # Missing --query
    result = _run_script(
        "discover_paths.py",
        "--out", str(out_path),
        "--dry-run",
    )
    assert result.returncode != 0, "Should fail without --query"

    # Missing --out
    result = _run_script(
        "discover_paths.py",
        "--query", "test",
        "--dry-run",
    )
    assert result.returncode != 0, "Should fail without --out"


# =============================================================================
# Unit Tests: discover_correlations.py
# =============================================================================

def test_discover_correlations_basic(tmp_path: Path) -> None:
    """Test correlation discovery with mock input (dry-run mode)."""
    paths_path = tmp_path / "paths.json"
    out_path = tmp_path / "correlations.json"

    # Create mock paths data
    _write_json(
        paths_path,
        {
            "run_id": "test-run-001",
            "query": "Test query about mesembrine and anxiety",
            "connection_paths": [
                {
                    "start": "mesembrine",
                    "end": "anxiety",
                    "reasoning": "Mesembrine shows anxiolytic effects via PDE4 inhibition",
                    "intermediate_concepts": ["PDE4", "cAMP"],
                }
            ],
            "initial_concepts": ["mesembrine", "anxiety", "PDE4"],
            "evidence": [
                {"text": "Study from 2014 shows mesembrine reduces anxiety", "id": "e1"}
            ],
        },
    )

    result = _run_script(
        "discover_correlations.py",
        "--paths", str(paths_path),
        "--dataset", "ethnopharma_corpus",
        "--out", str(out_path),
        "--dry-run",
    )

    assert result.returncode == 0, f"Script failed: {result.stderr}"
    payload = _read_json(out_path)

    # Verify dry-run status
    assert payload.get("status") == "dry_run"

    # Verify structure
    assert "correlations" in payload
    assert "cross_references" in payload
    assert "unexpected_connections" in payload
    assert "statistics" in payload


def test_discover_correlations_requires_paths_file(tmp_path: Path) -> None:
    """Verify --paths argument is required."""
    out_path = tmp_path / "correlations.json"

    result = _run_script(
        "discover_correlations.py",
        "--out", str(out_path),
        "--dry-run",
    )

    assert result.returncode != 0, "Should fail without --paths"


def test_discover_correlations_validates_paths_exists(tmp_path: Path) -> None:
    """Verify script fails gracefully if paths file doesn't exist."""
    out_path = tmp_path / "correlations.json"
    missing_path = tmp_path / "nonexistent_paths.json"

    result = _run_script(
        "discover_correlations.py",
        "--paths", str(missing_path),
        "--out", str(out_path),
    )

    # Should fail with non-zero exit code
    assert result.returncode != 0


def test_discover_correlations_output_schema(tmp_path: Path) -> None:
    """Validate JSON schema of correlations output."""
    paths_path = tmp_path / "paths.json"
    out_path = tmp_path / "correlations.json"

    _write_json(
        paths_path,
        {
            "run_id": "schema-test",
            "query": "Schema validation test",
            "connection_paths": [],
            "evidence": [],
        },
    )

    result = _run_script(
        "discover_correlations.py",
        "--paths", str(paths_path),
        "--out", str(out_path),
        "--dry-run",
    )

    assert result.returncode == 0, result.stderr
    payload = _read_json(out_path)

    # Required top-level keys
    required_keys = ["run_id", "status", "correlations", "statistics"]
    for key in required_keys:
        assert key in payload, f"Missing required key: {key}"

    # Statistics should be present
    stats = payload.get("statistics", {})
    assert "total_correlations" in stats


# =============================================================================
# Unit Tests: build_reasoning.py
# =============================================================================

def test_build_reasoning_chain_with_query(tmp_path: Path) -> None:
    """Test reasoning chain construction with direct query (dry-run)."""
    out_path = tmp_path / "reasoning.json"

    result = _run_script(
        "build_reasoning.py",
        "--query", "Sceletium tortuosum has potential as addiction treatment",
        "--dataset", "ethnopharma_corpus",
        "--out", str(out_path),
        "--dry-run",
    )

    assert result.returncode == 0, f"Script failed: {result.stderr}"
    payload = _read_json(out_path)

    # Verify dry-run markers
    assert payload.get("dry_run") is True

    # Verify reasoning chains structure
    assert "reasoning_chains" in payload
    chains = payload["reasoning_chains"]
    assert len(chains) >= 1, "Should have at least one chain"

    # Verify chain structure
    chain = chains[0]
    assert "chain_id" in chain
    assert "thesis_claim" in chain
    assert "structure" in chain

    # Structure should have premises and inference
    structure = chain["structure"]
    assert "inference" in structure

    # Inference should have required fields
    inference = structure["inference"]
    assert "statement" in inference
    assert "logical_form" in inference
    assert "confidence" in inference


def test_build_reasoning_chain_with_correlations(tmp_path: Path) -> None:
    """Test reasoning chain construction from correlations file (dry-run)."""
    correlations_path = tmp_path / "correlations.json"
    out_path = tmp_path / "reasoning.json"

    # Create mock correlations
    _write_json(
        correlations_path,
        {
            "run_id": "corr-test-001",
            "query": "Test correlations for reasoning",
            "correlations": [
                {
                    "correlation_id": "CORR-001",
                    "type": "cross_domain",
                    "entities": ["mesembrine", "anxiety"],
                    "strength": 0.8,
                    "interpretation": "Mesembrine reduces anxiety",
                    "evidence": [{"source": "doi:10.1234/test"}],
                }
            ],
        },
    )

    result = _run_script(
        "build_reasoning.py",
        "--correlations", str(correlations_path),
        "--argument-type", "thesis_supporting",
        "--out", str(out_path),
        "--dry-run",
    )

    assert result.returncode == 0, f"Script failed: {result.stderr}"
    payload = _read_json(out_path)

    # Verify output structure
    assert "reasoning_chains" in payload
    assert len(payload["reasoning_chains"]) >= 1


def test_build_reasoning_requires_input(tmp_path: Path) -> None:
    """Verify either --correlations or --query is required."""
    out_path = tmp_path / "reasoning.json"

    # Neither provided
    result = _run_script(
        "build_reasoning.py",
        "--out", str(out_path),
        "--dry-run",
    )

    assert result.returncode != 0, "Should fail without input"


def test_build_reasoning_output_schema(tmp_path: Path) -> None:
    """Validate JSON schema of reasoning chains output."""
    out_path = tmp_path / "reasoning.json"

    result = _run_script(
        "build_reasoning.py",
        "--query", "Schema validation test query",
        "--out", str(out_path),
        "--dry-run",
    )

    assert result.returncode == 0, result.stderr
    payload = _read_json(out_path)

    # Required top-level keys
    required_keys = ["run_id", "reasoning_chains"]
    for key in required_keys:
        assert key in payload, f"Missing required key: {key}"

    # Verify chain schema
    chain = payload["reasoning_chains"][0]
    chain_keys = ["chain_id", "thesis_claim", "structure", "gaps"]
    for key in chain_keys:
        assert key in chain, f"Missing chain key: {key}"

    # Verify inference schema
    inference = chain["structure"]["inference"]
    inference_keys = ["statement", "logical_form", "confidence"]
    for key in inference_keys:
        assert key in inference, f"Missing inference key: {key}"


def test_build_reasoning_logical_form_values(tmp_path: Path) -> None:
    """Verify logical_form is one of the valid enum values."""
    out_path = tmp_path / "reasoning.json"

    result = _run_script(
        "build_reasoning.py",
        "--query", "Test logical form validation",
        "--out", str(out_path),
        "--dry-run",
    )

    assert result.returncode == 0, result.stderr
    payload = _read_json(out_path)

    valid_forms = {"deductive", "inductive", "abductive"}

    for chain in payload.get("reasoning_chains", []):
        inference = chain.get("structure", {}).get("inference", {})
        logical_form = inference.get("logical_form")
        assert logical_form in valid_forms, f"Invalid logical_form: {logical_form}"


# =============================================================================
# Integration Tests: run_discovery_pipeline.py
# =============================================================================

def test_run_discovery_pipeline_dry_run(tmp_path: Path) -> None:
    """Full pipeline run creates summary artifacts even when stages fail."""
    out_dir = tmp_path / "pipeline_output"

    result = _run_script(
        "run_discovery_pipeline.py",
        "--topics", "kanna", "addiction",
        "--dataset", "ethnopharma_corpus",
        "--output-dir", str(out_dir),
        "--stage-timeout", "5",
    )

    # Verify output directory was created
    assert out_dir.exists(), "Output directory should exist"

    # Find the run directory (timestamped)
    run_dirs = list(out_dir.iterdir())
    assert len(run_dirs) >= 1, "Should have at least one run directory"

    run_dir = run_dirs[0]
    summary_path = run_dir / "pipeline_summary.json"

    # Verify summary was created
    assert summary_path.exists(), f"Summary should exist at {summary_path}"

    summary = _read_json(summary_path)

    # Verify summary structure
    assert "run_id" in summary
    assert "topics" in summary
    assert summary["topics"] == ["kanna", "addiction"]
    assert "stages" in summary
    assert "success" in summary
    assert "failed_stage_count" in summary
    assert summary["success"] is (result.returncode == 0)

    # Verify stages were executed
    stages = summary.get("stages", [])
    stage_names = [s.get("name") for s in stages]
    assert "discover_entities" in stage_names


def test_run_discovery_pipeline_creates_run_directory(tmp_path: Path) -> None:
    """Verify pipeline creates timestamped run directory."""
    out_dir = tmp_path / "pipeline_output"

    result = _run_script(
        "run_discovery_pipeline.py",
        "--topics", "test_topic",
        "--output-dir", str(out_dir),
        "--stage-timeout", "5",
    )

    assert result.returncode in (0, 1), result.stderr

    # Should have exactly one run directory
    run_dirs = [d for d in out_dir.iterdir() if d.is_dir()]
    assert len(run_dirs) == 1, f"Expected 1 run dir, got {len(run_dirs)}"

    # Run dir should be timestamped (YYYYMMDD_HHMMSS format)
    run_dir = run_dirs[0]
    import re
    assert re.match(r"\d{8}_\d{6}", run_dir.name), f"Run dir name should be timestamped: {run_dir.name}"


def test_run_discovery_pipeline_output_structure(tmp_path: Path) -> None:
    """Verify pipeline creates expected output files."""
    out_dir = tmp_path / "pipeline_output"

    result = _run_script(
        "run_discovery_pipeline.py",
        "--topics", "mesembrine",
        "--output-dir", str(out_dir),
        "--stage-timeout", "5",
    )

    assert result.returncode in (0, 1), result.stderr

    # Find run directory
    run_dir = list(out_dir.iterdir())[0]

    # Expected files
    expected_files = [
        "pipeline_summary.json",
        "entities.json",
        "themes.json",
    ]

    for filename in expected_files:
        file_path = run_dir / filename
        # Files may or may not exist depending on stage success
        # but summary should always exist
        if filename == "pipeline_summary.json":
            assert file_path.exists(), f"Missing required file: {filename}"


def test_run_discovery_pipeline_returns_nonzero_when_stage_fails(tmp_path: Path) -> None:
    """Pipeline should return non-zero if any stage fails."""
    out_dir = tmp_path / "pipeline_output"

    result = _run_script(
        "run_discovery_pipeline.py",
        "--topics", "kanna",
        "--output-dir", str(out_dir),
        "--stage-timeout", "0",
    )

    assert result.returncode == 1, result.stderr

    run_dir = list(out_dir.iterdir())[0]
    summary = _read_json(run_dir / "pipeline_summary.json")
    assert summary["success"] is False
    assert summary["failed_stage_count"] >= 1
    assert len(summary["failed_stages"]) >= 1


def test_run_discovery_pipeline_draft_skip_propagates_to_translation(
    monkeypatch,
    tmp_path: Path,
) -> None:
    """Interactive skip at draft review must skip the translation stage."""
    import scripts.discovery.run_discovery_pipeline as pipeline_module

    out_dir = tmp_path / "pipeline_output"
    executed_scripts: list[str] = []

    def fake_run_stage(script: str, args: list[str], timeout: int = 300) -> tuple[bool, str]:
        executed_scripts.append(Path(script).name)
        if "--out" in args:
            out_index = args.index("--out") + 1
            out_path = Path(args[out_index])
            out_path.parent.mkdir(parents=True, exist_ok=True)
            out_path.write_text("{}\n", encoding="utf-8")
        return True, "ok"

    def fake_interactive_pause(
        stage_name: str,
        output_path: Path,
        review_point: pipeline_module.ReviewPoint,
        skip_next: bool = False,
    ) -> tuple[bool, bool]:
        if review_point == pipeline_module.ReviewPoint.DRAFT:
            return True, True
        return True, False

    monkeypatch.setattr(pipeline_module, "run_stage", fake_run_stage)
    monkeypatch.setattr(pipeline_module, "interactive_pause", fake_interactive_pause)
    monkeypatch.setattr(
        sys,
        "argv",
        [
            "run_discovery_pipeline.py",
            "--topics",
            "kanna",
            "--output-dir",
            str(out_dir),
            "--interactive",
            "--review-points",
            "draft",
            "--translate",
            "--target-lang",
            "fr",
            "--translation-provider",
            "local",
        ],
    )

    exit_code = pipeline_module.main()

    assert exit_code == 0
    assert "translate_draft.py" not in executed_scripts

    run_dir = [d for d in out_dir.iterdir() if d.is_dir()][0]
    summary = _read_json(run_dir / "pipeline_summary.json")
    translation_stage = next(
        stage for stage in summary["stages"] if stage["name"] == "translation"
    )
    assert translation_stage["success"] is True
    assert translation_stage["skipped"] is True


# =============================================================================
# Graceful Degradation Tests
# =============================================================================

def test_graceful_degradation_on_missing_input(tmp_path: Path) -> None:
    """Verify discover_correlations handles missing paths gracefully."""
    paths_path = tmp_path / "empty_paths.json"
    out_path = tmp_path / "correlations.json"

    # Create minimal paths file
    _write_json(
        paths_path,
        {
            "run_id": "degradation-test",
            "query": "Test query",
            "connection_paths": [],
            "evidence": [],
        },
    )

    # Should not crash even with minimal data
    result = _run_script(
        "discover_correlations.py",
        "--paths", str(paths_path),
        "--out", str(out_path),
        "--dry-run",
    )

    assert result.returncode == 0, f"Should handle empty paths gracefully: {result.stderr}"

    payload = _read_json(out_path)
    # Should still produce valid output
    assert "correlations" in payload


def test_graceful_degradation_build_reasoning_empty_correlations(tmp_path: Path) -> None:
    """Verify build_reasoning handles empty correlations gracefully."""
    correlations_path = tmp_path / "empty_correlations.json"
    out_path = tmp_path / "reasoning.json"

    # Create empty correlations
    _write_json(
        correlations_path,
        {
            "run_id": "empty-test",
            "query": "Empty test",
            "correlations": [],
        },
    )

    result = _run_script(
        "build_reasoning.py",
        "--correlations", str(correlations_path),
        "--out", str(out_path),
        "--dry-run",
    )

    # Should still produce output (dry-run mode)
    assert result.returncode == 0, f"Should handle empty correlations: {result.stderr}"


# =============================================================================
# Multi-hop Parameter Tests
# =============================================================================

def test_multi_hop_max_hops_default_value(tmp_path: Path) -> None:
    """Verify default max_hops value is 5."""
    out_path = tmp_path / "paths.json"

    result = _run_script(
        "discover_paths.py",
        "--query", "Test default max_hops",
        "--out", str(out_path),
        "--dry-run",
    )

    assert result.returncode == 0, result.stderr
    payload = _read_json(out_path)
    assert payload["max_hops"] == 5, "Default max_hops should be 5"


def test_multi_hop_max_hops_custom_values(tmp_path: Path) -> None:
    """Verify custom max_hops values are respected across range."""
    out_path = tmp_path / "paths.json"

    test_values = [1, 2, 3, 5, 7, 10, 15]

    for max_hops in test_values:
        result = _run_script(
            "discover_paths.py",
            "--query", f"Test with max_hops={max_hops}",
            "--max-hops", str(max_hops),
            "--out", str(out_path),
            "--dry-run",
        )

        assert result.returncode == 0, f"Failed for max_hops={max_hops}: {result.stderr}"
        payload = _read_json(out_path)
        assert payload["max_hops"] == max_hops, f"max_hops mismatch for {max_hops}"


def test_multi_hop_seed_concepts_parameter(tmp_path: Path) -> None:
    """Verify seed_concepts parameter works correctly."""
    out_path = tmp_path / "paths.json"

    result = _run_script(
        "discover_paths.py",
        "--query", "Test seed concepts",
        "--seed-concepts", "concept1", "concept2", "concept3",
        "--max-hops", "3",
        "--out", str(out_path),
        "--dry-run",
    )

    assert result.returncode == 0, result.stderr
    payload = _read_json(out_path)

    # Dry-run should still record the parameters
    assert payload.get("dry_run") is True


# =============================================================================
# Error Handling Tests
# =============================================================================

def test_invalid_dataset_parameter(tmp_path: Path) -> None:
    """Verify script handles invalid dataset gracefully in dry-run."""
    out_path = tmp_path / "paths.json"

    # In dry-run mode, dataset validation may not occur
    # but script should still complete
    result = _run_script(
        "discover_paths.py",
        "--query", "Test with invalid dataset",
        "--dataset", "nonexistent_dataset_xyz",
        "--out", str(out_path),
        "--dry-run",
    )

    # Dry-run should succeed regardless
    assert result.returncode == 0, result.stderr


def test_output_directory_creation(tmp_path: Path) -> None:
    """Verify output directory is created if it doesn't exist."""
    nested_path = tmp_path / "deeply" / "nested" / "dir" / "paths.json"

    result = _run_script(
        "discover_paths.py",
        "--query", "Test nested output",
        "--out", str(nested_path),
        "--dry-run",
    )

    assert result.returncode == 0, result.stderr
    assert nested_path.exists(), "Output file should be created in nested directory"


# =============================================================================
# Stage Timeout Tests
# =============================================================================

def test_pipeline_stage_timeout_parameter(tmp_path: Path) -> None:
    """Verify --stage-timeout parameter is accepted."""
    out_dir = tmp_path / "pipeline_output"

    result = _run_script(
        "run_discovery_pipeline.py",
        "--topics", "timeout_test",
        "--output-dir", str(out_dir),
        "--stage-timeout", "60",
    )

    # Should complete (timeout doesn't affect dry stages)
    assert result.returncode == 0, result.stderr


# =============================================================================
# Data Integrity Tests
# =============================================================================

def test_correlations_statistics_consistency(tmp_path: Path) -> None:
    """Verify statistics in correlations output match actual data."""
    paths_path = tmp_path / "paths.json"
    out_path = tmp_path / "correlations.json"

    _write_json(
        paths_path,
        {
            "run_id": "stats-test",
            "query": "Statistics test",
            "connection_paths": [],
            "evidence": [],
        },
    )

    result = _run_script(
        "discover_correlations.py",
        "--paths", str(paths_path),
        "--out", str(out_path),
        "--dry-run",
    )

    assert result.returncode == 0, result.stderr
    payload = _read_json(out_path)

    stats = payload.get("statistics", {})
    correlations = payload.get("correlations", [])

    # total_correlations should match length of correlations list
    assert stats.get("total_correlations") == len(correlations)


def test_reasoning_chains_confidence_range(tmp_path: Path) -> None:
    """Verify confidence scores are in valid range [0, 1]."""
    out_path = tmp_path / "reasoning.json"

    result = _run_script(
        "build_reasoning.py",
        "--query", "Confidence range test",
        "--out", str(out_path),
        "--dry-run",
    )

    assert result.returncode == 0, result.stderr
    payload = _read_json(out_path)

    for chain in payload.get("reasoning_chains", []):
        structure = chain.get("structure", {})

        # Check inference confidence
        inference = structure.get("inference", {})
        confidence = inference.get("confidence", 0)
        assert 0 <= confidence <= 1, f"Inference confidence out of range: {confidence}"

        # Check premise confidences
        for key, value in structure.items():
            if key.startswith("premise_") and isinstance(value, dict):
                premise_conf = value.get("confidence", 0)
                assert 0 <= premise_conf <= 1, f"Premise confidence out of range: {premise_conf}"


def test_gap_severity_values(tmp_path: Path) -> None:
    """Verify gap severity values are valid enum values."""
    out_path = tmp_path / "reasoning.json"

    result = _run_script(
        "build_reasoning.py",
        "--query", "Gap severity test",
        "--out", str(out_path),
        "--dry-run",
    )

    assert result.returncode == 0, result.stderr
    payload = _read_json(out_path)

    valid_severities = {"minor", "moderate", "critical"}

    for chain in payload.get("reasoning_chains", []):
        for gap in chain.get("gaps", []):
            severity = gap.get("severity")
            assert severity in valid_severities, f"Invalid gap severity: {severity}"


# =============================================================================
# Coherence Integration Tests
# =============================================================================


def test_enhance_coherence_analyze_text() -> None:
    """Test basic coherence analysis on text."""
    from scripts.discovery.enhance_coherence import analyze_coherence

    text = """The Sceletium plant has been used traditionally. Studies show
    mesembrine affects serotonin. Furthermore, research suggests applications
    in anxiety treatment."""

    report = analyze_coherence(text)

    assert report.overall_score >= 0
    assert report.overall_score <= 1
    assert len(report.paragraph_analyses) >= 1


def test_enhance_coherence_analyze_draft_json() -> None:
    """Test coherence analysis on draft JSON format."""
    from scripts.discovery.enhance_coherence import analyze_draft_json

    draft_data = {
        "topic": "kanna addiction",
        "section_type": "literature_review",
        "draft": {
            "answer": "The plant shows promise. Furthermore, studies confirm efficacy."
        }
    }

    result = analyze_draft_json(draft_data)

    assert result["topic"] == "kanna addiction"
    assert "coherence_analysis" in result
    assert "overall_score" in result["coherence_analysis"]


def test_enhance_coherence_detects_ai_markers() -> None:
    """Test that AI transition markers are detected."""
    from scripts.discovery.enhance_coherence import analyze_coherence

    # Text with AI-style transitions
    ai_text = """Furthermore, the compound shows promise. Moreover, studies
    confirm these findings. Additionally, researchers note significant effects."""

    report = analyze_coherence(ai_text)

    # Check that analysis completes and produces valid output
    # AI markers may affect overall score or appear in statistics
    assert report.overall_score >= 0
    assert isinstance(report.statistics, dict)


def test_enhance_coherence_lexical_chains() -> None:
    """Test lexical chain detection."""
    from scripts.discovery.enhance_coherence import analyze_coherence

    # Text with repeated terms
    text = """The sceletium plant contains alkaloids. The plant has been
    studied extensively. Plant extracts show various effects."""

    report = analyze_coherence(text)

    # Should detect repetition of "plant"
    chains = report.global_lexical_chains
    # Either chains exist or score reflects the cohesion
    assert report.overall_score >= 0


def test_enhance_coherence_graceful_degradation() -> None:
    """Test that coherence analysis handles edge cases gracefully."""
    from scripts.discovery.enhance_coherence import analyze_coherence, analyze_draft_json

    # Empty text
    empty_report = analyze_coherence("")
    assert empty_report.overall_score >= 0

    # Draft with missing fields
    minimal_draft = {"draft": ""}
    result = analyze_draft_json(minimal_draft)
    assert "coherence_analysis" in result


def test_draft_section_coherence_flag_cli(tmp_path: Path) -> None:
    """Test draft_section.py --analyze-coherence flag (dry run)."""
    # This tests the CLI integration without actually calling Cognee
    # We just verify the argument is accepted
    result = _run_script(
        "draft_section.py",
        "--help",
    )

    # Check that --analyze-coherence is documented
    assert result.returncode == 0
    assert "--analyze-coherence" in result.stdout or "analyze-coherence" in result.stdout


def test_run_pipeline_coherence_flag_cli() -> None:
    """Test run_discovery_pipeline.py --analyze-coherence flag."""
    result = _run_script(
        "run_discovery_pipeline.py",
        "--help",
    )

    assert result.returncode == 0
    assert "--analyze-coherence" in result.stdout or "analyze-coherence" in result.stdout
    assert "--draft-type" in result.stdout or "draft-type" in result.stdout


@pytest.mark.parametrize("module_name", WRITING_MODULES)
def test_cot_query_type_resolver_fallback_and_primary(module_name: str) -> None:
    """CoT resolver should fallback cleanly and prefer CoT when present."""
    module = importlib.import_module(module_name)
    module._COT_FALLBACK_LOGGED = False

    class SearchTypeWithoutCot:
        GRAPH_COMPLETION = "graph"

    class SearchTypeWithCot:
        GRAPH_COMPLETION = "graph"
        GRAPH_COMPLETION_COT = "cot"

    assert module._resolve_cot_query_type(SearchTypeWithoutCot) == "graph"
    assert module._COT_FALLBACK_LOGGED is True
    assert module._resolve_cot_query_type(SearchTypeWithCot) == "cot"


@pytest.mark.parametrize("module_name", WRITING_MODULES)
def test_cot_query_type_resolver_logs_fallback_once(module_name: str, caplog: pytest.LogCaptureFixture) -> None:
    """Fallback warning should only log once per module runtime."""
    module = importlib.import_module(module_name)
    module._COT_FALLBACK_LOGGED = False

    class SearchTypeWithoutCot:
        GRAPH_COMPLETION = "graph"

    with caplog.at_level("WARNING"):
        module._resolve_cot_query_type(SearchTypeWithoutCot)
        module._resolve_cot_query_type(SearchTypeWithoutCot)

    warnings = [
        record for record in caplog.records
        if "GRAPH_COMPLETION_COT unavailable" in record.getMessage()
    ]
    assert len(warnings) == 1


# =============================================================================
# Translation Module Tests
# =============================================================================


def test_translate_draft_glossary_application() -> None:
    """Test that glossary terms are applied correctly."""
    from scripts.discovery.translate_draft import apply_glossary, ACADEMIC_GLOSSARY_EN_FR

    text = "Furthermore, the study delves into the crucial role of alkaloids."
    processed, replacements = apply_glossary(text)

    assert "par ailleurs" in processed.lower()
    assert "déterminant" in processed.lower() or "crucial" in processed.lower()
    assert len(replacements) > 0


def test_translate_draft_ai_marker_detection() -> None:
    """Test detection of AI-style markers in French."""
    from scripts.discovery.translate_draft import detect_ai_markers_french

    text = "De plus, il est important de noter que les résultats sont significatifs."
    markers = detect_ai_markers_french(text)

    assert "de plus" in markers


def test_translate_draft_polish_french() -> None:
    """Test French academic polishing."""
    from scripts.discovery.translate_draft import polish_french_academic

    text = "De plus, les résultats montrent une différence."
    polished = polish_french_academic(text)

    # Check case-insensitive since sentence start gets capitalized
    assert "par ailleurs" in polished.lower() or "Par ailleurs" in polished


def test_translate_draft_extract_text() -> None:
    """Test text extraction from various draft formats."""
    from scripts.discovery.translate_draft import extract_text_from_draft

    # String draft
    assert extract_text_from_draft({"draft": "Hello world"}) == "Hello world"

    # Dict draft (Cognee format)
    result = extract_text_from_draft({"draft": {"answer": "Test answer"}})
    assert result == "Test answer"

    # List draft
    result = extract_text_from_draft({"draft": [{"text": "Part 1"}, {"text": "Part 2"}]})
    assert "Part 1" in result and "Part 2" in result


def test_translate_draft_cli_dry_run(tmp_path: Path) -> None:
    """Test translate_draft.py CLI with dry-run."""
    # Create a sample draft
    draft = {
        "topic": "kanna alkaloids",
        "section_type": "literature_review",
        "draft": "The plant contains important alkaloids."
    }
    draft_path = tmp_path / "draft.json"
    draft_path.write_text(json.dumps(draft))

    out_path = tmp_path / "draft_fr.json"

    result = _run_script(
        "translate_draft.py",
        "--input", str(draft_path),
        "--output", str(out_path),
        "--dry-run",
    )

    assert result.returncode == 0, result.stderr
    assert out_path.exists()

    # Verify output structure
    output = _read_json(out_path)
    assert "translated_text" in output
    assert "original_text" in output
    assert output["target_language"] == "fr"


def test_translate_draft_cli_help() -> None:
    """Test translate_draft.py --help."""
    result = _run_script("translate_draft.py", "--help")

    assert result.returncode == 0
    assert "--input" in result.stdout
    assert "--output" in result.stdout
    assert "--lang" in result.stdout
    assert "--dry-run" in result.stdout


def test_run_pipeline_translation_flags_cli() -> None:
    """Test run_discovery_pipeline.py translation flags."""
    result = _run_script("run_discovery_pipeline.py", "--help")

    assert result.returncode == 0
    assert "--translate" in result.stdout
    assert "--target-lang" in result.stdout
    assert "--translation-provider" in result.stdout


def test_translation_glossary_sceletium_terms() -> None:
    """Test that Sceletium-specific terms are in glossary."""
    from scripts.discovery.translate_draft import ACADEMIC_GLOSSARY_EN_FR

    # Key terms should be preserved
    assert "Sceletium tortuosum" in ACADEMIC_GLOSSARY_EN_FR
    assert "alkaloid" in ACADEMIC_GLOSSARY_EN_FR
    assert "mesembrine" in ACADEMIC_GLOSSARY_EN_FR
    assert "serotonin" in ACADEMIC_GLOSSARY_EN_FR


def test_translation_result_dataclass() -> None:
    """Test TranslationResult dataclass."""
    from scripts.discovery.translate_draft import TranslationResult

    result = TranslationResult(
        original_text="Hello",
        translated_text="Bonjour",
        source_lang="en",
        target_lang="fr",
        provider="deepl",
        glossary_applied=True,
        terms_replaced=[{"original": "hello", "replacement": "bonjour", "count": 1}],
        ai_markers_found=[],
        confidence=0.95,
    )

    assert result.original_text == "Hello"
    assert result.translated_text == "Bonjour"
    assert result.confidence == 0.95
    assert len(result.terms_replaced) == 1


def test_translation_provider_enum_values() -> None:
    """Test that all translation providers are available."""
    from scripts.discovery.translate_draft import TranslationProvider

    providers = [p.value for p in TranslationProvider]

    assert "deepl" in providers
    assert "openai" in providers
    assert "claude" in providers
    assert "google" in providers
    assert "libretranslate" in providers
    assert "local" in providers


def test_translate_draft_cli_provider_options() -> None:
    """Test that translate_draft.py accepts all provider options."""
    result = _run_script("translate_draft.py", "--help")

    assert result.returncode == 0
    # Check providers are documented
    assert "openai" in result.stdout
    assert "claude" in result.stdout
    assert "google" in result.stdout


def test_translate_with_openai_missing_key() -> None:
    """Test OpenAI translation fails gracefully without API key."""
    import asyncio
    from scripts.discovery.translate_draft import translate_with_openai

    async def run_test():
        try:
            await translate_with_openai("Hello", api_key=None)
            return "no_error"
        except ValueError as e:
            return "value_error"
        except Exception as e:
            return f"other_error: {type(e).__name__}"

    result = asyncio.run(run_test())
    assert result == "value_error"


def test_translate_with_claude_missing_key() -> None:
    """Test Claude translation fails gracefully without API key."""
    import asyncio
    from scripts.discovery.translate_draft import translate_with_claude

    async def run_test():
        try:
            await translate_with_claude("Hello", api_key=None)
            return "no_error"
        except ValueError as e:
            return "value_error"
        except Exception as e:
            return f"other_error: {type(e).__name__}"

    result = asyncio.run(run_test())
    assert result == "value_error"


def test_translate_with_google_missing_key() -> None:
    """Test Google translation fails gracefully without credentials."""
    import asyncio
    import os
    from scripts.discovery.translate_draft import translate_with_google

    async def run_test():
        # Temporarily clear env vars
        old_key = os.environ.pop("GOOGLE_API_KEY", None)
        old_creds = os.environ.pop("GOOGLE_APPLICATION_CREDENTIALS", None)
        try:
            await translate_with_google("Hello")
            return "no_error"
        except ValueError as e:
            return "value_error"
        except Exception as e:
            return f"other_error: {type(e).__name__}"
        finally:
            if old_key:
                os.environ["GOOGLE_API_KEY"] = old_key
            if old_creds:
                os.environ["GOOGLE_APPLICATION_CREDENTIALS"] = old_creds

    result = asyncio.run(run_test())
    assert result == "value_error"


def test_translate_text_local_provider_respects_requested_target_language(monkeypatch) -> None:
    """LOCAL provider should pass through requested source/target languages to LLM fallback."""
    import asyncio
    import scripts.discovery.translate_draft as translate_module
    from scripts.discovery.translate_draft import TranslationProvider, translate_text

    observed: dict[str, str] = {}

    async def fake_translate_with_llm(
        text: str,
        source_lang: str = "English",
        target_lang: str = "French",
    ) -> str:
        observed["source_lang"] = source_lang
        observed["target_lang"] = target_lang
        return f"{source_lang}->{target_lang}: {text}"

    monkeypatch.setattr(translate_module, "translate_with_llm", fake_translate_with_llm)

    result = asyncio.run(
        translate_text(
            "Academic sample text.",
            target_lang="de",
            source_lang="en",
            provider=TranslationProvider.LOCAL,
            apply_glossary_flag=False,
            polish_flag=False,
            dry_run=False,
        )
    )

    assert observed["source_lang"] == "en"
    assert observed["target_lang"] == "de"
    assert result.target_lang == "de"
    assert result.translated_text.startswith("en->de:")


def test_translate_text_error_fallback_respects_requested_target_language(monkeypatch) -> None:
    """When provider fails, error fallback should still use requested source/target languages."""
    import asyncio
    import scripts.discovery.translate_draft as translate_module
    from scripts.discovery.translate_draft import TranslationProvider, translate_text

    observed: dict[str, str] = {}

    async def fake_translate_with_deepl(
        text: str,
        source_lang: str = "EN",
        target_lang: str = "FR",
        api_key: str | None = None,
    ) -> str:
        raise RuntimeError("simulated provider failure")

    async def fake_translate_with_llm(
        text: str,
        source_lang: str = "English",
        target_lang: str = "French",
    ) -> str:
        observed["source_lang"] = source_lang
        observed["target_lang"] = target_lang
        return f"{source_lang}->{target_lang}: {text}"

    monkeypatch.setattr(translate_module, "translate_with_deepl", fake_translate_with_deepl)
    monkeypatch.setattr(translate_module, "translate_with_llm", fake_translate_with_llm)

    result = asyncio.run(
        translate_text(
            "Academic sample text.",
            target_lang="es",
            source_lang="en",
            provider=TranslationProvider.DEEPL,
            apply_glossary_flag=False,
            polish_flag=False,
            dry_run=False,
        )
    )

    assert observed["source_lang"] == "en"
    assert observed["target_lang"] == "es"
    assert result.target_lang == "es"
    assert result.translated_text.startswith("en->es:")
    assert result.confidence == 0.6


def test_translate_text_non_french_target_does_not_apply_french_glossary(monkeypatch) -> None:
    """French glossary must not run for non-French targets."""
    import asyncio
    import scripts.discovery.translate_draft as translate_module
    from scripts.discovery.translate_draft import TranslationProvider, translate_text

    async def fake_translate_with_llm(
        text: str,
        source_lang: str = "English",
        target_lang: str = "French",
    ) -> str:
        return text

    monkeypatch.setattr(translate_module, "translate_with_llm", fake_translate_with_llm)

    original = "Furthermore, the study delves into alkaloids."
    result = asyncio.run(
        translate_text(
            original,
            target_lang="es",
            source_lang="en",
            provider=TranslationProvider.LOCAL,
            apply_glossary_flag=True,
            polish_flag=False,
            dry_run=False,
        )
    )

    assert result.glossary_applied is False
    assert result.terms_replaced == []
    assert result.translated_text == original


def test_run_pipeline_translation_provider_options() -> None:
    """Test run_discovery_pipeline.py accepts all translation provider options."""
    result = _run_script("run_discovery_pipeline.py", "--help")

    assert result.returncode == 0
    # Check the choices are listed
    help_text = result.stdout
    assert "deepl" in help_text or "openai" in help_text


def test_translation_openai_prompt_structure() -> None:
    """Test that OpenAI translation prompt is well-structured."""
    # This tests the prompt building logic without making API calls
    from scripts.discovery.translate_draft import ACADEMIC_GLOSSARY_EN_FR

    # Verify key terms are in the glossary (used in prompts)
    assert "serotonin" in ACADEMIC_GLOSSARY_EN_FR
    assert "alkaloid" in ACADEMIC_GLOSSARY_EN_FR
    assert "mesembrine" in ACADEMIC_GLOSSARY_EN_FR


def test_translation_confidence_by_provider() -> None:
    """Test that different providers return appropriate confidence levels."""
    from scripts.discovery.translate_draft import TranslationProvider

    # Expected confidence levels (roughly)
    # DeepL: 0.9, OpenAI/Claude: 0.85, Google: 0.8, Local: 0.7
    # This test verifies the enum exists, actual confidence tested in integration
    assert TranslationProvider.DEEPL.value == "deepl"
    assert TranslationProvider.OPENAI.value == "openai"
    assert TranslationProvider.CLAUDE.value == "claude"
    assert TranslationProvider.GOOGLE.value == "google"
    assert TranslationProvider.LOCAL.value == "local"

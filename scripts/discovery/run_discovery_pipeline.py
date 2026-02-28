#!/usr/bin/env python3
"""Run the full discovery and writing pipeline.

Supports interactive/human-in-the-loop mode with pause points for review
between stages.

Usage (non-interactive):
    python run_discovery_pipeline.py --topics "kanna addiction" --dataset ethnopharma_corpus

Usage (interactive):
    python run_discovery_pipeline.py \\
        --topics "kanna addiction" \\
        --interactive \\
        --review-points graph,reasoning
"""

from __future__ import annotations

import argparse
import json
import subprocess
import sys
from datetime import datetime, timezone
from enum import Enum
from pathlib import Path
from typing import Any

EXIT_OK = 0
EXIT_VALIDATION = 1
EXIT_RUNTIME = 2
EXIT_USER_ABORT = 3

REPO_ROOT = Path(__file__).resolve().parents[2]

# Stage identifiers for review points
class ReviewPoint(str, Enum):
    """Available pause points for interactive review."""
    GRAPH = "graph"           # After discover_entities/discover_paths
    CORRELATION = "correlation"  # After discover_themes/synthesize_scope
    REASONING = "reasoning"    # After trace_arguments
    DRAFT = "draft"           # After draft_section
    TRANSLATION = "translation"  # After translate_draft

ALL_REVIEW_POINTS = [rp.value for rp in ReviewPoint]


class UserAction(str, Enum):
    """User actions at interactive pause points."""
    CONTINUE = "c"
    EXPLORE = "e"
    SKIP = "s"
    QUIT = "q"
    EDIT = "d"  # 'd' for edit (to avoid conflict with 'e' for explore)


def run_stage(script: str, args: list[str], timeout: int = 300) -> tuple[bool, str]:
    """Run a pipeline stage as subprocess."""
    cmd = [sys.executable, script] + args
    try:
        result = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout)
        if result.returncode != 0:
            return False, result.stderr or result.stdout
        return True, result.stdout
    except subprocess.TimeoutExpired:
        return False, f"Stage timed out after {timeout}s"


def load_json_file(path: Path) -> dict[str, Any] | None:
    """Load JSON file if it exists."""
    if not path.exists():
        return None
    try:
        with path.open("r", encoding="utf-8") as f:
            return json.load(f)
    except (json.JSONDecodeError, OSError):
        return None


def display_stage_summary(stage_name: str, output_path: Path, data: dict[str, Any] | None) -> None:
    """Display a summary of stage results for interactive review."""
    print(f"\n{'='*60}")
    print(f"  STAGE COMPLETE: {stage_name}")
    print(f"  Output: {output_path}")
    print(f"{'='*60}")

    if data is None:
        print("  [No output data available]")
        return

    # Stage-specific summaries
    if "entities" in stage_name.lower() or "paths" in stage_name.lower():
        concepts = data.get("all_concepts_discovered", data.get("entities", []))
        paths = data.get("connection_paths", [])
        stats = data.get("statistics", {})
        print(f"  Concepts discovered: {len(concepts) if isinstance(concepts, list) else 'N/A'}")
        print(f"  Paths found: {len(paths) if isinstance(paths, list) else stats.get('total_paths', 'N/A')}")
        if concepts and isinstance(concepts, list):
            print(f"  Sample concepts: {', '.join(concepts[:5])}...")

    elif "theme" in stage_name.lower() or "correlation" in stage_name.lower():
        themes = data.get("themes", data.get("correlations", []))
        print(f"  Themes/correlations: {len(themes) if isinstance(themes, list) else 'N/A'}")
        if themes and isinstance(themes, list):
            for i, theme in enumerate(themes[:3]):
                if isinstance(theme, dict):
                    desc = theme.get("description", theme.get("interpretation", str(theme)))[:60]
                    print(f"    {i+1}. {desc}...")

    elif "reasoning" in stage_name.lower() or "trace" in stage_name.lower():
        chains = data.get("reasoning_chains", data.get("argument_chains", []))
        gaps = data.get("gaps", [])
        print(f"  Reasoning chains: {len(chains) if isinstance(chains, list) else 'N/A'}")
        print(f"  Knowledge gaps identified: {len(gaps) if isinstance(gaps, list) else 'N/A'}")
        if chains and isinstance(chains, list):
            for i, chain in enumerate(chains[:2]):
                if isinstance(chain, dict):
                    claim = chain.get("thesis_claim", chain.get("main_claim", ""))[:60]
                    print(f"    Chain {i+1}: {claim}...")

    elif "draft" in stage_name.lower():
        section = data.get("section", {})
        paragraphs = section.get("paragraphs", [])
        word_count = section.get("word_count", data.get("word_count", "N/A"))
        print(f"  Paragraphs: {len(paragraphs)}")
        print(f"  Word count: {word_count}")
        if paragraphs and isinstance(paragraphs, list) and len(paragraphs) > 0:
            first_para = paragraphs[0]
            if isinstance(first_para, dict):
                text = first_para.get("text", str(first_para))[:100]
                print(f"  Preview: {text}...")
            elif isinstance(first_para, str):
                print(f"  Preview: {first_para[:100]}...")

    elif "translat" in stage_name.lower():
        target_lang = data.get("target_language", "?")
        original_words = data.get("original_word_count", "N/A")
        translated_words = data.get("translated_word_count", "N/A")
        confidence = data.get("translation_confidence", 0)
        terms_replaced = data.get("terms_replaced", [])
        ai_markers = data.get("ai_markers_found", [])
        print(f"  Target language: {target_lang}")
        print(f"  Words: {original_words} -> {translated_words}")
        print(f"  Confidence: {confidence:.0%}")
        print(f"  Terms replaced: {len(terms_replaced)}")
        if ai_markers:
            print(f"  AI markers found: {', '.join(ai_markers)}")
        translated_text = data.get("translated_text", "")
        if translated_text:
            print(f"  Preview: {translated_text[:100]}...")

    else:
        # Generic summary
        print(f"  Keys: {list(data.keys())}")

    print()


def explore_details(data: dict[str, Any], path_prefix: str = "") -> None:
    """Allow user to explore stage output in detail."""
    if not data:
        print("No data to explore.")
        return

    print(f"\n--- Exploring {path_prefix or 'root'} ---")
    print(f"Keys: {list(data.keys())}")

    while True:
        try:
            key_input = input("\nEnter key to explore (or 'back' to return): ").strip()
        except (EOFError, KeyboardInterrupt):
            print("\nReturning to main menu.")
            break

        if key_input.lower() in ("back", "b", "q", "quit"):
            break

        if key_input not in data:
            print(f"Key '{key_input}' not found. Available: {list(data.keys())}")
            continue

        value = data[key_input]

        if isinstance(value, dict):
            print(f"\n{key_input} (dict with {len(value)} keys):")
            for k, v in list(value.items())[:10]:
                v_preview = str(v)[:50] if not isinstance(v, (dict, list)) else f"({type(v).__name__})"
                print(f"  {k}: {v_preview}")
            if len(value) > 10:
                print(f"  ... and {len(value) - 10} more keys")
        elif isinstance(value, list):
            print(f"\n{key_input} (list with {len(value)} items):")
            for i, item in enumerate(value[:5]):
                if isinstance(item, dict):
                    print(f"  [{i}] {list(item.keys())[:5]}")
                else:
                    print(f"  [{i}] {str(item)[:60]}")
            if len(value) > 5:
                print(f"  ... and {len(value) - 5} more items")
        else:
            print(f"\n{key_input}: {value}")


def edit_json_file(path: Path) -> bool:
    """Open JSON file in editor for manual editing."""
    import os
    import shutil

    # Find an editor
    editor = os.environ.get("EDITOR") or os.environ.get("VISUAL")

    if not editor:
        # Try common editors
        for candidate in ["nano", "vim", "vi", "code", "subl"]:
            if shutil.which(candidate):
                editor = candidate
                break

    if not editor:
        print("No editor found. Set EDITOR environment variable.")
        print(f"File location: {path}")
        return False

    print(f"Opening {path} in {editor}...")
    try:
        result = subprocess.run([editor, str(path)])
        return result.returncode == 0
    except Exception as e:
        print(f"Failed to open editor: {e}")
        return False


def get_user_action(stage_name: str) -> UserAction:
    """Prompt user for action at pause point."""
    print(f"\n[Interactive] Stage '{stage_name}' complete.")
    print("Actions:")
    print("  [c] Continue to next stage")
    print("  [e] Explore output details")
    print("  [d] Edit output file (opens in $EDITOR)")
    print("  [s] Skip next stage")
    print("  [q] Quit pipeline")

    while True:
        try:
            choice = input("Choose action: ").strip().lower()
        except (EOFError, KeyboardInterrupt):
            print("\nQuitting...")
            return UserAction.QUIT

        if choice in ("c", "continue", ""):
            return UserAction.CONTINUE
        elif choice in ("e", "explore"):
            return UserAction.EXPLORE
        elif choice in ("d", "edit"):
            return UserAction.EDIT
        elif choice in ("s", "skip"):
            return UserAction.SKIP
        elif choice in ("q", "quit", "exit"):
            return UserAction.QUIT
        else:
            print(f"Invalid choice '{choice}'. Use c/e/d/s/q.")


def interactive_pause(
    stage_name: str,
    output_path: Path,
    review_point: ReviewPoint,
    skip_next: bool = False,
) -> tuple[bool, bool]:
    """Handle interactive pause point.

    Returns:
        Tuple of (should_continue, should_skip_next)
    """
    data = load_json_file(output_path)
    display_stage_summary(stage_name, output_path, data)

    if skip_next:
        print("[Auto-skipping this review point due to previous 'skip' command]")
        return True, False

    while True:
        action = get_user_action(stage_name)

        if action == UserAction.CONTINUE:
            return True, False
        elif action == UserAction.EXPLORE:
            if data:
                explore_details(data)
            else:
                print("No data available to explore.")
            # Loop back to get another action
        elif action == UserAction.EDIT:
            if edit_json_file(output_path):
                # Reload data after edit
                data = load_json_file(output_path)
                print("File edited. You can continue or explore the changes.")
            # Loop back to get another action
        elif action == UserAction.SKIP:
            print("Skipping next stage...")
            return True, True
        elif action == UserAction.QUIT:
            return False, False


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Discovery & Writing Pipeline",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Interactive Mode Examples:
  # Pause after graph and reasoning stages
  python run_discovery_pipeline.py --topics "kanna" --interactive --review-points graph,reasoning

  # Pause at all stages
  python run_discovery_pipeline.py --topics "kanna" --interactive --review-points all

  # Non-interactive (default)
  python run_discovery_pipeline.py --topics "kanna"
        """,
    )
    parser.add_argument("--topics", nargs="+", required=True,
                        help="Topics to discover and write about")
    parser.add_argument("--dataset", "-d", default="ethnopharma_corpus",
                        help="Cognee dataset name")
    parser.add_argument("--output-dir", type=Path,
                        default=Path("discovery_output"),
                        help="Output directory for pipeline artifacts")
    parser.add_argument("--stage-timeout", type=int, default=300,
                        help="Timeout in seconds per stage")

    # Interactive mode options
    parser.add_argument("--interactive", "-i", action="store_true",
                        help="Enable interactive/human-in-the-loop mode")
    parser.add_argument("--review-points", type=str, default="",
                        help="Comma-separated stages to pause after: graph,correlation,reasoning,draft (or 'all')")
    parser.add_argument("--edit-mode", action="store_true",
                        help="Automatically open output files for editing at each pause point")

    # Draft enhancement options
    parser.add_argument("--analyze-coherence", action="store_true",
                        help="Run coherence analysis on generated drafts")
    parser.add_argument("--draft-type", type=str, default="literature_review",
                        choices=["literature_review", "introduction", "discussion", "mechanism", "humanized_review"],
                        help="Type of section to draft")

    # Translation options
    parser.add_argument("--translate", action="store_true",
                        help="Enable Stage 5: Translation after drafting")
    parser.add_argument("--target-lang", type=str, default="fr",
                        help="Target language for translation (default: fr)")
    parser.add_argument("--translation-provider", type=str, default="deepl",
                        choices=["deepl", "openai", "claude", "google", "libretranslate", "local"],
                        help="Translation provider: deepl (best), openai, claude, google, libretranslate, local")
    return parser


def parse_review_points(review_str: str) -> set[ReviewPoint]:
    """Parse review points string into set of ReviewPoint enums."""
    if not review_str:
        return set()

    review_str = review_str.lower().strip()

    if review_str == "all":
        return set(ReviewPoint)

    points = set()
    for part in review_str.split(","):
        part = part.strip()
        if part in ALL_REVIEW_POINTS:
            points.add(ReviewPoint(part))

    return points


def _is_stage_failure(stage: dict[str, Any]) -> bool:
    """Return True when a stage result represents a real failure."""
    if stage.get("skipped"):
        return False
    if stage.get("optional"):
        return False
    return not bool(stage.get("success", False))


def main() -> int:
    args = build_parser().parse_args()
    script_dir = Path(__file__).parent
    output_dir = args.output_dir

    # Resolve output directory relative to repo root if not absolute
    if not output_dir.is_absolute():
        output_dir = REPO_ROOT / output_dir

    output_dir.mkdir(parents=True, exist_ok=True)

    run_id = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")
    run_dir = output_dir / run_id
    run_dir.mkdir(parents=True, exist_ok=True)

    # Parse review points for interactive mode
    review_points = parse_review_points(args.review_points) if args.interactive else set()

    # If edit-mode is enabled, implicitly enable interactive
    if args.edit_mode and not args.interactive:
        args.interactive = True
        review_points = set(ReviewPoint)  # All review points for edit mode

    results = {
        "run_id": run_id,
        "started_at": datetime.now(timezone.utc).isoformat(),
        "topics": args.topics,
        "interactive_mode": args.interactive,
        "review_points": [rp.value for rp in review_points] if review_points else [],
        "stages": [],
    }

    # Track skip state for interactive mode
    skip_next_stage = False

    # Stage 1: Discover Entities/Paths (Graph Exploration)
    print("\n=== Stage 1: Entity Discovery ===")
    entities_out = run_dir / "entities.json"

    if skip_next_stage:
        print("  [SKIPPED] Per user request")
        results["stages"].append({"name": "discover_entities", "success": True, "skipped": True})
        skip_next_stage = False
    else:
        success, output = run_stage(
            str(script_dir / "discover_entities.py"),
            [
                "--query", f"Relationships between: {', '.join(args.topics)}",
                "--dataset", args.dataset,
                "--out", str(entities_out),
            ],
            timeout=args.stage_timeout,
        )
        results["stages"].append({"name": "discover_entities", "success": success})
        if success:
            print(f"  -> {entities_out}")
        else:
            print(f"  [FAILED] {output}")

    # Interactive pause after graph stage
    if args.interactive and ReviewPoint.GRAPH in review_points:
        should_continue, skip_next = interactive_pause(
            "Entity Discovery",
            entities_out,
            ReviewPoint.GRAPH,
            skip_next_stage,
        )
        skip_next_stage = skip_next
        if not should_continue:
            results["user_aborted"] = True
            results["completed_at"] = datetime.now(timezone.utc).isoformat()
            (run_dir / "pipeline_summary.json").write_text(json.dumps(results, indent=2) + "\n")
            print(f"\nPipeline aborted by user -> {run_dir}")
            return EXIT_USER_ABORT

        # If edit mode, open the file for editing
        if args.edit_mode:
            edit_json_file(entities_out)

    # Stage 2: Discover Themes (Correlation Discovery)
    print("\n=== Stage 2: Theme Discovery ===")
    themes_out = run_dir / "themes.json"

    if skip_next_stage:
        print("  [SKIPPED] Per user request")
        results["stages"].append({"name": "discover_themes", "success": True, "skipped": True})
        skip_next_stage = False
    else:
        success, output = run_stage(
            str(script_dir / "discover_themes.py"),
            [
                "--entities", *args.topics,
                "--dataset", args.dataset,
                "--out", str(themes_out),
            ],
            timeout=args.stage_timeout,
        )
        results["stages"].append({"name": "discover_themes", "success": success})
        if success:
            print(f"  -> {themes_out}")
        else:
            print(f"  [FAILED] {output}")

    # Interactive pause after correlation stage
    if args.interactive and ReviewPoint.CORRELATION in review_points:
        should_continue, skip_next = interactive_pause(
            "Theme Discovery",
            themes_out,
            ReviewPoint.CORRELATION,
            skip_next_stage,
        )
        skip_next_stage = skip_next
        if not should_continue:
            results["user_aborted"] = True
            results["completed_at"] = datetime.now(timezone.utc).isoformat()
            (run_dir / "pipeline_summary.json").write_text(json.dumps(results, indent=2) + "\n")
            print(f"\nPipeline aborted by user -> {run_dir}")
            return EXIT_USER_ABORT

        if args.edit_mode:
            edit_json_file(themes_out)

    # Stage 3: Trace Arguments (Reasoning Chain Construction) - Optional
    print("\n=== Stage 3: Argument Tracing ===")
    reasoning_out = run_dir / "reasoning.json"

    # Check if trace_arguments.py exists
    trace_script = script_dir / "trace_arguments.py"
    if trace_script.exists():
        if skip_next_stage:
            print("  [SKIPPED] Per user request")
            results["stages"].append({"name": "trace_arguments", "success": True, "skipped": True, "optional": True})
            skip_next_stage = False
        else:
            # Build thesis claim from topics
            thesis_claim = f"Relationship between {' and '.join(args.topics)}"
            success, output = run_stage(
                str(trace_script),
                [
                    "chain",
                    "--thesis", thesis_claim,
                    "--dataset", args.dataset,
                    "--out", str(reasoning_out),
                ],
                timeout=args.stage_timeout,
            )
            results["stages"].append({"name": "trace_arguments", "success": success, "optional": True})
            if success:
                print(f"  -> {reasoning_out}")
            else:
                print(f"  [FAILED] {output}")
    else:
        print("  [SKIPPED] trace_arguments.py not available")
        results["stages"].append(
            {
                "name": "trace_arguments",
                "success": True,
                "skipped": True,
                "reason": "script_not_found",
                "optional": True,
            }
        )

    # Interactive pause after reasoning stage
    if args.interactive and ReviewPoint.REASONING in review_points:
        should_continue, skip_next = interactive_pause(
            "Argument Tracing",
            reasoning_out,
            ReviewPoint.REASONING,
            skip_next_stage,
        )
        skip_next_stage = skip_next
        if not should_continue:
            results["user_aborted"] = True
            results["completed_at"] = datetime.now(timezone.utc).isoformat()
            (run_dir / "pipeline_summary.json").write_text(json.dumps(results, indent=2) + "\n")
            print(f"\nPipeline aborted by user -> {run_dir}")
            return EXIT_USER_ABORT

        if args.edit_mode:
            if reasoning_out.exists():
                edit_json_file(reasoning_out)

    # Stage 4: Draft Sections
    print("\n=== Stage 4: Section Drafting ===")
    draft_outputs: list[Path] = []

    if skip_next_stage:
        print("  [SKIPPED] Per user request")
        results["stages"].append({"name": "draft_sections", "success": True, "skipped": True})
        skip_next_stage = False
    else:
        for topic in args.topics:
            draft_out = run_dir / f"draft_{topic.replace(' ', '_')}.json"
            draft_outputs.append(draft_out)

            # Build draft command with optional coherence analysis
            draft_cmd = [
                "--topic", topic,
                "--type", args.draft_type,
                "--dataset", args.dataset,
                "--out", str(draft_out),
            ]
            if args.analyze_coherence:
                draft_cmd.append("--analyze-coherence")

            success, output = run_stage(
                str(script_dir / "draft_section.py"),
                draft_cmd,
                timeout=args.stage_timeout,
            )
            results["stages"].append({"name": f"draft_{topic}", "success": success})
            if success:
                print(f"  -> {draft_out}")
                # Print coherence summary if available
                if args.analyze_coherence and "Coherence score:" in output:
                    print(f"     {output.split('Coherence score:')[-1].strip()}")
            else:
                print(f"  [FAILED] {output}")

    # Interactive pause after draft stage
    if args.interactive and ReviewPoint.DRAFT in review_points:
        # Use first draft output for review
        first_draft = draft_outputs[0] if draft_outputs else run_dir / "draft_summary.json"
        should_continue, skip_next = interactive_pause(
            "Section Drafting",
            first_draft,
            ReviewPoint.DRAFT,
            skip_next_stage,
        )
        skip_next_stage = skip_next
        if not should_continue:
            results["user_aborted"] = True
            results["completed_at"] = datetime.now(timezone.utc).isoformat()
            (run_dir / "pipeline_summary.json").write_text(json.dumps(results, indent=2) + "\n")
            print(f"\nPipeline aborted by user -> {run_dir}")
            return EXIT_USER_ABORT

        if args.edit_mode:
            for draft_path in draft_outputs:
                if draft_path.exists():
                    edit_json_file(draft_path)

    # Stage 5: Translation (Optional)
    translation_outputs: list[Path] = []

    if args.translate and draft_outputs:
        print(f"\n=== Stage 5: Translation ({args.target_lang}) ===")

        if skip_next_stage:
            print("  [SKIPPED] Per user request")
            results["stages"].append({"name": "translation", "success": True, "skipped": True})
            skip_next_stage = False
        else:
            for draft_path in draft_outputs:
                if not draft_path.exists():
                    continue

                # Generate translation output path
                trans_out = run_dir / f"translated_{draft_path.stem}_{args.target_lang}.json"
                translation_outputs.append(trans_out)

                # Build translation command
                trans_cmd = [
                    "--input", str(draft_path),
                    "--output", str(trans_out),
                    "--lang", args.target_lang,
                    "--provider", args.translation_provider,
                ]

                success, output = run_stage(
                    str(script_dir / "translate_draft.py"),
                    trans_cmd,
                    timeout=args.stage_timeout,
                )
                results["stages"].append({
                    "name": f"translate_{draft_path.stem}",
                    "success": success,
                    "target_lang": args.target_lang,
                })
                if success:
                    print(f"  -> {trans_out}")
                    # Print summary line
                    if "Confidence:" in output:
                        print(f"     {output.split('Confidence:')[-1].strip()}")
                else:
                    print(f"  [FAILED] {output}")

        # Interactive pause after translation stage
        if args.interactive and ReviewPoint.TRANSLATION in review_points:
            first_trans = translation_outputs[0] if translation_outputs else run_dir / "translation_summary.json"
            should_continue, _ = interactive_pause(
                "Translation",
                first_trans,
                ReviewPoint.TRANSLATION,
                skip_next_stage,
            )
            if not should_continue:
                results["user_aborted"] = True
                results["completed_at"] = datetime.now(timezone.utc).isoformat()
                (run_dir / "pipeline_summary.json").write_text(json.dumps(results, indent=2) + "\n")
                print(f"\nPipeline aborted by user -> {run_dir}")
                return EXIT_USER_ABORT

            if args.edit_mode:
                for trans_path in translation_outputs:
                    if trans_path.exists():
                        edit_json_file(trans_path)

    failed_stages = [
        str(stage.get("name") or "unknown")
        for stage in results["stages"]
        if isinstance(stage, dict) and _is_stage_failure(stage)
    ]
    results["failed_stages"] = failed_stages
    results["failed_stage_count"] = len(failed_stages)
    results["success"] = len(failed_stages) == 0

    # Write summary
    results["completed_at"] = datetime.now(timezone.utc).isoformat()
    summary_path = run_dir / "pipeline_summary.json"
    summary_path.write_text(json.dumps(results, indent=2) + "\n")

    if results["success"]:
        print(f"\nPipeline complete -> {run_dir}")
    else:
        print(f"\nPipeline completed with failures -> {run_dir}")
        print(f"  Failed stages: {', '.join(failed_stages)}")
    print(f"  Summary: {summary_path}")
    return EXIT_OK if results["success"] else EXIT_VALIDATION


if __name__ == "__main__":
    exit(main())

#!/usr/bin/env python3
"""Ingest a thesis input file into Cognee and run a verification query."""

from __future__ import annotations

import argparse
import asyncio
from datetime import datetime, timezone
import json
import os
from pathlib import Path
from time import perf_counter
from typing import Any

from dotenv import load_dotenv

DEFAULT_INPUT = Path("academic_pipeline/thesis_input/gabarit_these_sceletium_tortuosum_v2.txt")
DEFAULT_OUTPUT = Path("academic_pipeline/latest/thesis_ingestion_report.json")
DEFAULT_DATASET = "thesis_plan_v2"
DEFAULT_QUERY = "Quel est le sujet principal de cette these ?"
DEFAULT_TOP_K = 5


def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


def write_json(path: Path, payload: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8") as handle:
        json.dump(payload, handle, ensure_ascii=False, indent=2)
        handle.write("\n")


def _safe_preview(value: Any, *, max_chars: int = 400) -> str:
    text = str(value).strip()
    if len(text) <= max_chars:
        return text
    return f"{text[:max_chars]}..."


async def _delete_dataset_if_exists(cognee_module: Any, dataset_name: str) -> bool:
    datasets_api = getattr(cognee_module, "datasets", None)
    if datasets_api is None:
        return False

    list_datasets = getattr(datasets_api, "list_datasets", None)
    delete_dataset = getattr(datasets_api, "delete_dataset", None)
    if list_datasets is None or delete_dataset is None:
        return False

    for dataset in await list_datasets():
        if getattr(dataset, "name", None) == dataset_name:
            await delete_dataset(getattr(dataset, "id", dataset_name))
            return True
    return False


async def _run_live(
    *,
    input_path: Path,
    dataset: str,
    query: str,
    top_k: int,
    reset_dataset: bool,
) -> dict[str, Any]:
    import cognee
    from cognee.api.v1.search import SearchType

    report: dict[str, Any] = {
        "ran_at": utc_now(),
        "input_path": str(input_path),
        "dataset": dataset,
        "query": query,
        "top_k": top_k,
        "reset_dataset": reset_dataset,
    }

    if reset_dataset:
        report["dataset_deleted_before_ingest"] = await _delete_dataset_if_exists(
            cognee, dataset
        )

    add_start = perf_counter()
    await cognee.add(str(input_path), dataset_name=dataset)
    report["add_seconds"] = round(perf_counter() - add_start, 3)

    cognify_start = perf_counter()
    await cognee.cognify(datasets=[dataset])
    report["cognify_seconds"] = round(perf_counter() - cognify_start, 3)

    search_start = perf_counter()
    results = await cognee.search(
        query_text=query,
        query_type=SearchType.CHUNKS,
        top_k=top_k,
    )
    report["search_seconds"] = round(perf_counter() - search_start, 3)
    report["result_count"] = len(results) if isinstance(results, list) else 0
    report["first_result_preview"] = (
        _safe_preview(results[0]) if isinstance(results, list) and results else ""
    )
    return report


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Ingest thesis input file to Cognee and verify retrieval."
    )
    parser.add_argument(
        "--input",
        type=Path,
        default=DEFAULT_INPUT,
        help="Path to thesis input (.txt/.md/.docx) to ingest",
    )
    parser.add_argument(
        "--dataset",
        default=DEFAULT_DATASET,
        help="Target Cognee dataset",
    )
    parser.add_argument(
        "--query",
        default=DEFAULT_QUERY,
        help="Validation query after cognify",
    )
    parser.add_argument(
        "--top-k",
        type=int,
        default=DEFAULT_TOP_K,
        help="Top-k for validation search",
    )
    parser.add_argument(
        "--out",
        type=Path,
        default=DEFAULT_OUTPUT,
        help="Output JSON report",
    )
    parser.add_argument(
        "--reset-dataset",
        action="store_true",
        help="Delete target dataset before ingest",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Show planned actions without changing Cognee state",
    )
    return parser


def main() -> int:
    load_dotenv()
    # Keep this workflow compatible with single-user local setups.
    os.environ.setdefault("ENABLE_BACKEND_ACCESS_CONTROL", "false")

    args = build_parser().parse_args()
    input_path = args.input.resolve()
    out_path = args.out.resolve()

    if not input_path.exists():
        print(f"✗ Input file not found: {input_path}")
        return 1
    if args.top_k < 1:
        print("✗ --top-k must be >= 1")
        return 1

    if args.dry_run:
        payload = {
            "ran_at": utc_now(),
            "dry_run": True,
            "input_path": str(input_path),
            "dataset": args.dataset,
            "query": args.query,
            "top_k": args.top_k,
            "reset_dataset": bool(args.reset_dataset),
        }
        write_json(out_path, payload)
        print(f"✓ Dry-run report written: {out_path}")
        return 0

    try:
        payload = asyncio.run(
            _run_live(
                input_path=input_path,
                dataset=args.dataset,
                query=args.query,
                top_k=args.top_k,
                reset_dataset=bool(args.reset_dataset),
            )
        )
        payload["dry_run"] = False
        write_json(out_path, payload)
    except Exception as exc:
        error_payload = {
            "ran_at": utc_now(),
            "dry_run": False,
            "status": "failed",
            "input_path": str(input_path),
            "dataset": args.dataset,
            "query": args.query,
            "top_k": args.top_k,
            "reset_dataset": bool(args.reset_dataset),
            "error": str(exc),
        }
        write_json(out_path, error_payload)
        print(f"✗ Ingestion failed: {exc}")
        print(f"  Report: {out_path}")
        return 2

    print("✓ Thesis input ingested and validated")
    print(f"  Dataset: {args.dataset}")
    print(f"  Results: {payload.get('result_count', 0)}")
    print(f"  Report: {out_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

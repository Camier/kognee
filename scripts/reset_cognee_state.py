#!/usr/bin/env python3
"""Reset Cognee state used by local ingestion and tests."""

import argparse
import asyncio
import os
from typing import Any

from dotenv import load_dotenv

load_dotenv()


def _to_bool(value: str | None) -> bool:
    return (value or "").lower() in {"1", "true", "yes", "y", "on"}


def _get_dataset_api(cognee_module: Any):
    return getattr(cognee_module, "datasets", None)


async def _delete_dataset(cognee_module: Any, dataset_name: str) -> bool:
    datasets_api = _get_dataset_api(cognee_module)
    if datasets_api is None:
        raise RuntimeError("Dataset API unavailable")

    list_datasets = getattr(datasets_api, "list_datasets", None)
    delete_dataset = getattr(datasets_api, "delete_dataset", None)
    if list_datasets is None or delete_dataset is None:
        raise RuntimeError("Dataset API missing required operations")

    for dataset in await list_datasets():
        if getattr(dataset, "name", None) == dataset_name:
            target_id = getattr(dataset, "id", dataset_name)
            await delete_dataset(target_id)
            print(f"  - Deleted dataset '{dataset_name}'")
            return True

    print(f"  - Dataset '{dataset_name}' not found")
    return False


async def _reset_state() -> None:
    import cognee

    print("  - Pruning data")
    await cognee.prune.prune_data()
    print("  - Pruning system state")
    await cognee.prune.prune_system(graph=True, vector=True, metadata=True, cache=True)


async def run_reset(
    dataset_name: str | None = None, *, skip_system_prune: bool
) -> None:
    import cognee

    print("Loading Cognee...")
    if not _to_bool(os.environ.get("ENABLE_BACKEND_ACCESS_CONTROL")):
        print("  - Access control disabled in environment")

    if dataset_name:
        await _delete_dataset(cognee, dataset_name)

    if skip_system_prune:
        print("✓ Dataset cleanup done; system prune skipped")
        return

    await _reset_state()
    print("✓ Cognee reset complete")


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Reset Cognee graph, vector, and metadata state"
    )
    parser.add_argument(
        "--dataset",
        help="Optional dataset name to delete before global reset",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Show planned operations without calling Cognee",
    )
    parser.add_argument(
        "--skip-system-prune",
        action="store_true",
        help="Only delete the named dataset and skip graph/vector/system prune",
    )
    return parser


def main() -> None:
    parser = _build_parser()
    args = parser.parse_args()

    if args.dry_run:
        print("[DRY-RUN] Planned operations:")
        if args.dataset:
            print(f"  - Delete dataset: {args.dataset}")
        if args.skip_system_prune:
            if not args.dataset:
                print("  - No-op: --skip-system-prune is set without --dataset")
        else:
            print("  - prune_data()")
            print(
                "  - prune_system(graph=True, vector=True, metadata=True, cache=True)"
            )
        return

    if args.skip_system_prune and not args.dataset:
        print("✗ --skip-system-prune requires --dataset")
        raise SystemExit(1)

    try:
        asyncio.run(
            run_reset(
                dataset_name=args.dataset, skip_system_prune=args.skip_system_prune
            )
        )
    except Exception as exc:
        print(f"✗ Reset failed: {exc}")
        raise


if __name__ == "__main__":
    main()

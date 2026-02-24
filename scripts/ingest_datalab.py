#!/usr/bin/env python3
"""Datalab → Cognee Ingestion Pipeline for TEZ Ethnopharmacology Corpus.

This script ingests the 129 pre-extracted PDFs from datalab_extraction/
into Cognee's knowledge graph (Neo4j) and vector store (PostgreSQL/pgvector).

Requirements:
    - mamba activate cognee-tez
    - Neo4j running on localhost:7687
    - PostgreSQL with pgvector on localhost:5432
    - LiteLLM proxy on localhost:4000

Usage:
    python scripts/ingest_datalab.py              # Full ingestion
    python scripts/ingest_datalab.py 5            # Test with 5 documents
    python scripts/ingest_datalab.py --dry-run    # Preview without changes
"""

import asyncio
import argparse
import json
import os
import sys
from datetime import datetime
from pathlib import Path
from typing import Any

from dotenv import load_dotenv

load_dotenv()

EXTRACTION_DIR = Path(
    "/LAB/@thesis/tez/experimental/cognee-experiments/datalab_extraction"
)
DATASET_NAME = "ethnopharma_corpus"


class DataLabIngestionPipeline:
    """Pipeline for ingesting datalab-extracted PDFs into Cognee."""

    def __init__(self, dry_run: bool = False):
        self.dry_run = dry_run
        self.stats = {"processed": 0, "failed": 0, "skipped": 0, "errors": []}
        self.cognee = None

    async def _prune_dataset(self) -> None:
        if self.cognee is None:
            raise RuntimeError("Cognee is not initialized")

        datasets_api = getattr(self.cognee, "datasets", None)
        if datasets_api is None:
            return

        list_datasets = getattr(datasets_api, "list_datasets", None)
        delete_dataset = getattr(datasets_api, "delete_dataset", None)

        if list_datasets is None or delete_dataset is None:
            return

        print(f"  - Checking existing dataset '{DATASET_NAME}'...")
        for dataset in await list_datasets():
            if getattr(dataset, "name", None) == DATASET_NAME:
                print(f"  - Deleting existing dataset: {DATASET_NAME}")
                target_id = getattr(dataset, "id", DATASET_NAME)
                await delete_dataset(target_id)
                break

    def _init_cognee(self):
        """Initialize Cognee - configuration is handled via environment variables."""
        import cognee

        return cognee

    def extract_metadata(self, paper_dir: Path) -> dict[str, Any]:
        """Extract metadata from extraction.json."""
        meta_path = paper_dir / "extracted" / "extraction.json"
        metadata = {
            "source_folder": paper_dir.name,
            "ingested_at": datetime.now().isoformat(),
        }

        if meta_path.exists():
            try:
                with open(meta_path) as f:
                    extraction = json.load(f)
                    metadata.update(
                        {
                            "title": extraction.get("title", ""),
                            "authors": extraction.get("authors", []),
                            "year": str(extraction.get("publication_year", "")),
                            "doi": extraction.get("doi", ""),
                            "venue": extraction.get("venue", ""),
                        }
                    )
            except (json.JSONDecodeError, KeyError, IOError) as e:
                metadata["metadata_error"] = str(e)

        return metadata

    async def ingest_document(self, doc_path: Path) -> bool:
        """Ingest a single document."""
        paper_dir = doc_path.parent.parent
        metadata = self.extract_metadata(paper_dir)
        title = metadata.get("title", paper_dir.name)

        if self.dry_run:
            print(f"  [DRY-RUN] Would ingest: {title[:60]}...")
            self.stats["processed"] += 1
            return True

        try:
            if self.cognee is None:
                raise RuntimeError("Cognee is not initialized")
            await self.cognee.add(str(doc_path), dataset_name=DATASET_NAME)
            self.stats["processed"] += 1
            print(f"  ✓ {title[:70]}...")
            return True

        except (ConnectionError, TimeoutError, OSError) as e:
            self.stats["failed"] += 1
            self.stats["errors"].append(
                {"file": str(doc_path), "title": title, "error": str(e)}
            )
            print(f"  ✗ Failed: {paper_dir.name}")
            return False

    async def run(self, limit: int | None = None):
        """Run full ingestion pipeline."""
        print("=" * 70)
        print("DATALAB → COGNEE INGESTION PIPELINE")
        print("=" * 70)
        print(f"Source: {EXTRACTION_DIR}")
        print(f"Mode: {'DRY-RUN (no changes)' if self.dry_run else 'LIVE'}")
        print()

        # Initialize Cognee
        if not self.dry_run:
            print("Initializing Cognee...")
            self.cognee = self._init_cognee()

            try:
                await self._prune_dataset()
            except Exception as exc:
                print(f"  - Could not prune dataset '{DATASET_NAME}': {exc}")

            # Clean slate - reset data AND system state
            print("  - Pruning data...")
            await self.cognee.prune.prune_data()
            print("  - Pruning system...")
            await self.cognee.prune.prune_system(metadata=True)
            print("✓ Cognee initialized")
            print()

        # Find all documents
        doc_files = sorted(EXTRACTION_DIR.glob("*/render/document.md"))
        if not doc_files:
            print(f"✗ No documents found in {EXTRACTION_DIR}")
            print("  Expected structure: */render/document.md")
            return False

        if limit:
            doc_files = doc_files[:limit]
            print(f"Limited to first {limit} documents")

        print(f"Found {len(doc_files)} documents to process")
        print()

        # Phase 1: Add documents
        print("Phase 1/2: Adding documents to Cognee...")
        print("-" * 70)
        for i, doc_path in enumerate(doc_files, 1):
            print(f"[{i:3d}/{len(doc_files)}] ", end="")
            await self.ingest_document(doc_path)

        print()
        print("-" * 70)
        print(f"Added: {self.stats['processed']}, Failed: {self.stats['failed']}")

        if self.stats["processed"] == 0:
            print("✗ No documents to process. Aborting.")
            return False

        # Phase 2: Cognify (build knowledge graph)
        if not self.dry_run:
            print()
            print("Phase 2/2: Building knowledge graph with cognify...")
            print("-" * 70)
            print("This may take several minutes per document...")
            try:
                if self.cognee is None:
                    raise RuntimeError("Cognee is not initialized")
                await self.cognee.cognify(datasets=[DATASET_NAME])
                print("✓ Knowledge graph built successfully")
            except (ConnectionError, TimeoutError, RuntimeError) as e:
                print(f"✗ Cognify failed: {e}")
                import traceback

                traceback.print_exc()
                return False

        # Summary
        print()
        print("=" * 70)
        print("INGESTION COMPLETE")
        print("=" * 70)
        print(f"Total documents: {len(doc_files)}")
        print(f"Successfully added: {self.stats['processed']}")
        print(f"Failed: {self.stats['failed']}")

        if self.stats["errors"]:
            print()
            print("Errors:")
            for error in self.stats["errors"][:5]:
                print(f"  - {error['title'][:50]}: {error['error'][:80]}")

        return self.stats["failed"] == 0


def main():
    parser = argparse.ArgumentParser(
        description="Ingest datalab-extracted PDFs into Cognee",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  %(prog)s                    # Full ingestion of all 129 documents
  %(prog)s 5                  # Test with first 5 documents
  %(prog)s --dry-run          # Preview without making changes
  %(prog)s 10 --dry-run       # Preview first 10 documents
        """,
    )
    parser.add_argument(
        "limit",
        nargs="?",
        type=int,
        default=None,
        help="Limit to first N documents (for testing)",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Preview what would be ingested without making changes",
    )

    args = parser.parse_args()

    llm_endpoint = os.getenv("LLM_ENDPOINT", "")
    llm_api_key = os.getenv("LLM_API_KEY", "")
    if ":4000" in llm_endpoint:
        if not llm_api_key:
            print("✗ LLM_API_KEY is required for LiteLLM endpoint :4000")
            print("  Set a LiteLLM virtual key (starts with 'sk-') in .env")
            sys.exit(1)
        if not llm_api_key.startswith("sk-"):
            print("✗ LLM_API_KEY must be a LiteLLM virtual key for endpoint :4000")
            print("  Expected key format: sk-...")
            sys.exit(1)

    # Verify environment
    try:
        import cognee

        print(f"✓ Cognee version: {cognee.__version__}")
    except ImportError:
        print("✗ Cognee not found!")
        print("  Did you activate the mamba environment?")
        print("  Run: mamba activate cognee-tez")
        sys.exit(1)

    # Run pipeline
    pipeline = DataLabIngestionPipeline(dry_run=args.dry_run)
    success = asyncio.run(pipeline.run(limit=args.limit))
    sys.exit(0 if success else 1)


if __name__ == "__main__":
    main()

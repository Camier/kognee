#!/usr/bin/env python3
"""Basic Cognee example - add text and search.

Usage:
    mamba activate cognee-tez
    python examples/01_basic_ingestion.py
"""

import asyncio
import cognee


async def main():
    """Run basic Cognee example."""
    print("Cognee Basic Example")
    print("=" * 60)

    # 1. Clean slate (optional)
    print("\n1. Cleaning previous data...")
    await cognee.prune.prune_data()
    print("   ✓ Done")

    # 2. Add some text
    print("\n2. Adding text...")
    text = """
    Sceletium tortuosum, commonly known as kanna or kougoed, is a succulent 
    plant native to South Africa. It has been used traditionally by Khoisan 
    peoples for centuries as a mood enhancer and stress reliever.
    
    The plant contains several alkaloids, including mesembrine, which acts 
    as a serotonin reuptake inhibitor (SRI) and phosphodiesterase 4 (PDE4) 
    inhibitor. These mechanisms are similar to those of some pharmaceutical 
    antidepressants.
    
    Traditional preparation involves fermenting the plant material, which 
    is believed to increase the concentration of active alkaloids. Modern 
    preparations include standardized extracts for pharmaceutical use.
    """

    await cognee.add(text, dataset_name="example_kanna")
    print("   ✓ Text added")

    # 3. Cognify (process into knowledge graph)
    print("\n3. Cognifying (building knowledge graph)...")
    print("   This extracts entities and builds the graph...")
    await cognee.cognify(datasets=["example_kanna"])
    print("   ✓ Cognify complete")

    # 4. Search
    print("\n4. Searching...")
    from cognee.api.v1.search import SearchType

    # Semantic search
    print("\n   Semantic search: 'What is mesembrine?'")
    results = await cognee.search(
        query_text="What is mesembrine?", query_type=SearchType.CHUNKS, top_k=3
    )
    for i, result in enumerate(results, 1):
        print(f"\n   Result {i}:")
        print(f"   {result.text[:200]}...")

    # Graph search
    print("\n   Graph search: 'Which plants contain mesembrine?'")
    results = await cognee.search(
        query_text="Which plants contain mesembrine?",
        query_type=SearchType.GRAPH_COMPLETION,
        top_k=3,
    )
    print(f"   Found {len(results)} graph results")

    print("\n" + "=" * 60)
    print("Example complete!")
    print()
    print("You can now:")
    print("  - Explore the graph: http://localhost:7474 (Neo4j Browser)")
    print("  - Try your own searches with cognee.search()")
    print("  - Ingest the full corpus: python scripts/ingest_datalab.py")


if __name__ == "__main__":
    asyncio.run(main())

#!/usr/bin/env python3
"""Quick verification script for Cognee setup.

Checks:
    1. Mamba environment is activated
    2. Cognee and dependencies are importable
    3. Neo4j connection works
    4. PostgreSQL/pgvector connection works
    5. LiteLLM proxy is accessible
    6. Can perform basic add/cognify/search operations

Usage:
    mamba activate cognee-tez
    python scripts/verify_setup.py
"""

import asyncio
import os
import sys
from pathlib import Path

try:
    from dotenv import load_dotenv

    load_dotenv()
except ImportError:
    pass


def check_environment():
    """Check Python environment."""
    print("=" * 60)
    print("1. Environment Check")
    print("=" * 60)

    print(f"Python: {sys.version}")
    print(f"Executable: {sys.executable}")

    executable = sys.executable.lower()

    if "cognee-tez" in executable or "conda" in executable:
        print("✓ Running in mamba/conda environment")
        return True

    if "/mise/" in executable:
        print("✓ Running in mise-managed Python environment")
        return True

    print("⚠ WARNING: Running outside mamba/conda/mise managed environment")
    print("   Expected: .../envs/cognee-tez/bin/python or mise-managed python")
    print("   Activate with: mamba activate cognee-tez")
    return True


def check_imports():
    """Check all required imports."""
    print()
    print("=" * 60)
    print("2. Dependency Check")
    print("=" * 60)

    imports = [
        ("cognee", "Cognee RAG framework"),
        ("psycopg2", "PostgreSQL adapter"),
        ("neo4j", "Neo4j driver"),
        ("pgvector", "pgvector Python bindings"),
        ("dotenv", "python-dotenv"),
    ]

    all_ok = True
    for module, description in imports:
        try:
            __import__(module)
            print(f"✓ {description}")
        except ImportError as e:
            print(f"✗ {description}: {e}")
            all_ok = False

    if all_ok:
        import cognee

        print(f"  Cognee version: {cognee.__version__}")

    return all_ok


async def check_neo4j():
    """Check Neo4j connection."""
    print()
    print("=" * 60)
    print("3. Neo4j Connection Check")
    print("=" * 60)

    try:
        from neo4j import GraphDatabase

        uri = os.getenv("GRAPH_DATABASE_URL", "bolt://localhost:7687")
        user = os.getenv("GRAPH_DATABASE_USERNAME", "neo4j")
        password = os.getenv("GRAPH_DATABASE_PASSWORD", "")

        print(f"Connecting to: {uri}")

        driver = GraphDatabase.driver(uri, auth=(user, password))

        with driver.session() as session:
            result = session.run("RETURN 1 as test")
            record = result.single()
            if record is None:
                raise RuntimeError("No record returned from Neo4j")
            if record.get("test") != 1:
                raise RuntimeError("Unexpected result from Neo4j")

        driver.close()
        print("✓ Neo4j connection successful")
        return True

    except Exception as e:
        print(f"✗ Neo4j connection failed: {e}")
        print("  Make sure Neo4j is running:")
        print("    docker run -d --name neo4j-local -p 7474:7474 -p 7687:7687 \\")
        print("      -e NEO4J_AUTH=neo4j/password neo4j:5-community")
        return False


async def check_postgres():
    """Check PostgreSQL/pgvector connection."""
    print()
    print("=" * 60)
    print("4. PostgreSQL/pgvector Check")
    print("=" * 60)

    try:
        import psycopg2

        host = os.getenv("DB_HOST", "localhost")
        port = os.getenv("DB_PORT", "5434")
        db = os.getenv("DB_NAME", "cognee_vectors")
        user = os.getenv("DB_USERNAME", "cognee")
        password = os.getenv("DB_PASSWORD", "")

        print(f"Connecting to: {host}:{port}/{db}")

        conn = psycopg2.connect(
            host=host, port=port, database=db, user=user, password=password
        )

        cursor = conn.cursor()
        cursor.execute("SELECT version()")
        row = cursor.fetchone()
        if row is None:
            raise RuntimeError("No version returned from PostgreSQL")
        version = row[0]
        print(f"✓ PostgreSQL connected: {version[:50]}...")

        cursor.execute("SELECT * FROM pg_extension WHERE extname = 'vector'")
        if cursor.fetchone():
            print("✓ pgvector extension is installed")
        else:
            print("⚠ pgvector extension not found")
            print("  Run: CREATE EXTENSION vector;")

        conn.close()
        return True

    except Exception as e:
        print(f"✗ PostgreSQL connection failed: {e}")
        print("  Make sure PostgreSQL is running:")
        print("    docker compose up -d postgres")
        return False


async def check_litellm():
    """Check LiteLLM proxy."""
    print()
    print("=" * 60)
    print("5. LiteLLM Proxy Check")
    print("=" * 60)

    try:
        import requests

        endpoint = os.getenv("LLM_ENDPOINT", "http://localhost:4000/v1")
        api_key = os.getenv("LLM_API_KEY", "")
        print(f"Checking: {endpoint}/models")

        if ":4000" in endpoint:
            if not api_key:
                print("✗ LiteLLM virtual key is required for endpoint :4000")
                print("  Set LLM_API_KEY to a LiteLLM virtual key (starts with 'sk-')")
                return False
            if not api_key.startswith("sk-"):
                print("✗ Invalid LLM_API_KEY for LiteLLM endpoint :4000")
                print("  Expected a LiteLLM virtual key starting with 'sk-'")
                return False

        headers = {"Authorization": f"Bearer {api_key}"} if api_key else {}
        response = requests.get(f"{endpoint}/models", headers=headers, timeout=5)

        if response.status_code == 200:
            data = response.json()
            models = data.get("data", [])
            print(f"✓ LiteLLM proxy is accessible")
            print(f"  Available models: {len(models)}")
            for model in models[:3]:
                print(f"    - {model.get('id', 'unknown')}")
            if len(models) > 3:
                print(f"    ... and {len(models) - 3} more")

            llm_model = os.getenv("LLM_MODEL", "").lower()
            structured_output = os.getenv(
                "STRUCTURED_OUTPUT_FRAMEWORK", "instructor"
            ).lower()

            if "minimax" in llm_model and structured_output == "instructor":
                print("⚠ MiniMax + Instructor structured output may fail in cognify")
                print(
                    "  If you hit multiple tool-calls validation errors, try "
                    "STRUCTURED_OUTPUT_FRAMEWORK=baml and install cognee[baml] first."
                )
            elif structured_output == "baml":
                baml_provider = os.getenv("BAML_LLM_PROVIDER", "openai")
                baml_model = os.getenv("BAML_LLM_MODEL", "")
                baml_endpoint = os.getenv("BAML_LLM_ENDPOINT", "")
                baml_api_key = os.getenv("BAML_LLM_API_KEY", "")

                if not all([baml_model, baml_endpoint, baml_api_key]):
                    print("⚠ BAML route not fully configured")
                    print(
                        "  Set BAML_LLM_PROVIDER, BAML_LLM_MODEL, BAML_LLM_ENDPOINT, BAML_LLM_API_KEY"
                    )
                    print("  Example:")
                    print(f"  BAML_LLM_PROVIDER={baml_provider}")
                    print(f"  BAML_LLM_MODEL=openai/minimax/minimax-m2.5")
                    print(
                        f"  BAML_LLM_ENDPOINT={baml_endpoint or 'http://localhost:4000/v1'}"
                    )
                    print("  BAML_LLM_API_KEY=<same LiteLLM virtual key>")

            return True
        else:
            print(f"✗ LiteLLM returned status {response.status_code}")
            return False

    except Exception as e:
        print(f"✗ LiteLLM check failed: {e}")
        print("  Make sure LiteLLM is running:")
        print("    docker compose up -d cli-proxy")
        return False


async def check_cognee_operations():
    """Check basic Cognee operations."""
    print()
    print("=" * 60)
    print("6. Cognee Operations Check")
    print("=" * 60)

    try:
        import cognee
        from cognee.api.v1.search import SearchType

        print("Testing prune operation...")
        await cognee.prune.prune_data()
        print("✓ Prune successful")

        print("\nTesting add operation...")
        test_doc = """
        Sceletium tortuosum (kanna) is a succulent plant native to South Africa.
        It contains mesembrine, an alkaloid that acts as a serotonin reuptake inhibitor.
        Traditional users have used it for mood enhancement and stress relief.
        """
        await cognee.add(test_doc, dataset_name="test_verification")
        print("✓ Add successful")

        print("\nTesting cognify operation...")
        await cognee.cognify(datasets=["test_verification"])
        print("✓ Cognify successful")

        print("\nTesting search operation...")
        results = await cognee.search(
            query_text="What are the effects of mesembrine?",
            query_type=SearchType.CHUNKS,
            top_k=3,
        )
        print(f"✓ Search successful (found {len(results)} results)")

        if results and len(results) > 0:
            first_result = results[0]
            result_text = getattr(first_result, "text", str(first_result))
            print(f"  Top result: {result_text[:100]}...")

        print("\nCleaning up test data...")
        await cognee.prune.prune_data()
        print("✓ Cleanup successful")

        return True

    except Exception as e:
        print(f"✗ Cognee operations failed: {e}")
        import traceback

        traceback.print_exc()
        return False


async def main():
    """Run all verification checks."""
    print()
    print("╔" + "=" * 58 + "╗")
    print("║" + " COGNEE SETUP VERIFICATION ".center(58) + "║")
    print("╚" + "=" * 58 + "╝")
    print()

    checks = [
        ("Environment", check_environment),
        ("Imports", check_imports),
        ("Neo4j", check_neo4j),
        ("PostgreSQL", check_postgres),
        ("LiteLLM", check_litellm),
        ("Cognee Operations", check_cognee_operations),
    ]

    results = {}

    for name, check_func in checks:
        try:
            if asyncio.iscoroutinefunction(check_func):
                results[name] = await check_func()
            else:
                results[name] = check_func()
        except Exception as e:
            print(f"\n✗ {name} check crashed: {e}")
            results[name] = False

    # Summary
    print()
    print("=" * 60)
    print("VERIFICATION SUMMARY")
    print("=" * 60)

    passed = sum(1 for v in results.values() if v)
    total = len(results)

    for name, result in results.items():
        status = "✓ PASS" if result else "✗ FAIL"
        print(f"{status:8} {name}")

    print()
    print(f"Result: {passed}/{total} checks passed")

    if passed == total:
        print()
        print("🎉 All checks passed! Your setup is ready.")
        print()
        print("Next steps:")
        print("  1. Run ingestion: python scripts/ingest_datalab.py 5")
        print('  2. Start exploring: python -c "import cognee; ..."')
        return 0
    else:
        print()
        print("⚠ Some checks failed. Please fix the issues above.")
        print()
        print("Common fixes:")
        print("  - mamba activate cognee-tez")
        print("  - docker compose up -d neo4j postgres cli-proxy")
        print("  - Check .env file has correct credentials")
        return 1


if __name__ == "__main__":
    sys.exit(asyncio.run(main()))

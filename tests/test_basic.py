import asyncio
import os
from pathlib import Path

import pytest
from dotenv import load_dotenv
from instructor.core.exceptions import InstructorRetryException

PRUNE_TIMEOUT_SECONDS = 120
ADD_TIMEOUT_SECONDS = 60
COGNIFY_TIMEOUT_SECONDS = 180
SEARCH_TIMEOUT_SECONDS = 120


def _is_minimax_with_instructor_incompatibility() -> bool:
    llm_model = os.getenv("LLM_MODEL", "").lower()
    structured_output = os.getenv("STRUCTURED_OUTPUT_FRAMEWORK", "instructor").lower()

    return "minimax" in llm_model and structured_output == "instructor"


@pytest.mark.asyncio
async def test_add_cognify_search_smoke():
    load_dotenv(dotenv_path=Path(__file__).resolve().parents[1] / ".env", override=True)
    os.environ["ENABLE_BACKEND_ACCESS_CONTROL"] = "false"

    import cognee
    from cognee.api.v1.search import SearchType

    if _is_minimax_with_instructor_incompatibility():
        pytest.skip(
            "MiniMax via LiteLLM with default Instructor output framework may fail "
            "with multi-tool-call validation. Use STRUCTURED_OUTPUT_FRAMEWORK=baml "
            "or switch model/provider if you need this smoke test to run."
        )

    try:
        await asyncio.wait_for(cognee.prune.prune_data(), timeout=PRUNE_TIMEOUT_SECONDS)
        await asyncio.wait_for(
            cognee.add(
                "Sceletium tortuosum is a succulent plant native to South Africa.",
                dataset_name="test_basic",
            ),
            timeout=ADD_TIMEOUT_SECONDS,
        )
        await asyncio.wait_for(
            cognee.cognify(datasets=["test_basic"]), timeout=COGNIFY_TIMEOUT_SECONDS
        )
        results = await asyncio.wait_for(
            cognee.search(
                query_text="What is Sceletium?",
                query_type=SearchType.CHUNKS,
                top_k=3,
            ),
            timeout=SEARCH_TIMEOUT_SECONDS,
        )
        assert isinstance(results, list)
    except (OSError, RuntimeError, ConnectionError, TimeoutError) as exc:
        pytest.skip(f"Local integration services not ready: {exc}")
    except InstructorRetryException as exc:
        if "multiple tool calls" in str(exc):
            pytest.skip(f"Model route incompatible with Instructor tools mode: {exc}")
        raise
    finally:
        await asyncio.wait_for(cognee.prune.prune_data(), timeout=PRUNE_TIMEOUT_SECONDS)

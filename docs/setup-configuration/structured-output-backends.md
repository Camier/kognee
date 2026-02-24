<!-- Source: https://docs.cognee.ai/setup-configuration/structured-output-backends -->

# Structured Output Backends

Configure structured output frameworks for reliable data extraction in Cognee

Structured output backends ensure reliable data extraction from LLM responses. Cognee supports two frameworks that convert LLM text into structured Pydantic models for knowledge graph extraction and other tasks.

> **New to configuration?** See the Setup Configuration Overview for the complete workflow: install extras → create .env → choose providers → handle pruning.

---

## Supported Frameworks

Cognee supports two structured output approaches:

1. **LiteLLM + Instructor** — Provider-agnostic client with Pydantic coercion (default)
2. **BAML** — DSL-based framework with type registry and guardrails

Both frameworks produce the same Pydantic-validated outputs, so your application code remains unchanged regardless of which backend you choose.

---

## How It Works

Cognee uses a unified interface that abstracts the underlying framework:

```python
from cognee.infrastructure.llm.LLMGateway import LLMGateway
await LLMGateway.acreate_structured_output(text, system_prompt, response_model)
```

The `STRUCTURED_OUTPUT_FRAMEWORK` environment variable determines which backend processes your requests, but the API remains identical.

---

## Configuration

### LiteLLM + Instructor (Default)

```bash
STRUCTURED_OUTPUT_FRAMEWORK=instructor
```

### BAML

```bash
STRUCTURED_OUTPUT_FRAMEWORK=baml
```

When using `STRUCTURED_OUTPUT_FRAMEWORK=baml`, configure BAML-specific endpoint,
provider, and credentials with `BAML_LLM_*` variables. These are **not inherited** from
`LLM_*`:

```bash
BAML_LLM_PROVIDER=openai
BAML_LLM_MODEL=openai/minimax/minimax-m2.5
BAML_LLM_ENDPOINT=http://localhost:4000/v1
BAML_LLM_API_KEY=sk-litellm-...
```

---

## Important Notes

- **Unified Interface:** Your application code uses the same `acreate_structured_output()` call regardless of framework
- **Provider Flexibility:** Both frameworks support the same LLM providers
- **Output Consistency:** Both produce identical Pydantic-validated results
- **Performance:** Framework choice doesn't significantly impact performance

---

## Related Documentation

- [LLM Providers](/setup-configuration/llm-providers) — Configure LLM providers for text generation
- [Setup Configuration Overview](/setup-configuration/) — Return to setup configuration overview
- [Custom Prompts](/setup-configuration/custom-prompts) — Learn about custom prompt configuration

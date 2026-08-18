# AI Operations Agent (`aiops`) — Multi-Provider LLM SDK Layer

This document details the model-agnostic LLM provider architecture, provider selection factory, configuration schemas, and endpoint integration instructions for `aiops`.

---

## 1. Architecture: Provider-Agnostic Agent Core

The `aiops` Agent Core depends **strictly** on the abstract `LLMProvider` interface (`stealthops/llm/base.py`). No provider-specific logic exists inside `AgentLoop`, `PolicyEngine`, `ApprovalGate`, `TargetAdapter`, or `BenchmarkRunner`.

```text
                           Agent Core
                               │
                          LLMProvider
                               │
        ┌──────────────────────┼──────────────────────┐
        │                      │                      │
        ▼                      ▼                      ▼
  OpenAIProvider       AnthropicProvider     OpenAICompatibleProvider
  (OpenAI Models)      (Claude 3/3.5)        (Qwen / Mistral / OpenRouter /
                                              vLLM / Custom Gateways)
```

---

## 2. Supported Providers & Configuration

### A. OpenAI (`openai`)
- **Class**: `OpenAIProvider`
- **Environment Variables**:
  - `LLM_PROVIDER=openai`
  - `OPENAI_API_KEY=sk-...`
  - `OPENAI_MODEL=gpt-4o` (Default: `gpt-4o`)
  - `OPENAI_BASE_URL=https://api.openai.com/v1` (Optional)

### B. Anthropic (`anthropic`)
- **Class**: `AnthropicProvider`
- **Environment Variables**:
  - `LLM_PROVIDER=anthropic`
  - `ANTHROPIC_API_KEY=sk-ant-...`
  - `ANTHROPIC_MODEL=claude-3-5-sonnet-20241022` (Default: `claude-3-5-sonnet-20241022`)
  - `ANTHROPIC_BASE_URL=https://api.anthropic.com` (Optional)

### C. OpenAI-Compatible (`openai_compatible`)
- **Class**: `OpenAICompatibleProvider`
- **Environment Variables**:
  - `LLM_PROVIDER=openai_compatible`
  - `CUSTOM_API_KEY=sk-...`
  - `CUSTOM_MODEL=mistral-large`
  - `CUSTOM_BASE_URL=https://api.example.com/v1`

*Note: For backward compatibility, `LLM_PROVIDER=qwen` maps automatically to `OpenAICompatibleProvider` using `LLM_API_KEY`, `LLM_MODEL`, and `LLM_BASE_URL`.*

---

## 3. CLI Testing Across Providers

You can test connectivity, authentication, latency, and structured JSON parsing for any active provider using:

```bash
python -m stealthops test-llm
```

Example Output:

```text
Multi-Provider LLM Test Results
--------------------------------------------------
Provider:          openai_compatible
Model:             mistral-large
Endpoint Category: OpenAI-Compatible Endpoint
Authentication:    CONFIGURED
Structured Output: PASS
Latency:           245ms
--------------------------------------------------
```

---

## 4. Hardware Benchmark Disclaimer

Physical USB hardware closed-loop benchmarks (`M5`) were executed using a Qwen/Mistral-compatible endpoint. Not all supported providers have been physically benchmarked on hardware targets.

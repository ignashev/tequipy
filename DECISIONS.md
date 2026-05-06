# Architecture Decision Records

This document explains the key design decisions made during the development of the Tequipy AI Agent. Each section describes what was chosen, what was considered, and why.

---

## 1. Custom ReAct Loop Instead of LangChain / LangGraph / CrewAI

The agent loop (`src/agent/loop.py`) is implemented from scratch rather than using an orchestration framework such as LangChain, LangGraph, or CrewAI. The ReAct pattern — Reason, Act, Observe, repeat until `end_turn` — is straightforward enough that a custom implementation fits in under 120 lines of well-typed Python, making it fully readable and debuggable without consulting third-party internals. Framework abstractions impose their own mental model, versioning constraints, and often hidden behaviour (prompt injection, memory management, tracing overhead) that adds friction when diagnosing issues. Keeping the loop explicit also makes the control flow transparent to reviewers: every branch (tool call, end turn, step limit) is visible in a single file. Finally, removing framework dependencies reduces the dependency surface to just `anthropic`, `pydantic-settings`, and `rich`.

---

## 2. LM Studio / Local Model (OpenAI-compatible API)

The LLM backend is a local model (`qwen/qwen3-6-35b-a3b`) served by **LM Studio** at `http://localhost:1234/v1`. This was chosen for several reasons: no API key is required, all inference runs offline (privacy by default), and LM Studio exposes an OpenAI-compatible REST API meaning the `openai` Python SDK can be used as the client without a custom HTTP layer. The `openai.AsyncOpenAI` client is async-native, integrating naturally with the asyncio-based architecture. The `AsyncLMStudioClient` normalises the OpenAI wire format (finish_reason, tool_calls, function arguments as JSON string) into a unified `LLMResponse` dataclass so that the `AgentLoop` is decoupled from any particular LLM provider. Switching to a different OpenAI-compatible backend (e.g., Ollama, vLLM, or the real OpenAI API) requires only a `base_url` change in `.env`.

---

## 3. Async Throughout (asyncio)

All I/O paths — LLM calls, tool execution, CLI input — are async. The primary motivation is concurrent tool execution: when Claude requests multiple tools in a single step (e.g., `jira_assign_issue` and `slack_send_message` simultaneously), `ToolRegistry.execute_all()` dispatches them with `asyncio.gather`, running them in parallel rather than sequentially. For mock backends this is a latency-free optimisation, but the same pattern applies unchanged if the mocks were replaced by real HTTP clients. The CLI's `run_cli` coroutine also avoids blocking the event loop during user input by using `asyncio.get_event_loop().run_in_executor` for stdin reads, keeping the loop responsive. The entire stack is driven by a single `asyncio.run(main())` call in `agent.py`, which keeps the entry point simple.

---

## 4. Mock Design: Python Classes, Not HTTP Servers

Each third-party service is mocked as a stateful Python class (`MockSlack`, `MockCalendar`, `MockJira`, `MockGmail`, `MockFigma`) rather than a local HTTP server or a recorded-response fixture. This eliminates port management, process lifecycle concerns, and network stack overhead entirely. The classes are imported directly into the tool handlers, so call overhead is a Python function call rather than an HTTP round-trip. Despite their simplicity, the mocks are realistic: they maintain state across calls (new Jira issues persist, Slack messages are searchable after being sent), enforce input validation (unknown issue IDs raise `MockError`), and support error injection via environment variables. The same `JSONStore` base class used by production mocks is used in tests with `tmp_path` isolation, so test data never bleeds between runs.

---

## 5. JSON File Persistence

Mock state is stored in plain JSON files under `data/`. The seed files (`seed_slack.json`, `seed_calendar.json`, `seed_jira.json`, `seed_gmail.json`) pre-populate each service with realistic sample data (channels, events, issues, email threads) so the agent has something meaningful to operate on from the first run. JSON was chosen over SQLite or a key-value store because it is human-readable, diff-friendly, and requires no schema migration. The `JSONStore` class in `src/mocks/base.py` maintains an in-memory dict that is flushed to disk on every write, so state survives process restarts without a separate persistence daemon. For tests, fixtures copy seed data to `tmp_path`, giving each test run a clean slate without touching the real `data/` directory.

---

## 6. Error Handling Strategy

Errors are handled at three distinct levels. At the mock layer, `MockError` is a structured exception carrying an HTTP-style `code`, human-readable `message`, and numeric `status`, mimicking what a real API client would surface. The `check_error_injection()` helper raises one of three `MockError` variants based on the `MOCK_ERROR_MODE` environment variable (`rate_limit`, `timeout`, `server_error`), enabling manual and automated error-path testing without modifying any mock logic. At the tool registry layer, every tool execution is wrapped in a try/except that catches all exceptions and converts them to a `ToolResult` with `is_error=True` and the exception message as content; the LLM then sees the error in its tool result and can decide how to proceed. At the LLM client layer, both `AsyncOpenAICompatibleClient` and `AsyncAnthropicClient` retry up to 2 times on `RateLimitError` and `APITimeoutError` with exponential backoff (2 s, then 4 s) before re-raising, guarding against transient API blips. The agent loop itself enforces a `max_steps` ceiling and returns a descriptive message if the limit is reached, preventing infinite loops.

---

## 7. pydantic-settings for Configuration

Application configuration is centralised in a single `Settings` class in `src/config.py` that inherits from `pydantic_settings.BaseSettings`. This gives automatic `.env` file loading, environment variable override, and field-level type coercion (e.g., `MAX_STEPS` is parsed as `int`, not a raw string) without any custom parsing code. Validation errors are reported by Pydantic with clear field-level messages, making misconfiguration easy to diagnose. All downstream components receive a `Settings` instance rather than reading `os.environ` directly, which keeps configuration concerns in one place and makes the system testable by simply constructing a `Settings` object with known values. Aliases (e.g., `alias="ANTHROPIC_API_KEY"`) allow the environment variables to follow the conventional `UPPER_SNAKE_CASE` naming while the Python attributes use `lower_snake_case`.

---

## 8. Test Strategy

The test suite is divided into two layers. Unit tests (`tests/unit/`) cover each mock backend and the tool registry in isolation: they construct mocks with `tmp_path`-scoped `JSONStore` instances, call methods directly, and assert on return values and raised exceptions. These tests run in milliseconds and require no API key. Integration tests (`tests/integration/`) verify end-to-end behaviour from a natural-language prompt through the `AgentLoop` to observable mock state changes, using a `MockLLMClient` that replays a pre-scripted list of `LLMResponse` objects in order. This approach lets integration tests assert on real side effects (a Jira issue was created, a Slack message was searchable) without making any network calls, keeping the suite deterministic and fast. Fixtures in `tests/conftest.py` wire together the mock backends, a real `ToolRegistry`, and seed data, so each integration test starts from a known state.

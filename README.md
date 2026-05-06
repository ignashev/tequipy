# Tequipy AI Agent

Tequipy is a workplace AI assistant built on a custom ReAct (Reason + Act) loop backed by a local LLM served by **LM Studio** (OpenAI-compatible API). It integrates five mock workplace services — Slack, Google Calendar, Jira, Gmail, and Figma — exposing 19 tools the model can call to complete natural-language tasks. All service backends are stateful Python mock classes with JSON file persistence, so no external API keys or network connectivity are required beyond a locally running LM Studio instance.

---

## Requirements

- Python 3.10 or later
- pip
- [LM Studio](https://lmstudio.ai/) with a running local model

---

## Setup

```bash
# 1. Clone the repository
git clone <repo-url>
cd tequipy

# 2. Install the package and all dependencies
pip install -e ".[dev]"

# 3. Start LM Studio and load a model
#    Download and run LM Studio: https://lmstudio.ai/
#    Load the model: qwen/qwen3-6-35b-a3b  (or any OpenAI-compatible model)
#    Start the local server on http://localhost:1234

# 4. Configure environment variables
cp .env.example .env
# Optionally edit .env to change the model or base URL
```

The `.env` file supports the following variables:

| Variable               | Default                        | Description                              |
|------------------------|--------------------------------|------------------------------------------|
| `LM_STUDIO_BASE_URL`   | `http://localhost:1234/v1`     | LM Studio OpenAI-compatible API base URL |
| `LM_STUDIO_MODEL`      | `qwen/qwen3-6-35b-a3b`         | Model identifier as shown in LM Studio   |
| `MAX_STEPS`            | `10`                           | Maximum ReAct loop iterations per prompt |
| `DATA_DIR`             | `./data`                       | Directory for JSON seed/state files      |
| `LOG_LEVEL`            | `INFO`                         | Python logging level                     |

---

## Running with LM Studio

### 1. Install and start LM Studio

Download LM Studio from [https://lmstudio.ai/](https://lmstudio.ai/) and install it.

### 2. Download the model

Open LM Studio, go to the **Search** tab and search for:

```
qwen/qwen3.6-35b-a3b
```

Download the model (GGUF format recommended; pick a quant that fits your VRAM, e.g. `Q4_K_M`).

### 3. Start the local server

1. Switch to the **Local Server** tab in LM Studio.
2. Select `qwen/qwen3.6-35b-a3b` from the model dropdown.
3. Click **Start Server**. It will listen on `http://localhost:1234` by default.

### 4. Configure the agent

Make sure your `.env` file contains:

```env
LLM_PROVIDER=lmstudio
LM_STUDIO_BASE_URL=http://localhost:1234/v1
LM_STUDIO_MODEL=qwen/qwen3.6-35b-a3b
```

If you copied from `.env.example` this is already the default. Just verify the model string matches exactly what LM Studio shows in its **Model** dropdown (the identifier is case-sensitive).

### 5. Run the agent

```bash
python agent.py
```

You should see a prompt like:

```
Tequipy Agent ready. Type your request (or 'exit' to quit).
You:
```

### Troubleshooting

| Problem | Fix |
|---------|-----|
| `Connection refused` on port 1234 | LM Studio server is not started — click **Start Server** in the Local Server tab |
| `model not found` error | The model string in `.env` doesn't match the identifier shown in LM Studio — copy it exactly |
| Slow first response | Normal — the model is being loaded into memory; subsequent calls are faster |
| Out of memory / crash | Use a lower quantization (e.g. `Q3_K_M`) or a smaller variant of the model |

---

## Running the Agent

```bash
python agent.py
```

This starts an interactive REPL. Type a natural-language request and the agent will reason through it, call the appropriate tools, and return a response. Type `exit` or `quit` to stop.

---

## Running Tests

```bash
# Run all tests with coverage report
pytest

# Explicit coverage flag (also set in pyproject.toml by default)
pytest --cov=src

# Run only unit tests
pytest tests/unit/

# Run only integration scenario tests
pytest tests/integration/
```

Tests do not require LM Studio to be running. The integration suite uses a `MockLLMClient` that replays scripted `LLMResponse` objects without making any real API calls.

---

## Architecture

```
┌─────────────────────────────────────────────────┐
│                   agent.py                      │
│              (CLI entry point)                  │
└──────────────────────┬──────────────────────────┘
                       │
          ┌────────────▼────────────┐
          │     src/cli/interface   │
          │    (Rich REPL / I/O)    │
          └────────────┬────────────┘
                       │
          ┌────────────▼────────────┐
          │    src/agent/loop.py    │
          │   (ReAct AgentLoop)     │
          │  Reason → Act → Observe │
          └──────┬──────────┬───────┘
                 │          │
   ┌─────────────▼──┐  ┌───▼──────────────────┐
   │ src/llm/client │  │  src/tools/registry  │
   │ AsyncLMStudio  │  │  (ToolRegistry)       │
   │ Client (retry) │  │  execute_all()        │
   └─────────────┬──┘  └──┬───────────────────┘
                 │         │
        LM Studio          │ dispatches to
        (OpenAI API)       │
                     ┌─────▼──────────────────────────┐
                     │        Tool Handlers            │
                     │  slack_tools  calendar_tools    │
                     │  jira_tools   gmail_tools       │
                     │  figma_tools                    │
                     └─────┬──────────────────────────┘
                           │ calls
                     ┌─────▼──────────────────────────┐
                     │        Mock Backends            │
                     │  MockSlack  MockCalendar        │
                     │  MockJira   MockGmail           │
                     │  MockFigma  (stateful, JSON)    │
                     └─────┬──────────────────────────┘
                           │ reads/writes
                     ┌─────▼──────────────────────────┐
                     │        data/*.json              │
                     │  seed_slack.json                │
                     │  seed_calendar.json             │
                     │  seed_jira.json                 │
                     │  seed_gmail.json                │
                     └────────────────────────────────┘
```

**Layer responsibilities:**

- **CLI** (`src/cli/interface.py`): Rich-powered REPL, handles user input/output formatting.
- **AgentLoop** (`src/agent/loop.py`): Implements the ReAct loop — sends prompts to the LLM, extracts tool calls from the normalised `LLMResponse`, executes them concurrently via `asyncio.gather`, feeds results back, and repeats until `end_turn`.
- **LLM Client** (`src/llm/client.py`): Async wrapper over `openai.AsyncOpenAI` pointed at LM Studio's local server. Normalises OpenAI wire format to `LLMResponse`, with up to 2 retries and exponential backoff (2 s, 4 s) on rate-limit or timeout errors.
- **ToolRegistry** (`src/tools/registry.py`): Maps tool names to `ToolDefinition` schemas and async handler functions. `execute_all()` runs multiple tool calls concurrently.
- **Mock Backends** (`src/mocks/`): Stateful Python classes backed by `JSONStore`. Support error injection via environment variables.
- **Config** (`src/config.py`): `pydantic-settings` `Settings` class; loads from `.env` automatically.

---

## Tool Inventory

### Slack (3 tools)

| Tool                   | Description                              |
|------------------------|------------------------------------------|
| `slack_send_message`   | Send a message to a Slack channel        |
| `slack_list_channels`  | List all available Slack channels        |
| `slack_search_messages`| Search messages by keyword               |

### Google Calendar (3 tools)

| Tool                      | Description                                          |
|---------------------------|------------------------------------------------------|
| `calendar_list_events`    | List events, optionally filtered by time range       |
| `calendar_create_event`   | Create a new calendar event with attendees           |
| `calendar_find_free_slot` | Find first free slot of a given duration             |

### Jira (5 tools)

| Tool                 | Description                                    |
|----------------------|------------------------------------------------|
| `jira_create_issue`  | Create a new Jira issue with priority/labels   |
| `jira_get_issue`     | Get details of a specific issue by ID          |
| `jira_assign_issue`  | Assign an issue to a user                      |
| `jira_update_status` | Transition an issue to a new status            |
| `jira_list_issues`   | List issues with optional filters              |

### Gmail (4 tools)

| Tool                  | Description                                    |
|-----------------------|------------------------------------------------|
| `gmail_send_email`    | Send an email to one or more recipients        |
| `gmail_list_inbox`    | List emails in the inbox (with label filter)   |
| `gmail_search_threads`| Search threads by keyword in subject or body   |
| `gmail_get_thread`    | Get all messages in a thread by ID             |

### Figma (3 tools)

| Tool                  | Description                                  |
|-----------------------|----------------------------------------------|
| `figma_get_file_info` | Get file metadata (name, version, last edit) |
| `figma_add_comment`   | Add a comment to a Figma file                |
| `figma_list_comments` | List all comments on a Figma file            |

### Utility (1 tool)

| Tool               | Description                         |
|--------------------|-------------------------------------|
| `get_current_date` | Get the current local date and time |

**Total: 19 tools across 6 categories.**

---

## Demo Scenarios

### Scenario A — Simple single-tool action

Send a Slack message to a channel.

```
You: Send a message to #engineering: Deployment of v2.4.1 completed successfully.
```

The agent calls `slack_send_message` once and confirms delivery.

---

### Scenario B — Multi-step cross-service workflow

Create a Jira ticket, assign it, and notify a Slack channel — demonstrating concurrent tool calls.

```
You: Create a Jira ticket for the login bug, assign it to alice, then notify #backend-team on Slack.
```

The agent:
1. Calls `jira_create_issue` to create the ticket.
2. Concurrently calls `jira_assign_issue` and `slack_send_message` in a single step.
3. Confirms all three actions.

---

### Scenario C — Search and aggregation

Query calendar state and compute a free slot.

```
You: Show me all my calendar events this week and find a free 2-hour slot for a meeting.
```

The agent:
1. Calls `calendar_list_events` with the current week's range.
2. Calls `calendar_find_free_slot` for a 120-minute window.
3. Reports the events and the available slot.

---

### Scenario D — Ambiguous prompt / clarification

Demonstrate that the agent asks for clarification rather than guessing.

```
You: Send an update.
```

The agent responds with a clarifying question (e.g., "Where should the update be sent — Slack, email? What should it say?") without calling any tools.

---

## Error Injection for Mock Testing

The mock backends support simulated API errors via the `MOCK_ERROR_MODE` environment variable. Set it before running the agent or tests:

```bash
# Simulate a rate-limit response (HTTP 429)
MOCK_ERROR_MODE=rate_limit python agent.py

# Simulate a timeout (HTTP 408)
MOCK_ERROR_MODE=timeout python agent.py

# Simulate an internal server error (HTTP 500)
MOCK_ERROR_MODE=server_error python agent.py
```

When error injection is active, all mock tool calls raise a `MockError`, which the tool registry catches and returns as a `ToolResult` with `is_error=True`. The LLM sees the error message in the tool result and can decide how to respond.

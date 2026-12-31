# Midna

A local-first personal AI assistant built with Python, Streamlit, LiteLLM, and SQLite—designed around multi-model routing, persistent memory, list bridges, and a dark Twilight Realm UI while keeping private data out of Git.

## Architecture

- `app.py` — Streamlit interface, dark theme styling, chat loop, and tool/prompt orchestration.
- `agent.py` — Agent behavior and execution helpers.
- `llm.py` — Multi-model router (cloud routing via LiteLLM with local Ollama fallback).
- `memory_db.py` — SQLite-backed conversation/thread persistence.
- `tools.py` — Tool definitions wired into the assistant (EV picks, web search, list actions).
- `ev_bridge.py` — Bridge connecting Midna to local sports EV analytics outputs.
- `lists_bridge.py` — Bridge for reading/updating personal lists.
- `mailbox_io.py` — Local file I/O helpers for context, handoffs, and lists.
- `mailbox/lists.example.md` — Example lists template (local `mailbox/lists.md`, `context.md`, and `handoff.md` are gitignored).
- `.env.example` — Environment variable template (local `.env` is ignored).
- `.streamlit/config.toml` — Streamlit theme and server configuration.

## Setup

1. Create and activate a virtual environment, then install dependencies (`streamlit`, `litellm`, `python-dotenv`, plus any search/client packages used by `tools.py`).
2. Ensure Ollama is running locally if using local fallback models.
3. Copy `.env.example` to `.env` and populate API keys locally:
   ```powershell
   Copy-Item .env.example .env
   

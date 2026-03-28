# Pentellia Engine & CAI Client (Decoupled Architecture)

This repository contains the decoupled version of the Cybersecurity AI (CAI) framework, featuring a high-performance backend server and a lightweight interactive client.

## Architecture Overview

The system is divided into two primary components:

### 1. Pentellia Engine (Server)
- **Location:** `src/cai/server`
- **Technology:** FastAPI, WebSockets, Python.
- **Role:** Handles agent orchestration, session management, tool execution, and LLM provider integration.
- **Execution:** Run via `python -m cai.server.run_server`.

### 2. CAI Client (Front-end)
- **Location:** `cai-client/`
- **Technology:** Python, WebSockets, `prompt_toolkit`.
- **Role:** Provides a rich interactive REPL interface for communicating with the Pentellia Engine.
- **Execution:** Run via `python -m cai_client` (inside the `cai-client/src` directory or after installation).

## Quick Start

### Prerequisites
- Python 3.9+
- Dependencies installed from both root `pyproject.toml` and `cai-client/pyproject.toml`.

### Running the Server
```bash
python -m cai.server.run_server
```

### Running the Client
```bash
cd cai-client
pip install -e .
python -m cai_client
```

## Configuration
- Ensure `.env` is configured with necessary API keys (OpenAI, Anthropic, etc.).
- Server defaults to `localhost:8000`.

## Recent Changes
- Decoupled REPL logic from the core framework.
- Implemented WebSocket-based communication between client and server.
- Added session persistence and agent factory discovery.

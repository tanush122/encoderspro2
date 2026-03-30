# CAI Framework

Cybersecurity AI Framework - A FastAPI server wrapping the CAI engine with a Python REPL client.

## Quick Start

### Start Server
```powershell
uv run python -m cai.server.app
```

### Start Client
```powershell
cd cai-client
uv run python -m cai_client.repl
```

## Configuration

Set environment variables in `.env`:
- `GROQ_API_KEY` - Groq LLM API key
- `CAI_MODEL` - Model to use (e.g., `groq/llama-3.1-8b-instant`)
- `CAI_SERVER_API_KEY` - Server authentication key
- `CAI_PORT` - Server port (default: 8005)

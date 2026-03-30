# Project Specification: Pentellia Shell Agent

## Architecture Overview
The work is divided into two primary deliverables: a CAI Back-End Server and a Python Client (cai-client). 

### 1. Back-End Server (FastAPI)
* **Core Engine:** Extract and refactor CAI's core engine into a clean, deployable back-end service.
* **API Layer:** Build a RESTful + WebSocket API layer around the CAI engine to expose all agent operations.
* **Authentication:** API key-based auth on all endpoints.

### 2. Python Client (cai-client)
* **Format:** Build a pip-installable Python client (cai-client).
* **Interface:** Terminal REPL interface matching the CAI local CLI UX.
* **Streaming:** Streaming output rendering in terminal (WebSocket-based real-time display).
* **Constraints:** No local LLM or heavy security tools required on the client machine.

# Pentellia Shell Agent – Comprehensive Context

## 1. Project Overview

**Pentellia Shell Agent** is a client‑server cybersecurity pentesting platform built by adapting, extending, and wrapping the open‑source **Cybersecurity AI (CAI)** framework (aliasrobotics/CAI). The goal is to deliver a production‑grade system where:

- A **lightweight Python client** (`cai‑client`) runs on an operator’s machine (Kali, laptop, cloud instance) and communicates with a central **CAI back‑end server**.
- The server runs on a VPS, hosts all AI reasoning, tool execution, offensive pipeline logic, and LLM orchestration, while keeping sensitive API keys and compute resources centralized.
- The solution reuses CAI’s battle‑tested core (agent runner, ReAct pattern, 300+ LLM models, tool suite, guardrails, MCP, tracing) to reduce engineering effort by ~50% compared to building from scratch.

This document captures every detail from the **Scope of Work (SOW)** and the **execution flow diagram** to serve as the single source of truth for the entire project.

---

## 2. Strategic Rationale – Why CAI?

Instead of building a new pentesting agent from the ground up (as originally scoped in SOW v1), we leverage **CAI** because it already provides:

- **Agent‑based architecture** with the ReAct (Reasoning + Action) pattern.
- **300+ LLM model support** via LiteLLM (OpenAI, Anthropic, DeepSeek, Ollama, Azure, OpenRouter, etc.).
- **Built‑in security tools**: LinuxCmd, WebSearch, Code execution, SSHTunnel, and more.
- **Multi‑agent handoffs** for delegating tasks between specialised agents.
- **Agentic patterns**: Swarm, Hierarchical, Chain‑of‑Thought, Recursive.
- **Human‑In‑The‑Loop (HITL)** framework with Ctrl+C interrupt support.
- **Guardrails** against prompt injection, dangerous commands, and encoded payloads.
- **Tracing & observability** via Phoenix / OpenTelemetry.
- **MCP (Model Context Protocol)** integration for external tool servers.
- **Personas / agent types**: redteam_agent, ctf_agent, boot2root_agent, etc.
- **Memory systems**: episodic, semantic, online and offline modes.
- **Multi‑turn conversation context management**.
- Proven on HackTheBox CTFs, OT environments, bug bounties, and humanoid robots.

### Build‑vs‑Adapt Comparison

| Area | SOW v1 (Build from Scratch) | SOW v2 (CAI‑Based) |
|------|-----------------------------|-------------------|
| Core Agent Runtime | ~4 weeks | Inherited (0 weeks) |
| ReAct & Multi‑Agent Logic | ~3 weeks | Inherited (0 weeks) |
| Tool Integration Layer | ~2 weeks | Extend existing (~1 week) |
| Persona / Agent Type System | ~2 weeks | Configure existing (~0.5 weeks) |
| Guardrails & Safety | ~2 weeks | Inherited (0 weeks) |
| LLM Provider Support | ~1 week | Inherited (0 weeks) |
| MCP Integration | ~2 weeks | Already in CAI, extend (~0.5 weeks) |
| Tracing & Observability | ~1 week | Inherited (0 weeks) |
| Offensive Pipeline (Recon, Tasks) | ~5 weeks (new) | Build on top of CAI (~5 weeks) |
| Back‑End API Server | ~3 weeks (new) | Wrap CAI in API (~2 weeks) |
| Python Client SDK | ~3 weeks (new) | ~3 weeks (new) |
| QA, Docs, Hardening | 5 weeks | 3 weeks (less surface to test) |
| **Total Estimate** | **28–32 weeks** | **14–16 weeks** |

---

## 3. Target Architecture

The system is split into two main parts:

- **CAI Back‑End Server** (runs on VPS)  
  - Exposes CAI’s core engine via REST + WebSocket API.  
  - Manages sessions, personas, tools, MCP connections, memory, guardrails, and the offensive pipeline.  
  - All LLM API keys and security tool dependencies reside here.

- **Python Client (`cai-client`)**  
  - Lightweight `pip`‑installable package.  
  - Provides a terminal REPL that mimics the original CAI CLI experience.  
  - Communicates with the server over HTTPS/WSS; no local security tools or LLM libraries required.  
  - Supports streaming output, interactive prompts, session resumption, and command shortcuts.

**High‑level communication flow:**  
`Operator → cai-client → [HTTPS/WSS] → CAI Back-End Server → LLM / Tools / MCP → Response streamed back`

---

## 4. Detailed Execution Flow (from the Diagram)

The flow diagram (Pentellia-Termina-Agent-Flow.png) defines the exact sequence of operations inside the back‑end when a user input is processed. It is shared by both **Agentic Mode** and **Offensive Mode**.

### 4.1 Input Processing & Mode Determination

- **Terminal Prompt Input** – user types a message or command in the client.
- **Intent Analyser** – server analyses the input to decide the operating **Mode**:
  - **Agentic** – standard conversational / task‑execution mode using the selected persona.
  - **Offensive** – activates the offensive pipeline (recon → planning → task iteration).

### 4.2 Offensive Mode Sub‑Flow (when selected)

- **Recon Phase** – a dedicated reconnaissance agent uses CAI’s existing tools (nmap via LinuxCmd, web search, etc.) to gather information about the target.
- **Discovery Context** – structured output of the recon phase, stored as a context object that grounds the planning phase.
- **plan_of_attack.md** – generated by an LLM (with the context) as a high‑level strategy document. Stored server‑side.
- **tasks.md** – broken down from the plan into discrete, executable, ordered tasks. Stored server‑side.
- **Task Iterator** – stateful loop that processes tasks one by one, tracking progress (current task index, total tasks, status).

### 4.3 Task Execution Engine (shared by both modes)

For each task (or for each agentic action), the engine follows a deterministic fallback chain:

1. **Prompt Install Y/N to User**  
   - If the task requires a missing dependency, the engine issues an interactive prompt to the client (over WebSocket) asking the user to confirm installation.  
   - User responds Yes/No.

2. **Dep Missing?**  
   - If Yes, proceed to install prompt. If No, skip to execution.

3. **Try Linux Cmd Instead**  
   - If an MCP tool call fails or is unavailable, fallback to a direct Linux command (if possible).

4. **MCP or Local?**  
   - Determine whether to use an MCP‑provided tool or a local server‑side tool (CAI tool registry).

5. **Run via MCP**  
   - Attempt to execute via connected MCP server.

6. **MCP Error?**  
   - On failure, fallback to local execution (or alternative strategy).

7. **MCP or Local?** (retry logic)  
   - If local is chosen, run using CAI’s local tool implementation.

8. **Shell Error?**  
   - If the shell command fails, check for firewall/WAF blocks.

9. **Firewall / BLOCK DETECTION**  
   - Parse error output to detect signs of blocking (e.g., HTTP 403, connection refused, timeout).  
   - If blocked, generate sub‑tasks (bypass strategies) and enqueue them before retrying.

10. **Generate Sub‑Tasks (bypass strategies)**  
    - LLM generates alternative approaches (change IP, use proxy, modify payload, etc.).  
    - Sub‑tasks are added to the task queue.

11. **Interrupt: Ask Root Password (sudo)**  
    - If a command requires root and the user hasn’t elevated, the server sends a password prompt over WebSocket.  
    - The password is transmitted only via TLS, never stored or logged, and used for `sudo` on the server.

12. **Skip to Next Task**  
    - If a task cannot be completed after exhausting sub‑tasks, the engine gracefully skips it and logs the reason.

13. **Raw Output Collected**  
    - The raw output (stdout, stderr, exit code) from the successful (or failed) execution is captured.

### 4.4 Output Analysis & Intelligence Layer

After raw output is collected:

- **Plain‑English Summary** – an LLM call converts the raw output into a concise, human‑readable summary.
- **AI Analysis Engine** – analyses the summary and the original context to extract key findings, vulnerabilities, and potential next steps.
- **Next Pentest Step** – the engine proposes the next logical action (e.g., “run CVE scan on port 80”, “attempt SQL injection on login form”) and either queues it automatically (in Offensive Mode) or suggests it to the user.

---

## 5. Components & Subsystems (Detailed)

### 5.1 CAI Engine – Inherited & Extended

We will **not rebuild** the following CAI modules; instead, we refactor them into server‑friendly Python packages:

- **Agent Runner & ReAct Loop** – core orchestration of reasoning and action.
- **Tool Registry & Execution Engine** – manages available tools, handles parameter validation, and executes them.
- **Persona / Agent‑Type Loader** – loads configurations for personas like redteam_agent, ctf_agent, etc.
- **Handoff & Multi‑Agent Coordination** – allows delegating tasks to specialised sub‑agents.
- **Guardrails** – input/output filters to prevent unsafe operations.
- **Memory Subsystem** – episodic (conversation history), semantic (facts), online/offline modes.
- **MCP Connector Layer** – connects to external tool servers at runtime.
- **Tracing & Observability** – Phoenix / OpenTelemetry integration.

### 5.2 Custom Offensive Pipeline (Built on Top of CAI)

- **Recon Phase Agent** – specialised persona that uses CAI tools (nmap, curl, web search, etc.) to perform active and passive discovery.
- **Discovery Context Builder** – stores structured output of recon (IPs, open ports, services, technology stack) as a grounding context for planning.
- **plan_of_attack.md Generator** – LLM‑driven, produces a strategic document outlining the overall attack path.
- **tasks.md Generator** – breaks the plan into concrete, atomic tasks (e.g., “enumerate HTTP headers”, “run sqlmap on /login”).
- **Task Iterator with State** – holds current task index, total tasks, status (pending, running, completed, failed, skipped). Exposed via API.
- **MCP‑to‑Shell Fallback Controller** – logic to switch from MCP calls to direct shell commands when MCP fails or is not available.
- **Dependency Detection & Install Prompts** – detects missing dependencies (e.g., nmap not installed) and prompts user for installation with Y/N.
- **sudo / Root Password Interrupt Handling** – captures password requests, sends prompt to client, and runs the command with elevated privileges.
- **Firewall / WAF Block Detection & Sub‑Task Generation** – analyses error messages to detect blocking; uses LLM to generate bypass strategies as sub‑tasks.
- **Sub‑Task Exhaustion & Skip Logic** – if no sub‑task succeeds, skip the current task and move to the next.

### 5.3 AI Output Analysis Layer

- **Plain‑English Summary** – converts raw tool output into a concise description.
- **Next‑Step Recommendation Engine** – based on summary, current goal, and attack plan, suggests the next action.
- **Auto‑Queue Loop** – in Offensive Mode, automatically enqueues the recommended next step without waiting for user input.

### 5.4 FastAPI Back‑End Server

**REST Endpoints** (authenticated with API key):
- `POST /session` – create new session with persona, mode, model config.
- `POST /session/{id}/prompt` – send a prompt; response streamed (SSE or WebSocket).
- `GET /session/{id}/history` – retrieve conversation history.
- `POST /session/{id}/mode` – switch between agentic/offensive mode.
- `GET /agents` – list available personas/agent types.
- `GET /tools` – list available tools and MCP connections.
- `POST /mcp/connect` – connect an MCP server at runtime.
- `DELETE /mcp/{id}` – disconnect an MCP server.
- `GET /health` – health check endpoint.

**WebSocket Endpoint**:
- `ws://server/session/{id}/stream` – real‑time streaming of agent output, including interactive prompts (Y/N, password requests). Client sends responses back over the same WebSocket.

**Session Management**:
- Sessions are stateful on the server (history, memory, current persona, mode, task iterator state).
- Concurrent sessions from multiple clients are supported.
- Session data persisted to disk (episodic memory, task states) for resumption after server restart.

**Authentication**:
- API key (Bearer token) required for all REST and WebSocket endpoints.
- TLS termination via nginx reverse proxy on the VPS.

### 5.5 Python Client (`cai-client`)

**Installation**:
- `pip install cai-client` (target Python 3.10+).
- No dependencies on local security tools or LLM libraries.

**Configuration**:
- `~/.cai-client/config.toml`:
  ```toml
  server_url = "https://your-vps.com"
  api_key = "your-api-key"
  Environment variables (`CAI_SERVER_URL`, `CAI_API_KEY`) can override.

## Terminal REPL

Prompt displays active persona, mode, and session ID (e.g., `redteam@agentic>`).

Commands (all start with `/`):

- `/switch agentic` – switch to agentic mode.
- `/switch offensive` – switch to offensive mode.
- `/agent list` – list available personas.
- `/agent set <name>` – change current persona.
- `/mcp connect <url>` – connect to an MCP server.
- `/mcp list` – list connected MCP servers.
- `/model list` – list available LLM models (via server).
- `/model set <model>` – set model for current session.
- `/history` – show conversation history.
- `/config` – show current configuration.
- `/exit` – quit client.

**Streaming Output**: Renders agent output incrementally (via WebSocket). Supports ANSI colours for clarity.

**Interactive Prompts**:  
When server sends a Y/N or password request, the client displays it and sends the user’s response back over the same WebSocket.

**Session Management**:  
- On startup, creates a new session (or resumes a previous one if session ID provided).  
- `/session list` – list existing server sessions (if allowed by server).  
- `/session resume <id>` – reconnect to an existing session.

**Cross‑platform**: Works on Linux, macOS, and Windows (WSL). No Windows native required.

---

## 6. Functional Requirements (Condensed from SOW)

### 6.1 CAI Engine (Back‑End)
- Expose all agent operations via authenticated REST/WebSocket API.
- Stateful sessions: history, memory, persona, mode persist.
- Support concurrent sessions.
- Load any CAI agent type (redteam_agent, ctf_agent, etc.) at session creation.
- LLM provider configurable per session.
- Guardrails remain active on all agent I/O.
- MCP servers connectable/disconnectable at runtime via API.

### 6.2 Offensive Mode Pipeline
- Triggerable via API with a target specification.
- Recon Phase uses CAI’s tools (nmap, WebSearch, etc.).
- `plan_of_attack.md` and `tasks.md` generated and stored server‑side, accessible via API.
- Task iterator exposes progress state via API.
- MCP‑to‑shell fallback, dependency install prompts, sudo handling, firewall bypass, sub‑task generation all function correctly in server context.
- Client responds to interactive prompts (Y/N, password) over WebSocket.

### 6.3 Python Client
- Install via `pip` with no local tool dependencies.
- Render streaming agent output in real‑time.
- Support all `/switch`, `/agent`, `/mcp`, `/model`, `/history`, `/config` commands.
- Handle server‑issued interactive prompts and forward responses.
- Session resumption: reconnect to existing server session.
- Configurable via TOML or environment variables.

---

## 7. Technical Stack

| Layer | Technology | Notes |
|-------|------------|-------|
| Core Agent Engine | CAI (Python 3.12, AsyncIO) | Inherited, not rebuilt |
| LLM Routing | LiteLLM | Inherited from CAI |
| Security Tools | CAI built‑ins + custom extensions | Extend existing |
| Guardrails | CAI guardrails module | Inherited |
| Tracing | Phoenix / OpenTelemetry | Inherited |
| Back‑End API | FastAPI + Uvicorn + WebSockets | New build wrapping CAI |
| Authentication | API key (Bearer token) | New build |
| TLS & Proxy | nginx + Let’s Encrypt | VPS deployment |
| Process Management | systemd or PM2 | VPS deployment |
| Python Client | Python 3.10+, WebSockets, prompt‑toolkit | New build |
| Client Packaging | pyproject.toml + pip | New build |

---

## 8. Project Phases & Deliverables

| Phase | Area | Deliverable / Activity | Effort | Priority |
|-------|------|------------------------|--------|----------|
| **Ph.1** | CAI Audit & Reverse‑Engineering | Architecture doc, extension point map, decoupling plan | 2 wks | CRITICAL |
| | Dependency & License Review | License compliance report, risk register | 0.5 wks | HIGH |
| **Ph.2** | CAI Engine Decoupling | Server‑ready Python modules (agents, tools, guardrails, memory) | 2 wks | CRITICAL |
| | Offensive Pipeline Extension | Recon engine, plan_of_attack.md + tasks.md generator | 3 wks | CRITICAL |
| | Execution Engine Extensions | Fallback, dep install, sudo handling, firewall bypass, sub‑tasks | 2.5 wks | CRITICAL |
| | AI Output Analysis Layer | Summary + next‑step engine, auto‑queue loop | 1.5 wks | HIGH |
| **Ph.3** | FastAPI Back‑End Server | REST + WebSocket API, auth, TLS, session management | 2 wks | CRITICAL |
| | VPS Deployment | systemd/PM2 config, nginx TLS, health checks, logging | 1 wk | HIGH |
| **Ph.4** | Python Client (cai‑client) | pip package, terminal REPL, streaming, session mgmt | 3 wks | CRITICAL |
| | Client Config & Cross‑Platform | config.toml, Linux/macOS/WSL support, install docs | 0.5 wks | HIGH |
| **Ph.5** | Integration Testing | End‑to‑end test suite (client ↔ server ↔ LLM) | 1.5 wks | HIGH |
| | Hardening & Documentation | Security hardening, README, operator runbook, API docs | 1.5 wks | HIGH |

**Total estimated effort:** ~21 weeks (assuming no major blockers).

---

## 9. Risks & Mitigations

| Risk | Severity | Mitigation |
|------|----------|------------|
| CAI internal APIs change after pinning commit | MEDIUM | Pin to a stable commit/tag on Day 1; monitor CAI releases; schedule periodic sync reviews. |
| CAI CLI assumptions too deeply coupled to REPL for easy server extraction | HIGH | Phase 1 audit specifically maps all REPL dependencies; fallback is wrapping via subprocess if needed. |
| License terms restrict commercial server deployment | HIGH | License review is Phase 1 Gate 1; engage legal if ambiguity found before any code is written. |
| VPS resource constraints under concurrent offensive sessions | MEDIUM | Implement session concurrency limits and resource quotas in the API layer. |
| WebSocket streaming latency or drops degrade client UX | LOW | Implement reconnect logic and output buffering in the client; test on real network conditions. |
| sudo / password handling over network introduces security risk | HIGH | Passwords are never stored or logged; transmitted only over TLS WebSocket and immediately discarded server‑side. |
| CAI’s usage telemetry may phone home during server execution | MEDIUM | Set `CAI_TELEMETRY=False` in server environment; confirm during Phase 1 audit. |

---

## 10. Acceptance Criteria

The project is considered successfully delivered when all of the following are met:

- CAI architecture fully documented with extension points, internal APIs, and REPL dependencies mapped.
- License compliance confirmed in writing before any code adaptation begins.
- Back‑end server starts, accepts authenticated API connections, and maintains concurrent sessions correctly.
- All CAI agent types load and respond correctly via the API (not just local CLI).
- Offensive Mode pipeline runs end‑to‑end against a test target: recon → plan_of_attack.md → tasks.md → task iteration via API.
- MCP‑to‑shell fallback, dependency install Y/N prompt, sudo handling, and firewall sub‑task logic all function correctly server‑side.
- Python client installs cleanly via `pip` on Linux, macOS, and WSL with no local tool dependencies.
- Client renders streaming agent output in real‑time and correctly handles server‑issued interactive prompts.
- Session resumption works: client can disconnect and reconnect to a running server session without losing context.
- All API endpoints protected by API key authentication and served over TLS.
- Complete operator runbook and API reference delivered alongside the codebase.

---

## 11. Appendix: Flow Diagram Reference

The following sequence (derived from the diagram) is embedded in the Task Execution Engine:

1. **Intent Analyser** → Mode selection.
2. If Offensive: Recon → Discovery Context → plan_of_attack.md → tasks.md.
3. For each task/action:
   - **Prompt Install Y/N** (if missing dep)
   - **Dep Missing?** (Yes → install prompt; No → proceed)
   - **Try Linux Cmd Instead** (fallback)
   - **MCP or Local?** → Run via MCP
   - **MCP Error?** → fallback to Local
   - **Shell Error?** → check for Firewall/WAF block
   - **Blocked?** → Generate Sub‑Tasks (bypass strategies)
   - **Interrupt: Ask Root Password** (if sudo required)
   - **Skip to Next Task** (if all attempts fail)
   - **Raw Output Collected**
4. **Output Analysis & Intelligence Layer**:
   - Plain‑English Summary
   - AI Analysis Engine
   - Next Pentest Step (auto‑queue in Offensive Mode, else suggested)

This flow is implemented server‑side and exposed to the client via the WebSocket interface.

---

*This context document serves as the single source of truth for the Pentellia Shell Agent project and will be updated as development progresses.*
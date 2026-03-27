# Pentellia Shell Agent (ENCODERSPRO)

## What This Is
A production-grade client-server cybersecurity pentesting platform built by adapting, extending, and wrapping the open-source CAI framework. A FastAPI server exposes CAI's engine via REST/WebSocket API, while a lightweight `pip`-installable Python client (`cai-client`) provides the operator experience.

## Core Value
Reduce pentesting agent development from ~30 weeks to ~16 weeks by inheriting CAI's battle-tested core (ReAct loop, 300+ LLM models, guardrails, tracing, MCP) and wrapping it in a client-server architecture with an offensive pipeline.

## Requirements

### Validated
- ✓ CAI codebase cloned and available at `e:\caiencoder`
- ✓ Phase 1 audit completed: architecture mapped, decoupling hitlist produced
- ✓ Phase 2A IOProvider/SessionService abstractions designed (in scratch, not committed)
- ✓ SDK Runner already async-ready (`Runner.run()`, `run_streamed()`)
- ✓ Guardrails module already server-compatible
- ✓ Agent factory system supports dynamic discovery and cloning
- ✓ Test infrastructure exists with monkeypatched models

### Active
- [ ] Phase 2A: Engine Decoupling — create `src/cai/core/` abstraction layer in workspace
- [ ] Phase 2A: Wire IOProvider into `tools/common.py` and `util.py`
- [ ] Phase 2B: Offensive Pipeline (recon, plan_of_attack.md, tasks.md, task iterator)
- [ ] Phase 2B: Execution Engine Extensions (fallback, dep install, sudo, firewall bypass)
- [ ] Phase 3: FastAPI Server (REST + WebSocket API, auth, session management)
- [ ] Phase 4: Python Client SDK (`cai-client` pip package, REPL, streaming)
- [ ] Phase 5: Integration testing, hardening, documentation

### Out of Scope
- Rebuilding the ReAct loop, LiteLLM router, or guardrails from scratch
- Windows-native execution (WSL is the supported path)
- Building a GUI/web UI (terminal REPL only for v1)

## Constraints
- **HITL Required**: All terminal execution requires human approval
- **No Autonomous Installs**: Flag missing dependencies, don't auto-install
- **Secrets Protection**: Never log/expose API keys
- **Read-Only Unless Instructed**: Don't alter core CAI logic without explicit instruction
- **Vulnerability Analysis**: All generated code must include HITL safety review

## Key Decisions

| Decision | Rationale | Outcome |
|----------|-----------|---------|
| Wrap CAI rather than fork | Maintain upstream compatibility, reduce maintenance | Active |
| IOProvider abstraction | Cleanly decouple CLI I/O from server transport | Phase 2A |
| FastAPI + WebSocket | Industry standard, native async, great Python ecosystem | Phase 3 |
| API key auth (Bearer) | Simple, proven; TLS via nginx for transport security | Phase 3 |

---
*Last updated: 2026-03-26 after comprehensive audit*

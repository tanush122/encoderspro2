# Phase 2B: Offensive Pipeline (PRD)

## Objective
Build the custom offensive mode on top of the decoupled CAI engine in `src/cai/offensive/`.

## Tasks to Implement
1. **`__init__.py`**: Package initialization for `src/cai/offensive/`.
2. **`discovery_context.py`**: Pydantic model for structured recon output (IPs, open ports, services, tech stack, certificates).
3. **`recon_agent.py`**: Specialized reconnaissance agent using existing CAI tools (nmap via LinuxCmd, WebSearch, curl). Produces structured `DiscoveryContext`.
4. **`plan_generator.py`**: LLM-driven generator that creates a `plan_of_attack.md` based on the `DiscoveryContext`. Produces strategic attack plan grounded in recon data.
5. **`task_generator.py`**: Breaks `plan_of_attack.md` into atomic `tasks.md` entries. Each task must have: id, description, tool_hint, status, dependencies.
6. **`task_iterator.py`**: Stateful task execution loop handling:
   - MCP-to-shell fallback controller
   - Dependency detection & install prompts (via `IOProvider`)
   - `sudo`/root password interrupt handling (via `IOProvider`)
   - Firewall/WAF block detection & sub-task generation
   - Progress state tracking (current_index, total, status per task)
7. **`output_analyzer.py`**: AI analysis layer generating a plain-English summary of raw output, next-step recommendations, and auto-queue loop logic for offensive mode.
8. **`intent_analyzer.py`**: Classifies user input as `agentic` or `offensive` mode using a lightweight LLM call or keyword matching.
9. **Unit Tests**: Implement comprehensive test suites for the offensive pipeline components in `tests/offensive/`.

## Guidelines
- Follow the overarching strategy defined in `.planning/PROJECT.md` and `implementation_plan.md`.
- No autonomous execution of dangerous commands without `HITL` (Human-in-the-loop). Always route outputs through `IOProvider`.
- Commit changes incrementally after each functional component passes its tests.

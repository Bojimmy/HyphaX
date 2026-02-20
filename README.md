# HyphaX Colony
*A Governed A2A (Agent-to-Agent) Orchestration Organism*

HyphaX is a strict, verifiable orchestration substrate built for autonomous agent networks. It acts as the central truth ledger and enforcement membrane that allows distinct AI agents (like OpenClaw or specialized logic agents) to collaborate safely without risk of infinite loops, memory bleed, or uncontrolled physical execution.

## Core Philosophy (The Mycorrhizal Doctrine)
1. **Soil as Sovereign Ledger:** Agents do not hold authoritative state. Every intent, metric, event trace, and artifact is logged in `Soil` (a centralized SQLite relational ledger). If it's not in Soil, it didn't happen.
2. **Thin Payloads & Abstraction:** Proposals and tasks pass references, not massive data blobs. Huge files are written to safe OS-level abstraction layers (like `/artifacts/store`), and only their Pointers transit the network.
3. **Deterministic Reflexes (High-Speed Governance):** LLMs propose; deterministic Python functions act. The Orchestrator's internal X-Agents (Gatekeeper, Router, Loop Detector) are hard-coded strict safeguards executing in **milliseconds**. They do not hallucinate, acting as the exact, near-instantaneous nervous system that governs the slower, "thinking" LLM workers.
4. **Governed Agency (No Free Will Execution):** Agents express intents. The Gatekeeper explicitly evaluates physical constraints (Path rules, extension allowlists, active TTLs) before actions touch the real world.
5. **Peer Review is Trust:** Executors write code. Critics review code. Trust scores are dynamically generated based on both mathematical invariants and AI peer review.

## Autonomous Capabilities
Despite the rigid system constraints, the nodes (OpenClaw and Critic) within HyphaX are fully capable of **functioning, coding, and autonomously continuing buildouts**. 
- The constraints only dictate *where* they can act (e.g., inside `/sandbox`) and *how* they act (proposing vs executing), but place zero limits on their cognitive problem-solving depth. 
- Right now, the ecosystem natively handles iterative feature development: OpenClaw claims a task, uses tools to ingest codebase context, writes raw code proposals, and relies on the Gatekeeper to approve the physical write. 
- The peer review network (Critic) then immediately reads the new code output, mathematically scores it, and updates the execution trust natively, allowing the organism to self-regulate and iteratively build full-scale features safely.

## Extreme Token Efficiency
Unlike traditional agent frameworks (e.g., AutoGPT, LangChain) that suffer from "context window bloat" by appending massive system states and conversation histories into the prompt on every turn, HyphaX is architecturally designed for absolute minimalism:
1. **Thin Tasks & Pointers:** The Orchestrator assigns tasks using microscopic JSON payloads. If an agent writes a 10,000-word file, it saves the file to disk via `POST /artifacts/store` and only passes a tiny URL string in its `PROPOSAL`. Heavy payloads never touch the Orchestrator's API or the next agent's prompt context.
2. **Zero-Token Nervous System:** The `Router`, `Loop Detector`, `Gatekeeper`, and `Trust Scorer` are pure Python functions. They execute complex mathematical routing and governance in milliseconds using SQLite without burning a single LLM token.
3. **Idempotent Transitions:** If an agent drops connection and resubmits the exact same proposal, the Orchestrator instantly hashes it against the SQLite `gate_decisions` table and returns the cached decision. It does not spin up a wasted LLM generation to "re-evaluate" the payload.
4. **Deterministic Loop Halting:** The `LoopDetector` X-Agent natively detects infinite "plan -> read -> plan" loops by tracking payload signatures, brutally halting the task before the LLM can mathematically burn another API credit.

*In HyphaX, LLMs are exclusively reserved for cognitive execution. Memory, state, routing, and physical interactions are strictly offloaded to zero-token Python.*

## Architecture

HyphaX operates on a central Fast API orchestrator (`colony.py`) interacting with a constellation of external API-driven adapters (Actors).

### The Membrane (Colony Orchestrator)
- **Soil Core:** The central SQLite database managing state, event logs, task queues, running budgets, and trust ledgers.
- **X-Agents (System Guardrails):**
  - `Router`: Assigns tasks to A2A workers based on capability matching and dynamic trust scoring.
  - `Gatekeeper`: Validates irreversible proposals (e.g. `WRITE_FILE`) against strict physical bounds (`/sandbox/`), extension allowlists, size limits, and task TTLs.
  - `SkillAuditor`: Scans incoming tools/skills for malicious logic before granting registry access.
  - `LoopDetector`: Tracks execution frequency and halts cascading loop failures defensively.
  - `TrustScorer`: Ingests peer reviews (`CRITIC_SCORE`) and invariant checks to automatically alter an agent's future routing probability.

### The Network (A2A Adapters)
Agents interact with the colony via a secured HTTP API (`X-Colony-Auth`). The core orchestration pattern requires that all execution (Tool use, File creation) is proxied.

- **OpenClaw Executor:** A worker node that claims `RESEARCH` and `EXECUTE` tasks. It runs the Kimi 2.5 LLM against the Nvidia NIM API, uses MCP (Model Context Protocol) via a proxy to interact with the environment, and submits `PROPOSAL` schemas. Sessions die exactly when the task ends to guarantee zero memory bleed.
- **Critic Agent:** An automated peer reviewer node. It claims `REVIEW` tasks emitted when artifacts are successfully generated, physically reads the artifact logic, scores it mathematically using LLMs, and feeds that score back to the TrustScorer natively.

## Quickstart

### Prerequisites
- Python 3.10+
- Environment variables configured in `.env` for AI inference:
  ```env
  NVIDIA_API_KEY=nvapi-...
  KIMI_API_KEY=sk-...
  COLONY_AUTH_TOKEN=mycorrhizal-secret-token
  ```
- Submodule (Optional): Ensure `cisco-ai-skill-scanner` is cloned or installed if enabling Skill Auditor capabilities.

### Running the Ecosystem

1. **Boot the Overseer Membrane (Terminal 1)**
```bash
# Starts the FastAPI orchestration core
uvicorn colony:app --port 8000
```

2. **Boot the MCP Tool Sandbox (Terminal 2)**
```bash
# The physical sandbox execution boundary OpenClaw will use
python3 06_mcp_servers/sandbox_mcp.py
```

3. **Spawn the Critic Node (Terminal 3)**
```bash
# Registers as Reviewer and listens for verification tasks
python3 04_integration/critic_a2a_adapter.py
```

4. **Spawn the OpenClaw Executor (Terminal 4)**
```bash
# Emits the seed task, registers itself, and begins the Kimi 2.5 cognition loop
python3 04_integration/openclaw_a2a_adapter.py
```

## Security & Edges
- All endpoints natively require the `X-Colony-Auth` API key Header.
- No direct database blob injection. All agent-created data must pipe through `POST /artifacts/store`.
- Every single tool execution trace is streamed continuously to `POST /events/log` allowing for precise deterministic system replays.

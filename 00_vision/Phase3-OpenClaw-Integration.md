# HydraX Phase 3: OpenClaw Integration via A2A Adapter

## The Goal
Attach OpenClaw as a worker to the A2A Orchestrator. OpenClaw will serve as the cognitive "execution hands" of the Colony. It must be able to claim tasks, execute safely bounded actions via the MCP tool membrane, and submit thin artifacts/proposals while remaining fully governed by the Orchestrator's Gatekeeper, Loop Detector, and Trust Scorer.

## Architecture: `openclaw_a2a_adapter.py`
A thin Python process (`04_integration/openclaw_a2a_adapter.py`) will sit between the OpenClaw agent and the `colony.py` Orchestrator.

### Responsibilities of the Adapter
1. **Registration**: Register as an A2A agent (Role: `OpenClawExecutor`, Capabilities: `RESEARCH`, `EXECUTE`).
2. **Task Polling**: Poll `GET /tasks/poll` for work.
3. **Session Containment**: Each task executes within an isolated OpenClaw session scoped to a single `trace_id`. No cross-task memory reuse is permitted. The session must die after task completion or failure to prevent hidden memory bleed and preserve Soil as the only long-term memory authority.
4. **Translation & System Prompt**: When a task is claimed, translate the thin Orchestrator `TASK` into an OpenClaw-native run request. The adapter MUST provide a tight system instruction: *"You may only access tools via the provided tool interface. You may not assume actions have occurred. All irreversible actions must be expressed as intent and will be evaluated externally."*
5. **Tool Proxy Enforcement**: The adapter wraps the MCP client. OpenClaw cannot talk to MCP directly. Flow: `OpenClaw -> tool intent -> Adapter Intercept -> log intent -> forward to MCP -> receive result -> log result -> return to OpenClaw`.
6. **Proposal Normalization Contract**: When OpenClaw finishes, the adapter submits deterministic proposal schemas to the Gatekeeper. E.g., `{"type": "PROPOSAL", "task_id": "...", "agent_id": "...", "action": "WRITE_FILE", "target": "sandbox/summary.md", "artifact_ref": "soil://artifact/123"}`
7. **Rejection Behavior**: If the Gatekeeper rejects a proposal, the adapter feeds the rejection reason back into the OpenClaw session so it can replan or gracefully halt.

### Execution Policy
OpenClaw **never** executes irreversible actions autonomously during this phase. It only emits `PROPOSALS` and waits for a `DECISION` from the Gatekeeper. 

## Phase 3 MVP Test
To prove the integration works end-to-end without prompt bloat or runaway execution:

**The Task:** "Read the sandbox file, summarize it, and propose writing a new file with the summary."

**The Flow:**
1. Orchestrator creates a `RESEARCH` task.
2. `openclaw_a2a_adapter.py` claims the task.
3. Adapter instantiates a single OpenClaw agent session.
4. OpenClaw uses the MCP `read_file` tool. 
5. The adapter streams the tool execution trace to the Orchestrator's event log.
6. OpenClaw generates a summary and intends to write a file.
7. Adapter translates this intent into an `ARTIFACT` (the summary text) and a `PROPOSAL` (intent to write).
8. Gatekeeper evaluates the proposal (auto-approves in MVP stub).
9. If approved, the adapter executes the write and marks the task done.
10. The Burst Controller is able to pause/monitor this entire flow.

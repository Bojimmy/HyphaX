# HydraX Phase 1.5: Networked A2A Orchestrator Architecture

## The Goal
Convert `colony.py` from a local, single-process mock loop into a true networked **A2A (Agent-to-Agent) Orchestrator**. Independent agent processes (workers) should be able to connect over a network protocol to request tasks, submit artifacts/proposals, and be governed by the X-Agents and Soil centrally.

This prepares the ecosystem for Phase 2 (MCP Layer) and Phase 3 (OpenClaw execution hands).

## The Core Interaction Loop (Networked)
1. **Agent Registration**: An external agent spins up and registers its BMAD role and capabilities with the Orchestrator.
2. **Task Polling/Push**: The agent polls the Orchestrator for `TASK` messages routed to it. (Or the Orchestrator pushes via WebSocket).
3. **Task Claim**: The agent formally claims the task (changing status in Soil).
4. **Agent Works**: Agent does cognitive work externally, using tools, generating artifacts.
5. **Proposal Submission**: The agent sends a `PROPOSAL` back to the Orchestrator over the network.
6. **Governance Evaluation**: The Orchestrator's X-Agents (Gatekeeper, Trust Scorer, Loop Detector) intercept the `PROPOSAL`.
7. **Task Completion**: If approved, the Orchestrator marks the task `done` and stores thin artifacts in Soil.

## Architecture Decisions

### Protocol: HTTP (FastAPI) vs WebSockets
While WebSockets provide bi-directional pushing, **HTTP REST (via FastAPI)** is simpler, more standardized, stateless, and easier to debug for building the initial substrate. Agents will poll for tasks in bursts to align with the Burst Governance model.

*Decision: HTTP REST APIs for Phase 1.5.*

### Endpoints (The A2A API)

- **`POST /agents/register`**: Register an agent, capabilities, and role. Stored in `agent_registry`.
- **`POST /tasks/create`**: External system (or another agent) creates a new task.
- **`GET /tasks/poll?agent_id={id}`**: Agent asks "Do I have work?". The Orchestrator uses the `RouterXAgent` to see if a queued task fits. Returns `TASK` or null.
- **`POST /tasks/{task_id}/claim`**: Agent formally accepts routing. Updates Soil state to `claimed`.
- **`POST /proposals/submit`**: Agent submits a thin `PROPOSAL`. Triggers Loop Detector, Gatekeeper. If approved, advances task to `done`. If blocked, updates to `blocked`/`failed`. Emits `DECISION`.
- **`POST /director/burst`**: Manually trigger or poll the Burst Controller to review stability and allow the next batch of steps.

### Payload Schema
As mandated by the doctrine, payloads must remain thin.
*   **TASK**: `{ "task_id": "...", "trace_id": "...", "type": "BUILD_FEATURE", "data_refs": ["soil://blob/123"] }`
*   **PROPOSAL**: `{ "task_id": "...", "agent_id": "...", "action": "commit_code", "artifact_refs": ["soil://blob/456"] }`

### Security & Trust Boundary
The Orchestrator defines the trust boundary. Everything outside `colony.py` is untrusted. Proposals from external agents *must* pass through Governance (Gatekeeper & Loop Detector) before being committed to Soil or considered final.

## Implementation Steps
1. Enhance `colony.py` to serve a `FastAPI` instance exposing the A2A API.
2. Bind the existing X-Agents (`router`, `gatekeeper`, `loop_detector`, `trust_scorer`) to the API routes.
3. Build a thin `a2a_client_stub.py` in `04_integration/` that simulates an external agent polling, working, and proposing over HTTP.
4. Keep the Burst Controller involved by only allowing the `/tasks/poll` endpoint to return work if the Director Health Report is `stable` and a burst is actively approved.

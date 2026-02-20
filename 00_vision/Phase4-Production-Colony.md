# HydraX Phase 4: Production Colony

## The Goal
Graduate from a "demo organism" to a "real colony." This involves enabling real autonomous cognition using the Kimi 2.5 LLM, cementing strict governance policies in the Gatekeeper rather than auto-approving, implementing peer review (Critic roles) for trust-scoring truth, and hardening the API edges.

## Milestones

### 1. Real Gatekeeper Policy (`02_x_agents/gatekeeper.py`)
Remove the Gatekeeper's `demo_mode=True`. Implement strict Python rules for evaluating `PROPOSALS`:
- **Allowed Actions:** e.g., `WRITE_FILE`.
- **Path Checking:** Must only target paths inside `/sandbox/`. Disallow `../` or absolute OS paths.
- **Allowed Extensions:** Only `.md`, `.txt`, `.json`, `.csv`, `.py`.
- **Content Limits:** Payloads must be under a reasonable length limit (e.g., < 100KB per file).
- **TTL Constraint:** The task must have `ttl_remaining > 0`.
- **Rejection Loop:** When rejected, return structured feedback (JSON with reasons) so the adapter can feed it back to OpenClaw.

### 2. Live OpenClaw Cognition (`04_integration/openclaw_a2a_adapter.py`)
Replaces the mock intent loop with an actual LLM driving the intents.
- Uses **Kimi 2.5** as the brain.
- **Provider Fallback:** The wrapper must first attempt to use the Nvidia API endpoint (`NVIDIA_API_KEY`). If it fails, it will gracefully fall back to the native Moonshot Paid API (`KIMI_API_KEY`).
- **Prompt Isolation:** Loads an explicit `OpenClawExecutor` system prompt enforcing the intent-based constraint. 
- The constraints from Phase 3 (Session per task, Tool Proxy Enforcement) remain exactly as they are. This purely swaps the mock brain for a live LLM.

### 3. Cross-Agent Handoff & Peer Review
Build a second cognitive worker: **The Critic Agent** (`04_integration/critic_a2a_adapter.py`).
- Registers as a `Critic/Reviewer`.
- The Execution flow becomes:
  1. Orchestrator routes task to `OpenClawExecutor`.
  2. Executor generates an Artifact (stored in Soil) and signs off on the PROPOSAL.
  3. Gatekeeper approves the File Write.
  4. Orchestrator routes a new `REVIEW` task to the Critic agent, including the Artifact reference.
  5. The Critic uses the LLM to review the file, emitting a `CRITIC_SCORE` artifact (JSON metric payload).
  6. The `TrustScorer` consumes the `CRITIC_SCORE` alongside objective invariants and updates the Executor's historic trust mathematically.

### 4. Production API Edges (`colony.py`)
Ensure the Orchestrator is resistant to wild or malicious external agent connections.
- **Auth Tokens:** Introduce a shared secret header (e.g., `X-Colony-Auth`) required for all agent API calls.
- **Artifact Storage Abstraction:** Build a strict artifact deposit/retrieve API endpoint (e.g., `POST /artifacts/store`). Artifacts go into a controlled `sandbox/artifacts/` namespace, removing raw blob injections from proposals.
- **Rate Limits & Budgets:** Actually enforce budget deductions when tasks are assigned or tools are traced at the API boundary. Reject traces/assignments if an agent goes broke.

# Project: HyphaX (Simbiotix Runtime)
Version: PRDv2
Owner: Robert
Execution Model: Burst-supervised → Semi-autonomous escalation
Architecture: OpenClaw + BMAD + X-Agent Governance Layer

---

# 1. Overview

HyphaX is a governed, simulation-aware autonomous development colony built on:

- OpenClaw (long-term memory + orchestration)
- BMAD role prompts (structured engineering workflow)
- Deterministic X-Agents (Governance, Trust, Routing, Invariants)
- Burst-supervised execution cycles

The system builds SaaS applications using structured PRDs and controlled autonomy.

This is NOT a fully autonomous agent.
This is a governed engineering colony with escalation logic.

---

# 2. Core Objectives

1. Build SaaS products using structured engineering workflow.
2. Prevent hallucination via governance + invariant enforcement.
3. Maintain long-term memory without token explosion.
4. Escalate autonomy only when measurable criteria are met.
5. Enable future multi-colony scaling.

---

# 3. System Architecture

## Layer 1 — External Services
- LLM Inference (subscription token model)
- GitHub (agent-owned account)
- Supabase
- Vercel
- Optional marketing APIs

## Layer 2 — VPS Runtime (12GB RAM)
- OpenClaw runtime
- Semantic memory index
- Subagent orchestration
- X-Agent governance layer
- SSH-only access (no public gateway)

## Layer 3 — Command Center
- Human review interface
- Burst-cycle control
- PRD injection
- Escalation authorization

---

# 4. Execution Model

## Phase 0 — Human Foundation
Human defines:
- PRD
- Architecture
- Tech stack
- Acceptance criteria

This prevents hallucinated direction.

## Phase 1 — Burst Supervised Mode

- Max 5 steps per burst
- Human review after each burst
- No autonomous repo creation
- Trust updates active
- Invariants enforced
- X-Agent gate active

## Phase 2 — Semi-Autonomous Mode

Unlocked only if:

- 3 consecutive sprint completions
- No invariant violations
- Trust average > 0.75
- Error rate < 5%

Capabilities:
- Auto PR creation
- 10–15 step burst windows
- Limited repo generation
- Auto sprint planning

## Phase 3 — Multi-Colony Mode (Future)

Unlocked only if:

- Stable trust metrics across 5+ cycles
- No governance violations in 7 days
- Autonomous PR merges passing objective checks

Capabilities:
- Spawn specialized colonies
- Parallel feature development
- Simulated branch testing before commit

---

# 5. Governance Layer

All LLM outputs must pass:

1. Gatekeeper X-Agent
2. Invariant check
3. Objective checks
4. Trust update

If any fail → halt + log + downgrade autonomy level.

Governance rules are deterministic.
No LLM overrides governance.

---

# 6. Objective Checks (Current Implementation)

- Script exit code
- No NaN / Inf values
- No negative values where invalid
- Required keys present
- Sim success/failure metrics parsed
- PR merge checks pass

No GitHub Actions yet.
No lint/test automation yet.
Future sprint.

---

# 7. Trust Model

Trust Score = Weighted function of:

- Critic quality_score (0–1)
- Critic severity (penalty)
- Critic confidence (weight multiplier)
- Objective pass/fail
- Invariant pass/fail

Trust affects:
- Routing priority
- Autonomy escalation eligibility
- Burst size limits

Trust decays slowly over time.

---

# 8. Memory Model

Long-term:
- PRD
- Architecture decisions
- Sprint logs
- Trust metrics

Working memory:
- Current sprint
- Active tasks
- In-flight commits

Memory must never be re-injected as raw prompt blobs.
Use retrieval, not duplication.

---

# 9. Failure Modes to Prevent

From experimental evidence:

- Token explosion via wrapper recursion
- Context overflow from meta-prompt stacking
- Agent self-modifying prompts
- Infinite planning loops
- Repo sprawl

Mitigation:
- Native subagent loading
- Burst execution
- Deterministic gates
- Strict scope limits

---

# 10. Non-Goals (Important)

HyphaX is NOT:

- A fully autonomous AI replacement for humans
- A self-evolving uncontrolled agent
- A wrapper around BMAD inside another LLM layer
- A 24/7 unsupervised coding bot

It is governed autonomy.

---

# 11. Success Criteria

System is considered stable when:

- 5 successful sprint cycles completed
- No governance violations
- Trust stable above 0.8
- No hallucinated architectural drift
- Production-ready SaaS deployable

---

# 12. Future Extensions

- Simulation layer before commit
- Multi-colony architecture
- Automated regression testing
- Formal metrics dashboard
- Economic resource model

---

END PRDv2
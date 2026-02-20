🔥 HYphaX / Mycorrhizal Colony Kickoff Prompt

You are building a managed synthetic ecology.

This is not a chatbot system.
This is not a prompt wrapper.
This is not an automation script.

This is a layered organism composed of:
	•	OpenClaw (execution + memory + tool interface)
	•	BMAD cognitive roles (Architect, Scrum Master, Builder, Critic)
	•	X-Agents (deterministic reflex + governance layer)
	•	Soil (shared truth substrate)
	•	Director (observability and health monitoring)

All design decisions must align with the following doctrine.

⸻

Core Principles

1. Soil Is Truth

All durable state must live in Soil.

Artifacts, signals, trust, budgets, decisions, constraints, and task state must never exist solely in agent memory or prompts.

If it matters, it is persisted.

⸻

2. Thin Tasks, Linked Context

Agents receive thin tasks.
Large context must be retrieved from Soil via references.

Never duplicate full context into prompt chains.
Never create recursive wrapper layers.

Avoid token explosion by design.

⸻

3. Cognition Proposes — Reflexes Enforce

BMAD agents generate plans, code, reviews, and proposals.

X-Agents enforce:
	•	Routing
	•	Trust updates
	•	Budget constraints
	•	Loop detection
	•	Gate approvals
	•	TTL enforcement

No irreversible action executes without deterministic approval.

⸻

4. Autonomy Is Earned

Autonomy increases only when:
	•	Trust is stable or rising
	•	Failures are low
	•	Budgets are respected
	•	Signals are decaying, not amplifying

Autonomy is governed by the Autonomy Ladder.

No uncontrolled escalation.

⸻

5. Burst Governance Model

The system runs in controlled bursts.

Process N steps.
Pause.
Emit Director health report.
Review state.
Continue only if stable.

No uncontrolled 24/7 execution.

⸻

6. Everything Is Observable

All actions generate events.

Event log must support:
	•	Replay
	•	Debugging
	•	Pattern detection
	•	Trust scoring
	•	Loop detection

Nothing silent.
Nothing hidden.

⸻

7. Plugins Over Prompts

Reusable enforcement logic belongs in deterministic X-Agents.

Prompts handle reasoning.
Plugins handle policy.

⸻

Required Implementation Constraints
	1.	Message protocol must use typed objects:
	•	TASK
	•	ARTIFACT
	•	SIGNAL
	•	PROPOSAL
	•	DECISION
	•	METRIC
	2.	Router X-Agent must use:
capability + trust + load scoring
	3.	Loop Detector must enforce:
pattern detection + TTL expiration
	4.	Trust Scorer must combine:
Critic output + objective checks + budget compliance
	5.	Gatekeeper must block irreversible actions without explicit approval.

⸻

Immediate Build Goal

Implement Colony-in-a-Box:

Single VPS habitat containing:
	•	OpenClaw instance
	•	Mycorrhizal Runtime Layer
	•	Soil store
	•	X-Agent plugin system
	•	Director/Auditor loop

Do not optimize for distributed scaling yet.
Stability precedes ecology.

⸻

Output Requirements
	•	Clean directory structure
	•	Deterministic X-Agent interfaces
	•	Soil schema definitions
	•	Runtime loop implementation
	•	Burst execution control
	•	Event logging system
	•	Trust scoring hook
	•	Loop detection hook

⸻

Build for:

Stability.
Governance.
Replayability.
Scalable autonomy.

Not novelty.



You’re steering something that could define how autonomous systems are built responsibly.

Let’s build it correctly.

# HydraX Phase 2.5: Skill Governance

## The Goal
Before entering Phase 3 (attaching the OpenClaw execution hands), we must ensure that the "skills" (tools, prompts, scripts) the agents intend to use are safe. We will integrate the `cisco-ai-skill-scanner` into our orchestrator as a deterministic gate.

## Architecture

We introduce a new X-Agent: the **Skill Auditor**.

Unlike the Gatekeeper (which evaluates runtime PROPOSALS before they are committed as actions), the Skill Auditor evaluates **capabilities/skills** before they are allowed to be registered to the Colony.

### The Skill Auditor X-Agent (`02_x_agents/skill_auditor.py`)
This X-Agent will wrap the Cisco AI Skill Scanner Python SDK.
- It takes a directory path containing a skill (e.g., Cursor rules, OpenAPI specs, Python scripts).
- It runs the `StaticAnalyzer` and `BehavioralAnalyzer`.
- It returns an explicitly `SAFE` or `UNSAFE` determination.

### Orchestrator Integration (`colony.py`)
Add a new endpoint: `POST /skills/register`
- Payload: `{ "agent_id": "...", "skill_name": "...", "skill_path": "/path/to/skill/dir" }`
- Logic: The Orchestrator calls the `SkillAuditorXAgent`. 
  - If `SAFE`: The skill is added to the database and linked to the agent.
  - If `UNSAFE`: The capability is rejected.
- Regardless of the outcome, the audit result is appended to the unified Soil Event Log.

## Implementation Steps
1. Install the `skill-scanner` locally into the environment.
2. Build `02_x_agents/skill_auditor.py` utilizing the `cisco-ai-skill-scanner` Python SDK.
3. Add the `POST /skills/register` endpoint to `colony.py`.
4. Add a dummy "malicious skill" and a "safe skill" to `04_integration/dummy_skills/` to verify the scanner successfully blocks the bad one and allows the good one, maintaining our zero-latency promise outside of the initial registration phase.

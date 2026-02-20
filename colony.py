#!/usr/bin/env python3
"""
colony.py -> Networked A2A Orchestrator (Phase 1.5)

Serves as the Central Governance Node.
Exposes a FastAPI REST interface for:
- Agent Registration
- Task Queuing
- Task Polling/Claiming (with Router X-Agent)
- Proposal Submission (intercepted by Loop Detector & Gatekeeper)
- Burst Governance control

Usage:
  uvicorn colony:app --reload --port 8000
"""

import os
import sys
import logging
import sqlite3
import hashlib
from collections import defaultdict
from fastapi import FastAPI, HTTPException, BackgroundTasks, Depends, Header
from pydantic import BaseModel
from typing import Dict, Any, Optional, List

logger = logging.getLogger("uvicorn.error")

# Add X-Agents to path so FastAPI can import them
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '02_x_agents')))
from router import RouterXAgent
from loop_detector import LoopDetectorXAgent, LoopDetectorConfig
from trust_scorer import TrustScorer, TrustEvalInput, ObjectiveChecks, CriticReport, SimMetrics, InvariantResult
from gatekeeper import GatekeeperXAgent
from skill_auditor import SkillAuditorXAgent

# Remove sim_layer -> runtime rename reference
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '03_runtime')))
from soil_core import SoilStore, new_id, now_ms
from burst_controller import BurstController

# --- Global Initialization ---
db_path = os.environ.get("SOIL_DB_PATH", "soil.db")
soil = SoilStore(db_path)

# Initialize X-Agents
router_agent = RouterXAgent(soil)
loop_detector = LoopDetectorXAgent(soil, LoopDetectorConfig())
trust_scorer = TrustScorer(soil)
gatekeeper = GatekeeperXAgent(soil)
skill_auditor = SkillAuditorXAgent(soil)

AUTH_TOKEN = os.getenv("COLONY_AUTH_TOKEN", "mycorrhizal-secret-token")
def verify_auth(x_colony_auth: Optional[str] = Header(None)):
    if x_colony_auth != AUTH_TOKEN:
        raise HTTPException(status_code=401, detail="Unauthorized")

# Fast API setup
app = FastAPI(title="Mycorrhizal Colony Orchestrator", version="1.5", dependencies=[Depends(verify_auth)])


# --- Models ---

class AgentRegistration(BaseModel):
    agent_id: str
    role: str
    capabilities: List[str]

class TaskCreate(BaseModel):
    capability: str
    payload: Dict[str, Any]
    budget_cost: int = 1
    role_hint: Optional[str] = None

class TaskClaim(BaseModel):
    agent_id: str
    role: str

class ProposalSubmit(BaseModel):
    agent_id: str
    action: str
    artifact_refs: List[str]
    payload: Dict[str, Any]

class ObjectiveSimResults(BaseModel):
    exit_code: int = 0
    success: bool = True
    critic_score: float = 0.8

class EventSubmission(BaseModel):
    trace_id: str
    task_id: str
    actor: str
    event_type: str
    payload: Dict[str, Any]
    signature: Optional[str] = None

class SkillRegistration(BaseModel):
    agent_id: str
    skill_name: str
    skill_path: str

class ArtifactStore(BaseModel):
    agent_id: str
    content: str
    filename_hint: str


# --- Endpoints ---

@app.post("/agents/register")
def register_agent(req: AgentRegistration):
    soil.upsert_agent(req.agent_id, req.role, req.capabilities, enabled=True)
    # Give new agents a starting budget in demo mode
    if soil.get_budget(req.agent_id) is None:
        soil.set_budget(req.agent_id, 100)
    logger.info(f"Registered agent: {req.agent_id}")
    return {"status": "ok", "agent_id": req.agent_id}

@app.post("/skills/register")
def register_skill(req: SkillRegistration):
    """
    Registers a new skill for an agent, blocking it deterministically 
    if the SkillAuditor (cisco-ai-skill-scanner) flags it as unsafe.
    """
    is_safe, reason = skill_auditor.evaluate_skill(req.agent_id, req.skill_name, req.skill_path)
    if not is_safe:
        raise HTTPException(status_code=400, detail=f"Skill rejected by Auditor: {reason}")
    
    return {"status": "ok", "message": "Skill approved and registered."}


@app.post("/tasks/create")
def create_task(req: TaskCreate):
    trace_id = new_id("TRACE")
    task_id = new_id("TASK")
    soil.create_task(task_id, trace_id, req.capability, role_hint=req.role_hint)
    soil.log_event("TASK_CREATED", trace_id, task_id, "system", {"capability": req.capability, "payload": req.payload, "role_hint": req.role_hint})
    logger.info(f"Created task {task_id}")
    return {"status": "ok", "task_id": task_id, "trace_id": trace_id}


@app.get("/tasks/poll")
def poll_tasks(agent_id: str):
    """
    Agent asks if there is work. The router evaluates queued tasks.
    Returns the first task routed to this agent, or null.
    """
    # 1. Fetch queued tasks
    cur = soil.conn.cursor()
    cur.execute("SELECT task_id, trace_id, type, assigned_role FROM tasks WHERE status='queued' ORDER BY created_at_ms ASC")
    queued = cur.fetchall()

    for row in queued:
        task_id, trace_id, capability, role_hint = row[0], row[1], row[2], row[3]
        
        # 2. Ask Router X-Agent
        route_decision = router_agent.route({
            "type": "TASK",
            "task_id": task_id,
            "trace_id": trace_id,
            "capability": capability,
            "role_hint": role_hint,
            "budget_cost": 2 # Assuming static cost for demo
        })

        if route_decision.chosen_agent_id == agent_id:
            logger.info(f"Routed task {task_id} to {agent_id}")
            # Fetch payload from original creation event
            import json
            cur.execute("SELECT payload_json FROM event_log WHERE task_id=? AND event_type='TASK_CREATED' LIMIT 1", (task_id,))
            event_row = cur.fetchone()
            payload = json.loads(event_row[0]).get("payload", {}) if event_row else {}
            
            return {
                "task_id": task_id,
                "trace_id": trace_id,
                "capability": capability,
                "payload": payload
            }

    return {"task_id": None}


@app.post("/tasks/{task_id}/claim")
def claim_task(task_id: str, req: TaskClaim):
    task = soil.get_task(task_id)
    if not task:
        raise HTTPException(status_code=404, detail="Task not found")
    if task["status"] != "queued":
        raise HTTPException(status_code=400, detail="Task not queued")

    if not soil.deduct_budget(req.agent_id, 2):
        raise HTTPException(status_code=402, detail="Insufficient budget to claim task")

    soil.update_task_status(task_id, "claimed", agent_id=req.agent_id, role=req.role)
    soil.log_event("TASK_CLAIMED", task["trace_id"], task_id, req.agent_id, {"assigned": True}, signature=f"{req.agent_id}-claim")
    logger.info(f"Agent {req.agent_id} claimed task {task_id}")
    return {"status": "ok"}


@app.post("/tasks/{task_id}/proposals")
def submit_proposal(task_id: str, req: ProposalSubmit, background_tasks: BackgroundTasks):
    task = soil.get_task(task_id)
    if not task:
        raise HTTPException(status_code=404, detail="Task not found")
    if task["status"] not in ("claimed", "running"):
         raise HTTPException(status_code=400, detail="Task not active")

    trace_id = task["trace_id"]
    proposal_dict = req.dict()

    # 1. Loop Detection
    ld_decision = loop_detector.evaluate(task_id)
    if ld_decision and ld_decision.action == "HALT":
        soil.update_task_status(task_id, "failed")
        logger.warning(f"Loop Detector HALTED task {task_id}")
        return {"status": "rejected", "reason": "Loop detected: HALT"}

    # 2. Gatekeeper Approval
    approved, reasons = gatekeeper.evaluate_proposal(trace_id, task_id, req.agent_id, proposal_dict)
    
    if not approved:
        cur = soil.conn.cursor()
        cur.execute("SELECT ttl_remaining FROM tasks WHERE task_id=?", (task_id,))
        ttl = cur.fetchone()[0]
        
        if ttl <= 1:
            soil.update_task_status(task_id, "blocked")
            logger.warning(f"Gatekeeper BLOCKED proposal for task {task_id}. TTL exhausted. Reasons: {reasons}")
        else:
            soil.conn.execute("UPDATE tasks SET ttl_remaining = ttl_remaining - 1 WHERE task_id=?", (task_id,))
            soil.conn.commit()
            logger.warning(f"Gatekeeper REJECTED proposal for task {task_id}. Retries left: {ttl-1}. Reasons: {reasons}")
            
        return {"status": "rejected", "reason": reasons[0] if reasons else "Gatekeeper rejected"}

    # 3. Execution Success
    soil.update_task_status(task_id, "done", artifacts=req.artifact_refs)
    soil.log_event("RESULT_EMITTED", trace_id, task_id, req.agent_id, {"status": "success", "action": req.action}, signature=f"{req.agent_id}-done")
    logger.info(f"Task {task_id} completed successfully by {req.agent_id}")

    # 4. Asynchronous Task Handoff & Trust
    if req.action == "WRITE_FILE":
        review_task_id = new_id("TASK")
        review_payload = {"target_agent": req.agent_id, "artifact_ref": req.artifact_refs[0] if req.artifact_refs else "unknown"}
        soil.create_task(review_task_id, trace_id, "REVIEW", role_hint="Reviewer")
        soil.log_event("TASK_CREATED", trace_id, review_task_id, "system", {"capability": "REVIEW", "payload": review_payload, "role_hint": "Reviewer"})
        # We need to manually update the payload in Soil since create_task doesn't take payload directly... wait, log_event does, but tasks table doesn't have a payload column.
        # Actually, tasks rely on the original TASK_CREATED event for payload in `poll_tasks`... oh wait, `poll_tasks` currently only returns capability and trace_id. Let's fix that.

    elif req.action == "CRITIC_SCORE":
        critic_data = req.payload
        target_agent = critic_data.get("target_agent", "unknown")
        
        def update_trust():
            trust_input = TrustEvalInput(
                trace_id=trace_id,
                agent_id=target_agent,
                task_id=task_id,
                critic=CriticReport(
                    quality_score=float(critic_data.get("quality_score", 0.5)),
                    severity=float(critic_data.get("severity", 0.0)),
                    confidence=float(critic_data.get("confidence", 0.5)),
                    category=critic_data.get("category", "TEXT"),
                    reasons=critic_data.get("reasons", []),
                    artifact_refs=req.artifact_refs
                ),
                checks=ObjectiveChecks(exit_code=0, invariants=InvariantResult(ok=True), metrics=SimMetrics(success=True))
            )
            trust_update = trust_scorer.evaluate(trust_input)
            trust_scorer.commit(trust_update)

        background_tasks.add_task(update_trust)

    return {"status": "approved", "task_id": task_id}


@app.post("/events/log")
def log_event(req: EventSubmission):
    """
    Allows external agents to stream their tool traces (e.g., MCP calls) directly 
    into the central Soil Event Log to maintain perfect replayability without bloated payloads.
    """
    soil.log_event(
        event_type=req.event_type,
        trace_id=req.trace_id,
        task_id=req.task_id,
        actor=req.actor,
        payload=req.payload,
        signature=req.signature
    )
    # Deduct minor budget for tracing
    soil.deduct_budget(req.actor, 1)
    return {"status": "logged"}

@app.post("/artifacts/store")
def store_artifact(req: ArtifactStore):
    """
    Production storage abstraction preventing Agents from jamming blobs in DB
    """
    artifacts_dir = "sandbox/artifacts"
    os.makedirs(artifacts_dir, exist_ok=True)
    hash_val = hashlib.md5(req.content.encode('utf-8')).hexdigest()[:8]
    safe_hint = os.path.basename(req.filename_hint)
    physical_path = os.path.join(artifacts_dir, f"{req.agent_id}_{hash_val}_{safe_hint}")
    with open(physical_path, "w") as f:
        f.write(req.content)
        
    soil.deduct_budget(req.agent_id, 1)
    return {"status": "stored", "artifact_ref": physical_path}


@app.get("/director/health")
def get_health_report():
    """
    Returns the current director health report (Burst Controller state)
    """
    agents = soil.list_agents()
    inflight_tasks = 0
    trust_sum = 0.0
    trust_count = 0

    for a in agents:
        agent_id = a.get("agent_id")
        if agent_id:
            inflight_tasks += soil.get_derived_load(agent_id)
            t = soil.get_trust("system", agent_id)
            if t is not None:
                trust_sum += t
                trust_count += 1
    
    avg_trust = (trust_sum / trust_count) if trust_count > 0 else 0.5
    is_stable = (avg_trust > 0.4) 

    return {
        "status": "ok",
        "inflight_tasks": inflight_tasks,
        "average_trust": avg_trust,
        "is_stable": is_stable
    }

@app.on_event("startup")
def startup_event():
    # Seed system on boot for demo purposes
    soil.set_policy("router_policy", {"min_capability_match": 1.0, "w_trust": 0.5})
    logger.info("Colony Orchestrator Booted. Substrate ready.")

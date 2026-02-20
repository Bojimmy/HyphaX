#!/usr/bin/env python3
"""
x_agent_router_demo.py -> router.py

Deterministic X-Agent: Router
- Inputs:  TASK messages (JSON)
- Consults: Soil (SQLite) for registry, trust, derived load, budgets, policies
- Outputs: ROUTE decisions (JSON)
"""

import os
import sys
import json
import math
import uuid
from dataclasses import dataclass
from typing import Any, Dict, List, Optional, Tuple

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '03_runtime')))
from soil_core import SoilStore, now_ms, new_id

def clamp(x: float, lo: float, hi: float) -> float:
    return max(lo, min(hi, float(x)))

def require_keys(obj: Dict[str, Any], keys: List[str], name: str) -> None:
    missing = [k for k in keys if k not in obj]
    if missing:
        raise ValueError(f"{name} missing required keys: {missing}")

@dataclass(frozen=True)
class CandidateScore:
    agent_id: str
    role: str
    total_score: float
    breakdown: Dict[str, float]

@dataclass(frozen=True)
class RouteDecision:
    task_id: str
    trace_id: str
    chosen_agent_id: Optional[str]
    ranked: List[CandidateScore]
    rejected_reasons: List[str]

    def to_message(self) -> Dict[str, Any]:
        return {
            "type": "ROUTE",
            "route_id": new_id("R"),
            "task_id": self.task_id,
            "trace_id": self.trace_id,
            "chosen_agent_id": self.chosen_agent_id,
            "ranked": [
                {
                    "agent_id": c.agent_id,
                    "role": c.role,
                    "total_score": round(c.total_score, 6),
                    "breakdown": {k: round(v, 6) for k, v in c.breakdown.items()},
                }
                for c in self.ranked
            ],
            "rejected_reasons": self.rejected_reasons,
            "ts_ms": now_ms(),
        }

class RouterXAgent:
    def __init__(self, soil: SoilStore) -> None:
        self.soil = soil

    def route(self, task: Dict[str, Any]) -> RouteDecision:
        require_keys(task, ["type", "task_id", "trace_id", "capability", "budget_cost"], "TASK")
        if task["type"] != "TASK":
            raise ValueError("Input must be type=TASK")

        task_id = str(task["task_id"])
        trace_id = str(task["trace_id"])
        required_cap = str(task["capability"])
        budget_cost = int(task["budget_cost"])

        role_hint = task.get("role_hint")
        from_id = str(task.get("from_id", "system"))

        policy = self.soil.get_policy("router_policy") or {}
        w_cap = float(policy.get("w_capability", 0.50))
        w_trust = float(policy.get("w_trust", 0.30))
        w_load = float(policy.get("w_load", 0.20))
        w_budget = float(policy.get("w_budget", 0.10))
        max_inflight = int(policy.get("max_inflight", 5))
        min_cap_threshold = float(policy.get("min_capability_match", 1.0))

        agents = [a for a in self.soil.list_agents() if a["enabled"]]
        rejected: List[str] = []
        ranked: List[CandidateScore] = []

        if not agents:
            rejected.append("No enabled agents in registry")
            decision = RouteDecision(task_id, trace_id, None, [], rejected)
            self._log(task, decision)
            return decision

        hinted = [a for a in agents if role_hint and a["role"] == role_hint]
        non_hinted = [a for a in agents if not role_hint or a["role"] != role_hint]

        eval_groups = [hinted, agents] if role_hint else [agents]

        chosen: Optional[str] = None
        best_ranked: List[CandidateScore] = []
        best_rejected: List[str] = []

        for group in eval_groups:
            ranked = []
            rejected = []

            for a in group:
                agent_id = a["agent_id"]
                role = a["role"]
                caps = set(a["capabilities"])

                cap_match = 1.0 if required_cap in caps else 0.0
                if cap_match < min_cap_threshold:
                    rejected.append(f"{agent_id}: missing capability '{required_cap}'")
                    continue

                trust = self.soil.get_trust(from_id, agent_id)
                trust_score = 0.5 if trust is None else clamp(float(trust), 0.0, 1.0)

                # using derived load instead of manual load state
                inflight = self.soil.get_derived_load(agent_id)
                inflight_norm = clamp(inflight / max(1, max_inflight), 0.0, 2.0)
                load_score = clamp(1.0 - inflight_norm, -1.0, 1.0)

                credits = self.soil.get_budget(agent_id)
                if credits is None:
                    rejected.append(f"{agent_id}: no budget configured")
                    continue
                if credits < budget_cost:
                    rejected.append(f"{agent_id}: insufficient budget (have {credits}, need {budget_cost})")
                    continue

                headroom = credits - budget_cost
                budget_score = clamp(math.log1p(headroom) / 10.0, 0.0, 1.0)

                total = (
                    w_cap * cap_match +
                    w_trust * trust_score +
                    w_load * load_score +
                    w_budget * budget_score
                )

                ranked.append(CandidateScore(
                    agent_id=agent_id,
                    role=role,
                    total_score=total,
                    breakdown={
                        "capability": cap_match,
                        "trust": trust_score,
                        "load": load_score,
                        "budget": budget_score,
                        "inflight": float(inflight),
                        "credits": float(credits),
                    }
                ))

            ranked.sort(key=lambda c: c.total_score, reverse=True)

            if ranked:
                chosen = ranked[0].agent_id
                best_ranked = ranked
                best_rejected = rejected
                break

        decision = RouteDecision(
            task_id=task_id,
            trace_id=trace_id,
            chosen_agent_id=chosen,
            ranked=best_ranked,
            rejected_reasons=best_rejected,
        )
        self._log(task, decision)
        return decision

    def _log(self, task: Dict[str, Any], decision: RouteDecision) -> None:
        # Save routing events to Soil unified event log
        self.soil.log_event("TASK_ROUTING_REQUESTED", task["trace_id"], task["task_id"], "system", task)
        self.soil.log_event("ROUTE_EMITTED", decision.trace_id, decision.task_id, "RouterXAgent", decision.to_message())

if __name__ == "__main__":
    soil = SoilStore()
    soil.set_policy("router_policy", {})
    soil.upsert_agent("Builder", "Builder", ["BUILD_FEATURE"])
    soil.set_budget("Builder", 100)
    router = RouterXAgent(soil)
    print("Demo routing (expect failure if cap missing, success otherwise):")
    task = {"type": "TASK", "task_id": "T-01", "trace_id": "TR-01", "capability": "BUILD_FEATURE", "budget_cost": 5}
    print(json.dumps(router.route(task).to_message(), indent=2))
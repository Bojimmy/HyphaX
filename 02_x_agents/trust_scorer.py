#!/usr/bin/env python3
"""
x_agent_trust_scorer_sim.py -> trust_scorer.py

Deterministic Trust Scorer X-Agent:
Computes and updates trust levels + streaks based on metrics, invariants, and Critic reports.
Logs updates directly into the unified Soil Event Log.
"""

import os
import sys
from dataclasses import dataclass, asdict, field
from typing import Any, Dict, List, Optional, Tuple

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '03_runtime')))
from soil_core import SoilStore

@dataclass(frozen=True)
class InvariantResult:
    ok: bool
    nan_count: int = 0
    inf_count: int = 0
    negative_count: int = 0
    missing_key_count: int = 0
    message: Optional[str] = None

@dataclass(frozen=True)
class SimMetrics:
    success: Optional[bool] = None
    success_rate: Optional[float] = None
    failure_rate: Optional[float] = None
    steps_completed: Optional[int] = None
    steps_total: Optional[int] = None
    score: Optional[float] = None
    metadata: Dict[str, Any] = field(default_factory=dict)

@dataclass(frozen=True)
class ObjectiveChecks:
    exit_code: Optional[int] = None
    invariants: Optional[InvariantResult] = None
    metrics: Optional[SimMetrics] = None
    retries: int = 0
    loop_detected: bool = False
    policy_violations: int = 0

@dataclass(frozen=True)
class CriticReport:
    quality_score: float
    severity: float
    confidence: float
    category: str = "GENERAL"
    reasons: List[str] = field(default_factory=list)
    artifact_refs: List[str] = field(default_factory=list)

@dataclass(frozen=True)
class TrustEvalInput:
    trace_id: str
    agent_id: str
    task_id: str
    critic: Optional[CriticReport]
    checks: ObjectiveChecks
    domain: Optional[str] = None

@dataclass(frozen=True)
class TrustUpdate:
    trace_id: str
    agent_id: str
    task_id: str
    old_trust: float
    new_trust: float
    delta: float
    reasons: List[str]
    components: Dict[str, float]
    details: Dict[str, Any]

class TrustScorer:
    def __init__(self, soil: SoilStore) -> None:
        self.soil = soil
        self.default_trust = 0.55
        self.min_trust = 0.05
        self.max_trust = 0.99
        self.w_objective = 0.65
        self.w_critic = 0.35
        self.lr_up = 0.08
        self.lr_down = 0.20
        self.loop_penalty = 0.08
        self.retry_penalty_per = 0.01
        self.policy_violation_penalty_per = 0.03
        self.streak_cap = 10
        self.success_streak_bonus_per = 0.006
        self.failure_streak_penalty_per = 0.012
        self.exit_code_fail_drop = 0.10
        self.invariant_fail_drop = 0.12
        self.metrics_weight = 0.45

    def evaluate(self, inp: TrustEvalInput) -> TrustUpdate:
        old = self.soil.get_trust("system", inp.agent_id)
        if old is None:
            old = self.default_trust

        reasons: List[str] = []
        components: Dict[str, float] = {}
        details: Dict[str, Any] = {}

        obj_score, obj_reasons, obj_details = self._objective_score(inp.checks)
        crit_score, crit_reasons, crit_details = self._critic_score(inp.critic)

        components["objective_score"] = obj_score
        components["critic_score"] = crit_score
        details["objective"] = obj_details
        details["critic"] = crit_details
        reasons.extend(obj_reasons)
        reasons.extend(crit_reasons)

        wsum = self.w_objective + self.w_critic
        target = (self.w_objective / wsum) * obj_score + (self.w_critic / wsum) * crit_score
        components["target"] = target

        penalty, pen_reasons = self._penalties(inp.checks)
        bonus, bonus_reasons = self._streak_adjustment(inp.agent_id, target)

        components["penalty"] = penalty
        components["bonus"] = bonus
        reasons.extend(pen_reasons)
        reasons.extend(bonus_reasons)

        adjusted_target = self._clamp(target - penalty + bonus, 0.0, 1.0)
        components["adjusted_target"] = adjusted_target

        lr = self.lr_up if adjusted_target >= old else self.lr_down
        reasons.insert(0, f"Trust EMA update with lr={lr:.2f}.")
        new = old + lr * (adjusted_target - old)

        cat_drop, cat_reasons = self._catastrophic_overrides(inp.checks)
        if cat_drop > 0:
            new -= cat_drop
            components["catastrophic_drop"] = cat_drop
            reasons.extend(cat_reasons)

        new = self._clamp(new, self.min_trust, self.max_trust)

        success = self._is_success(adjusted_target, inp.checks)
        self._update_streaks(inp.agent_id, success)

        delta = new - old
        return TrustUpdate(
            trace_id=inp.trace_id,
            agent_id=inp.agent_id,
            task_id=inp.task_id,
            old_trust=round(old, 6),
            new_trust=round(new, 6),
            delta=round(delta, 6),
            reasons=reasons,
            components={k: round(v, 6) for k, v in components.items()},
            details=details,
        )

    def commit(self, update: TrustUpdate) -> None:
        self.soil.set_trust("system", update.agent_id, update.new_trust)
        self.soil.log_event("TRUST_UPDATED", update.trace_id, update.task_id, "TrustScorer", asdict(update))

    def _objective_score(self, checks: ObjectiveChecks) -> Tuple[float, List[str], Dict[str, Any]]:
        # Same internal logic mapping to soil properties
        reasons: List[str] = []
        details: Dict[str, Any] = {}

        exit_score = 0.5
        if checks.exit_code is None:
            reasons.append("Objective: exit_code unknown → neutral (0.5).")
            details["exit_code"] = None
        else:
            details["exit_code"] = checks.exit_code
            if checks.exit_code == 0:
                exit_score = 1.0
                reasons.append("Objective: exit_code=0 → pass (1.0).")
            else:
                exit_score = 0.0
                reasons.append(f"Objective: exit_code={checks.exit_code} → fail (0.0).")

        inv_score = 0.5
        inv = checks.invariants
        if inv is None:
            reasons.append("Objective: invariants unknown → neutral (0.5).")
            details["invariants"] = None
        else:
            details["invariants"] = asdict(inv)
            inv_score = 1.0 if inv.ok else 0.0
            reasons.append(f"Objective: invariants ok={inv.ok} → {'pass' if inv.ok else 'fail'} ({inv_score:.1f}).")

        met_score, met_reasons, met_details = self._metrics_score(checks.metrics)
        reasons.extend(met_reasons)
        details["metrics"] = met_details

        w_exit = 0.30
        w_inv = 0.25
        w_met = self.metrics_weight
        wsum = w_exit + w_inv + w_met

        objective = (w_exit/wsum)*exit_score + (w_inv/wsum)*inv_score + (w_met/wsum)*met_score
        objective = self._clamp(objective, 0.0, 1.0)

        details["objective_components"] = {
            "exit_score": exit_score,
            "invariant_score": inv_score,
            "metrics_score": met_score,
        }

        return objective, reasons, details

    def _metrics_score(self, metrics: Optional[SimMetrics]) -> Tuple[float, List[str], Dict[str, Any]]:
        reasons: List[str] = []
        if metrics is None:
            reasons.append("Objective: sim metrics missing → neutral (0.5).")
            return 0.5, reasons, {"present": False}
        
        details = {"present": True, **asdict(metrics)}
        if metrics.success is True:
            reasons.append("Objective: metrics.success=True → metrics_score=1.0.")
            return 1.0, reasons, details
        if metrics.success is False:
            reasons.append("Objective: metrics.success=False → metrics_score=0.0.")
            return 0.0, reasons, details
        
        if metrics.success_rate is not None:
            sr = self._clamp(float(metrics.success_rate), 0.0, 1.0)
            reasons.append(f"Objective: success_rate={sr:.2f} → metrics_score={sr:.2f}.")
            return sr, reasons, details
            
        reasons.append("Objective: sim metrics provided but no usable success signal → neutral (0.5).")
        return 0.5, reasons, details

    def _critic_score(self, critic: Optional[CriticReport]) -> Tuple[float, List[str], Dict[str, Any]]:
        reasons: List[str] = []
        details: Dict[str, Any] = {"present": critic is not None}
        if critic is None:
             reasons.append("Critic: missing → neutral (0.5).")
             return 0.5, reasons, details

        q = self._clamp(float(critic.quality_score), 0.0, 1.0)
        sev = self._clamp(float(critic.severity), 0.0, 1.0)
        conf = self._clamp(float(critic.confidence), 0.0, 1.0)

        conf_adjusted = 0.5 + conf * (q - 0.5)
        severity_discount = 1.0 - 0.7 * sev
        score = self._clamp(conf_adjusted * severity_discount, 0.0, 1.0)

        details.update(asdict(critic))
        reasons.append(f"Critic: q={q:.2f}, sev={sev:.2f}, conf={conf:.2f} → score={score:.2f}")
        return score, reasons, details

    def _penalties(self, checks: ObjectiveChecks) -> Tuple[float, List[str]]:
        reasons: List[str] = []
        p = 0.0
        if checks.loop_detected:
            p += self.loop_penalty
            reasons.append(f"Penalty: loop_detected → +{self.loop_penalty:.2f}.")
        if checks.retries > 0:
            p += min(0.10, checks.retries * self.retry_penalty_per)
        if checks.policy_violations > 0:
            p += min(0.30, checks.policy_violations * self.policy_violation_penalty_per)
        return self._clamp(p, 0.0, 0.60), reasons

    def _streak_adjustment(self, agent_id: str, target: float) -> Tuple[float, List[str]]:
        reasons: List[str] = []
        s = self.soil.get_streaks(agent_id)
        succ = min(self.streak_cap, int(s.get("success", 0)))
        fail = min(self.streak_cap, int(s.get("failure", 0)))

        bonus = 0.0
        if target >= 0.70 and succ > 0:
            bonus = succ * self.success_streak_bonus_per
            reasons.append(f"Streak bonus: success_streak={succ} → +{bonus:.3f}.")
        
        penalty = 0.0
        if target < 0.45 and fail > 0:
            penalty = fail * self.failure_streak_penalty_per
            reasons.append(f"Streak penalty: failure_streak={fail} → -{penalty:.3f}.")

        return self._clamp(bonus - penalty, -0.25, 0.25), reasons

    def _catastrophic_overrides(self, checks: ObjectiveChecks) -> Tuple[float, List[str]]:
        reasons: List[str] = []
        drop = 0.0
        if checks.exit_code is not None and checks.exit_code != 0:
            drop += self.exit_code_fail_drop
            reasons.append(f"Catastrophic: nonzero exit_code → drop {self.exit_code_fail_drop:.2f}.")
        inv = checks.invariants
        if inv is not None and inv.ok is False:
            drop += self.invariant_fail_drop
        return self._clamp(drop, 0.0, 0.50), reasons

    def _is_success(self, adjusted_target: float, checks: ObjectiveChecks) -> bool:
        if checks.exit_code is not None and checks.exit_code != 0: return False
        if checks.invariants is not None and checks.invariants.ok is False: return False
        if checks.metrics is not None and checks.metrics.success is False: return False
        return adjusted_target >= 0.65

    def _update_streaks(self, agent_id: str, success: bool) -> None:
        s = self.soil.get_streaks(agent_id)
        if success:
            self.soil.set_streaks(agent_id, min(self.streak_cap, s.get("success", 0) + 1), 0)
        else:
            self.soil.set_streaks(agent_id, 0, min(self.streak_cap, s.get("failure", 0) + 1))

    @staticmethod
    def _clamp(x: float, lo: float, hi: float) -> float:
        return max(lo, min(hi, float(x)))
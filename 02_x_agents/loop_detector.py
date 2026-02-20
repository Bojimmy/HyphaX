#!/usr/bin/env python3
"""
Loop Detector X-Agent (deterministic) -> loop_detector.py

Reads event stream from Unified SoilStore to detect runaway loops / thrashing.
Enforces TTL + loop patterns across:
trace_id + task_id + payload_signature.
"""

import os
import sys
from dataclasses import dataclass, field
from typing import Dict, List, Optional, Any
from collections import Counter

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '03_runtime')))
from soil_core import SoilStore, now_ms

@dataclass
class Decision:
    type: str = "DECISION"
    accepted: bool = True
    action: str = "ALLOW"     # ALLOW | PAUSE | HALT
    reasons: List[str] = field(default_factory=list)
    task_id: Optional[str] = None
    trace_id: Optional[str] = None

@dataclass
class LoopDetectorConfig:
    max_attempts_per_task: int = 8
    max_age_seconds: int = 60 * 30
    window_size: int = 50
    repeat_action_threshold: int = 6
    repeat_failure_threshold: int = 4
    no_progress_threshold: int = 6
    oscillation_threshold: int = 4
    pause_on_soft_loop: bool = True

class LoopDetectorXAgent:
    def __init__(self, soil: SoilStore, cfg: Optional[LoopDetectorConfig] = None):
        self.soil = soil
        self.cfg = cfg or LoopDetectorConfig()

    def evaluate(self, task_id: str) -> Optional[Decision]:
        task = self.soil.get_task(task_id)
        if not task:
            return None

        trace_id = task['trace_id']
        events = self.soil.query_events(task_id, limit=self.cfg.window_size)
        
        # 1. TTL Enforcement
        attempts = task['attempt_count']
        age_ms = now_ms() - task['created_at_ms']
        
        if attempts >= self.cfg.max_attempts_per_task:
            return Decision(False, "HALT", [f"TTL: max attempts exceeded ({attempts})"], task_id, trace_id)
        
        if age_ms >= (self.cfg.max_age_seconds * 1000):
            return Decision(False, "HALT", [f"TTL: max age exceeded"], task_id, trace_id)

        # 2. Pattern Detection (Stateless based on DB)
        patterns = []
        if self._detect_repeat_action(events):
            patterns.append("repeat_action")
        if self._detect_repeat_failure(events):
            patterns.append("repeat_failure")
        if self._detect_no_progress(events):
            patterns.append("no_progress")
        if self._detect_oscillation(events):
            patterns.append("oscillation")

        if not patterns:
            return None
        
        reasons = [f"Loop pattern detected: {p}" for p in patterns]
        
        # First strike logic could be managed in Soil (e.g. tracking soft strikes) 
        # but for simplicity we pause first, then manual continuation is required.
        action = "PAUSE" if self.cfg.pause_on_soft_loop else "HALT"

        decision = Decision(
            accepted=False,
            action=action,
            reasons=reasons,
            task_id=task_id,
            trace_id=trace_id,
        )
        return decision

    def _detect_repeat_action(self, events: List[Dict[str, Any]]) -> bool:
        sigs = [e['payload_signature'] for e in events if e['payload_signature']]
        if not sigs: return False
        count = Counter(sigs).most_common(1)[0][1]
        return count >= self.cfg.repeat_action_threshold

    def _detect_repeat_failure(self, events: List[Dict[str, Any]]) -> bool:
        sigs = [e['payload_signature'] for e in events if e['event_type'] in ('SIGNAL_RAISED', 'RESULT_EMITTED') and e.get('payload', {}).get('status') == 'failure']
        if not sigs: return False
        count = Counter(sigs).most_common(1)[0][1]
        return count >= self.cfg.repeat_failure_threshold

    def _detect_no_progress(self, events: List[Dict[str, Any]]) -> bool:
        prog = [e['payload_signature'] for e in events if e['event_type'] == 'RESULT_EMITTED']
        if len(prog) < self.cfg.no_progress_threshold:
            return False
        tail = prog[-self.cfg.no_progress_threshold:]
        return len(set(tail)) == 1

    def _detect_oscillation(self, events: List[Dict[str, Any]]) -> bool:
        roles = [e['actor'] for e in events if e['event_type'] == 'TASK_CLAIMED']
        if len(roles) < 2 * self.cfg.oscillation_threshold:
            return False
        tail = roles[-2 * self.cfg.oscillation_threshold:]
        if len(tail) < 4:
            return False
        a, b = tail[0], tail[1]
        if a == b: return False
        expected = [a if i % 2 == 0 else b for i in range(len(tail))]
        return tail == expected
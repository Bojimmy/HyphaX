#!/usr/bin/env python3
"""
Gatekeeper X-Agent (Stub) -> gatekeeper.py

Evaluates PROPOSAL messages for irreversible actions.
Emits a DECISION and records it in Soil.
Currently a stub that approves everything in demo mode.
"""

import os
import sys
from typing import Any, Dict, List, Tuple

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '03_runtime')))
from soil_core import SoilStore

class GatekeeperXAgent:
    def __init__(self, soil: SoilStore, demo_mode: bool = False):
        self.soil = soil
        self.demo_mode = demo_mode
        self.allowed_extensions = {".md", ".txt", ".json", ".csv", ".py"}

    def evaluate_proposal(self, trace_id: str, task_id: str, actor: str, proposal: Dict[str, Any]) -> Tuple[bool, List[str]]:
        """
        Evaluate a proposal against strict physical layer policies.
        Returns (approved, reasons).
        """
        
        reasons = []
        approved = True

        if self.demo_mode:
            return True, ["Demo mode: Auto-approving proposal."]

        # 1. TTL Check
        task = self.soil.get_task(task_id)
        if not task:
            return False, ["Task not found in Soil"]
        if task.get("ttl_remaining", 0) <= 0:
            approved = False
            reasons.append("Task TTL exhausted.")

        action = proposal.get("action", "")
        payload = proposal.get("payload", {})

        # 2. Action Whitelist
        if action not in ["WRITE_FILE", "EXECUTE_TEST", "CRITIC_SCORE"]:
            approved = False
            reasons.append(f"Action '{action}' is not implicitly allowed.")

        # 3. Path and Payload Validation for WRITE_FILE
        if action == "WRITE_FILE":
            target = payload.get("target", "")
            
            # Sub-path bounding
            if not target.startswith("sandbox/"):
                approved = False
                reasons.append(f"Target path '{target}' must be within 'sandbox/' directory.")
            
            if "../" in target or target.startswith("/"):
                approved = False
                reasons.append(f"Target path '{target}' contains illegal traversal characters or absolute paths.")

            # Extension allowlist
            _, ext = os.path.splitext(target)
            if ext.lower() not in self.allowed_extensions:
                approved = False
                reasons.append(f"File extension '{ext}' is not permitted. Allowed: {self.allowed_extensions}")
                
            # Naive content size limit (checking stringified payload)
            if len(str(payload)) > 100 * 1024:  # 100KB limits
                approved = False
                reasons.append("Payload content length exceeds 100KB limit.")

        # Persist the decision to Soil
        self.soil.log_gate_decision(
            trace_id=trace_id,
            task_id=task_id,
            actor=actor,
            proposal=proposal,
            approved=approved,
            reasons=reasons
        )

        return approved, reasons


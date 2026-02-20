#!/usr/bin/env python3
"""
Burst Controller -> burst_controller.py

Implements burst governance.
Prevents 24/7 runaway execution by running N steps, pausing, evaluating stability, and requiring gating.
"""

import os
import sys
import time
from dataclasses import dataclass
from typing import Callable, Any, Dict

sys.path.insert(0, os.path.abspath(os.path.dirname(__file__)))
from soil_core import SoilStore

@dataclass
class DirectorReport:
    steps_executed: int
    loop_detected: bool
    inflight_tasks: int
    system_trust_avg: float
    is_stable: bool

class BurstController:
    def __init__(self, soil: SoilStore, burst_size: int = 5, demo_mode: bool = True):
        self.soil = soil
        self.burst_size = burst_size
        self.demo_mode = demo_mode

    def run_burst(self, step_callback: Callable[[], bool]) -> DirectorReport:
        """
        Executes up to burst_size steps. Returns a health report.
        """
        print(f"\n[BurstController] Initiating burst of {self.burst_size} steps...")
        
        steps_executed = 0
        loop_detected = False

        for i in range(self.burst_size):
            if not step_callback():
                print(f"[BurstController] System indicated halt or no more tasks at step {i+1}")
                break
            
            steps_executed += 1
            
            # Simulated check for looping (in reality we'd invoke the loop detector X-Agent hook here)
            # loop_detected = self._check_global_loops() 
            # if loop_detected: break

        return self._generate_report(steps_executed, loop_detected)

    def _generate_report(self, steps_executed: int, loop_detected: bool) -> DirectorReport:
        agents = self.soil.list_agents()
        
        inflight_tasks = 0
        trust_sum = 0.0
        trust_count = 0

        for a in agents:
            agent_id = a.get("agent_id")
            if agent_id:
                inflight_tasks += self.soil.get_derived_load(agent_id)
                t = self.soil.get_trust("system", agent_id)
                if t is not None:
                    trust_sum += t
                    trust_count += 1
        
        avg_trust = (trust_sum / trust_count) if trust_count > 0 else 0.5
        is_stable = (avg_trust > 0.4) and not loop_detected

        report = DirectorReport(
            steps_executed=steps_executed,
            loop_detected=loop_detected,
            inflight_tasks=inflight_tasks,
            system_trust_avg=avg_trust,
            is_stable=is_stable
        )

        print("\n--- DIRECTOR HEALTH REPORT ---")
        print(f"Steps Executed:   {report.steps_executed}")
        print(f"Inflight Tasks:   {report.inflight_tasks}")
        print(f"Average Trust:    {report.system_trust_avg:.3f}")
        print(f"Loops Detected:   {report.loop_detected}")
        print(f"System Stable:    {report.is_stable}")
        print("------------------------------")
        
        # Log report to Soil event stream
        self.soil.log_event("DIRECTOR_REPORT_EMITTED", "GLOBAL", "BURST", "system", {
            "steps": report.steps_executed,
            "inflight": report.inflight_tasks,
            "trust_avg": report.system_trust_avg,
            "stable": report.is_stable
        })
        
        return report

    def wait_for_gate(self, report: DirectorReport) -> bool:
        """
        Waits for permission to continue the next burst. Allows 
        human operators or stable conditions to gate the execution loop.
        """
        if not report.is_stable:
            print("[BurstController] SYSTEM UNSTABLE. Halting continuous execution. Requires manual intervention.")
            return False

        if self.demo_mode:
            print("[BurstController] Demo Mode active. Auto-approving next burst after 1 second...")
            time.sleep(1)
            return True
        else:
            # Replayability hook for interactive CLI
            user_input = input("[BurstController] System stable. Press [Enter] to continue next burst, or 'q' to quit: ")
            if user_input.strip().lower() == 'q':
                return False
            return True

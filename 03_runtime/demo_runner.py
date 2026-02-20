#!/usr/bin/env python3
"""
Basic CLI Demo Runner.
Proves the unified Soil substrate works (Milestone A).
Replays a set of mocked events to show Tasks state machine, derived load, and event log insertion.
"""

from soil_core import SoilStore
import json

def run_demo():
    print("--- Bootstrapping Soil Substrate ---")
    soil = SoilStore(":memory:") # Use memory DB for demo replay

    # 1. Setup minimal agents
    soil.upsert_agent("BuilderAgent-01", "Builder", ["WRITE_CODE"], enabled=True)
    soil.upsert_agent("CriticAgent-01", "Critic", ["REVIEW_CODE"], enabled=True)

    print("Agents Registered:")
    print(json.dumps(soil.list_agents(), indent=2))

    # 2. Create a Trace and a Task
    trace_id = "TRACE-999"
    task_id = "TASK-001"
    
    print(f"\n--- Creating Task {task_id} ---")
    soil.create_task(task_id, trace_id, "BUILD_FEATURE")
    soil.log_event("TASK_CREATED", trace_id, task_id, "system", {"feature": "login"})
    print("Task State:", soil.get_task(task_id))

    # 3. Derive Load (should be 0)
    print("\nBuilder Load (initial):", soil.get_derived_load("BuilderAgent-01"))

    # 4. Route & Claim event
    print(f"\n--- Claiming Task {task_id} ---")
    soil.update_task_status(task_id, "claimed", agent_id="BuilderAgent-01", role="Builder")
    soil.log_event("TASK_CLAIMED", trace_id, task_id, "BuilderAgent-01", {"action": "accept"}, signature="claim-sig-1")
    
    print("Task State:", soil.get_task(task_id))
    print("Builder Load (after claim):", soil.get_derived_load("BuilderAgent-01"))

    # 5. Work event & Result
    print(f"\n--- Emitting Result for {task_id} ---")
    soil.update_task_status(task_id, "done", artifacts=["artifact_123"])
    soil.log_event("RESULT_EMITTED", trace_id, task_id, "BuilderAgent-01", {"status": "success"}, signature="res-sig-1")
    
    print("Task State:", soil.get_task(task_id))
    print("Builder Load (after done):", soil.get_derived_load("BuilderAgent-01"))

    # 6. Event Query
    print("\n--- Event Log for Task ---")
    events = soil.query_events(task_id)
    for e in events:
        print(f"[{e['event_type']}] actor={e['actor']} sig={e['payload_signature']}")

if __name__ == "__main__":
    run_demo()

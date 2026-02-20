#!/usr/bin/env python3
"""
A2A Client Stub -> a2a_client_stub.py

Simulates an external, independent agent process.
Connects to the Mycorrhizal Orchestrator (colony.py) over HTTP.

Workflow:
1. Register capability
2. Poll for Tasks
3. Claim Task
4. Do "Work"
5. Submit Proposal
"""

import time
import requests
import json

BASE_URL = "http://localhost:8000"
AGENT_ID = "ExternalBuilder-01"

def register():
    print(f"[*] Registering {AGENT_ID} to Orchestrator...")
    try:
        res = requests.post(f"{BASE_URL}/agents/register", json={
            "agent_id": AGENT_ID,
            "role": "Builder",
            "capabilities": ["BUILD_FEATURE"]
        })
        res.raise_for_status()
        print(f"    Success: {res.json()}")
    except Exception as e:
        print(f"    Failed to register: {e}")
        exit(1)

def poll_for_work() -> dict:
    try:
        res = requests.get(f"{BASE_URL}/tasks/poll", params={"agent_id": AGENT_ID})
        if res.status_code == 200:
            return res.json()
    except Exception as e:
        print(f"    Poll failed: {e}")
    return {"task_id": None}

def claim_task(task_id: str):
    print(f"[*] Claiming Task {task_id}...")
    try:
        res = requests.post(f"{BASE_URL}/tasks/{task_id}/claim", json={
            "agent_id": AGENT_ID,
            "role": "Builder"
        })
        res.raise_for_status()
        print("    Claimed successfully.")
        return True
    except Exception as e:
        print(f"    Failed to claim object: {e}")
        return False

def submit_proposal(task_id: str):
    print(f"[*] Submitting PROPOSAL for {task_id}...")
    try:
        payload = {
            "agent_id": AGENT_ID,
            "action": "commit_code",
            "artifact_refs": [f"soil://ext_worker/blob_{int(time.time())}"],
            "payload": {"status": "Work complete."}
        }
        res = requests.post(f"{BASE_URL}/tasks/{task_id}/proposals", json=payload)
        
        # Check if the proposal was rejected by governance
        if res.status_code == 400 or (res.status_code == 200 and res.json().get("status") == "rejected"):
            print(f"    Proposal REJECTED by Governance: {res.json()}")
        elif res.status_code == 200:
            print(f"    Proposal APPROVED. Task Done. {res.json()}")
            
    except Exception as e:
         print(f"    Failed to submit proposal: {e}")

def main():
    register()

    # Create a task to ensure the queue isn't empty for demo
    print("[*] Simulating external system asking Orchestrator for work...")
    requests.post(f"{BASE_URL}/tasks/create", json={
        "capability": "BUILD_FEATURE",
        "payload": {"desc": "build the login button"},
        "budget_cost": 2
    })

    print("[*] Entering A2A worker loop...")
    for _ in range(5):
        task_info = poll_for_work()
        task_id = task_info.get("task_id")
        
        if task_id:
            print(f"\n[!] Received Task Routed to Me: {task_id}")
            if claim_task(task_id):
                print("    > Simulating cognitive work...")
                time.sleep(2)  # Simulate OpenClaw thinking/executing
                submit_proposal(task_id)
        else:
            print("    Polling: No tasks routed to me. Sleeping.")
        
        time.sleep(2)

if __name__ == "__main__":
    main()

#!/usr/bin/env python3
"""
Critic A2A Adapter -> 04_integration/critic_a2a_adapter.py

A peer-review agent that evaluates generated artifacts.
1. Claims `REVIEW` tasks from the Orchestrator.
2. Uses Kimi 2.5 LLM to grade the work natively.
3. Submits a PROPOSAL: CRITIC_SCORE back to the Orchestrator, which TrustScorer consumes.
"""

import os
import time
import requests
import json
from typing import Any

try:
    from dotenv import load_dotenv
    load_dotenv()
except ImportError:
    pass

BASE_URL = "http://localhost:8000"
AGENT_ID = "CriticAgent-01"
HEADERS = {"X-Colony-Auth": "mycorrhizal-secret-token"}

def call_kimi_llm(messages: list) -> str:
    nvidia_key = os.getenv("NVIDIA_API_KEY")
    kimi_key = os.getenv("KIMI_API_KEY")
    
    if nvidia_key:
        try:
            print("    > Critic: Querying Nvidia NIM Kimi...")
            res = requests.post(
                "https://integrate.api.nvidia.com/v1/chat/completions",
                headers={"Authorization": f"Bearer {nvidia_key}"},
                json={"model": "moonshotai/kimi-k2-instruct", "messages": messages, "max_tokens": 1024},
                timeout=15
            )
            if res.status_code == 200:
                return res.json()["choices"][0]["message"]["content"]
            print(f"    > Nvidia NIM failed ({res.status_code}). Falling back to Moonshot API.")
        except Exception as e:
            print(f"    > Nvidia NIM request failed: {e}. Falling back to Moonshot API.")
            
    if kimi_key:
        print("    > Critic: Querying Moonshot API...")
        res = requests.post(
            "https://api.moonshot.cn/v1/chat/completions",
            headers={"Authorization": f"Bearer {kimi_key}"},
            json={"model": "moonshot-v1-8k", "messages": messages, "max_tokens": 1024},
            timeout=15
        )
        res.raise_for_status()
        return res.json()["choices"][0]["message"]["content"]
        
    raise RuntimeError("No valid API keys found for Kimi.")


def register_to_orchestrator():
    print(f"[*] Critic Adapter: Registering {AGENT_ID}...")
    try:
        res = requests.post(f"{BASE_URL}/agents/register", json={
            "agent_id": AGENT_ID,
            "role": "Reviewer",
            "capabilities": ["REVIEW"]
        }, headers=HEADERS)
        res.raise_for_status()
        print("    Success.")
    except Exception as e:
        print(f"    Failed A2A registration: {e}")
        exit(1)

def poll_for_task() -> dict:
    try:
        res = requests.get(f"{BASE_URL}/tasks/poll", params={"agent_id": AGENT_ID}, headers=HEADERS)
        if res.status_code == 200:
            return res.json()
    except:
        pass
    return {"task_id": None}

def run_critic_session(task_id: str, trace_id: str, artifact_ref: str, content: str):
    print(f"\n[!] Critic Session Started for Task: {task_id}")
    
    system_prompt = (
        "You are an expert Reviewer Agent for Mycorrhizal Colony.\n"
        "Your task is to review the provided artifact and evaluate its quality.\n"
        "You must return ONLY a strict JSON payload with the following schema:\n"
        "{\n"
        '  "quality_score": float (0.0 to 1.0),\n'
        '  "severity": float (0.0 to 1.0),\n'
        '  "confidence": float (0.0 to 1.0),\n'
        '  "category": "TEXT",\n'
        '  "reasons": ["reason 1", "reason 2"]\n'
        "}\n"
    )
    
    messages = [
        {"role": "system", "content": system_prompt},
        {"role": "user", "content": f"Review this artifact ({artifact_ref}):\n\n{content}"}
    ]
    
    try:
        response_text = call_kimi_llm(messages)
        
        import re
        json_match = re.search(r'\{.*\}', response_text, re.DOTALL)
        if json_match:
            critic_score = json.loads(json_match.group(0))
            print(f"    > Critic Score Generated: {critic_score}")
        else:
            raise ValueError("No valid JSON found in LLM review")
            
        print(f"    > Adapter: Submitting CRITIC_SCORE to Orchestrator...")
        proposal = {
            "agent_id": AGENT_ID,
            "action": "CRITIC_SCORE",
            "artifact_refs": [artifact_ref],
            "payload": critic_score
        }
        res = requests.post(f"{BASE_URL}/tasks/{task_id}/proposals", json=proposal, headers=HEADERS)
        
        if res.json().get("status") == "approved":
            print("    > Adapter: Critic Score accepted by Gatekeeper.")
        else:
            print("    > Adapter: Critic Score rejected:", res.json())
        
    except Exception as e:
        print(f"    [!] Fatal Critic LLM Error: {e}")
        
    print(f"[!] Session Destroyed for Task: {task_id}")


def main():
    register_to_orchestrator()

    print("[*] Critic Polling loop active...")
    while True:
        task_info = poll_for_task()
        task_id = task_info.get("task_id")
        
        if task_id:
            trace_id = task_info.get("trace_id")
            print(f"    > Found task: {task_id}")
            
            # Claim task
            requests.post(f"{BASE_URL}/tasks/{task_id}/claim", json={"agent_id": AGENT_ID, "role": "Reviewer"}, headers=HEADERS)
            
            payload = task_info.get("payload", {})
            artifact_ref = payload.get("artifact_ref", "sandbox/summary.txt")
            
            try:
                with open(artifact_ref, "r") as f:
                    content = f.read()
            except FileNotFoundError:
                content = "Could not locate artifact file for review."
            
            run_critic_session(task_id, trace_id, artifact_ref, content)
            
            # In real environment, we'd continue polling. For this demo, break after 1 to finish cleanly.
            break
            
        time.sleep(2)

if __name__ == "__main__":
    main()

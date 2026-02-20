#!/usr/bin/env python3
"""
Research Agent (A2A Worker + MCP Client) -> 04_integration/research_agent.py

Simulates an autonomous AI agent capable of structured research.
It marries two protocols:
1. Acts as an A2A Client to the Orchestrator via HTTP (polling tasks, submitting proposals).
2. Acts as an MCP Client locally, executing structured tools against `sandbox_mcp.py`.
3. Ensures perfect trace observability by streaming its tool calls to Soil's `/events/log`.
"""

import os
import sys
import time
import json
import asyncio
import requests

from mcp.client.stdio import stdio_client, get_default_environment, StdioServerParameters
from mcp.client.session import ClientSession

BASE_URL = "http://localhost:8000"
AGENT_ID = "ResearchBot-X"

def register_to_orchestrator():
    print(f"[*] A2A: Registering {AGENT_ID} as Researcher...")
    try:
        res = requests.post(f"{BASE_URL}/agents/register", json={
            "agent_id": AGENT_ID,
            "role": "Researcher",
            "capabilities": ["RESEARCH"]
        })
        res.raise_for_status()
        print("    Success.")
    except Exception as e:
        print(f"    Failed A2A registration: {e}")
        exit(1)

def poll_for_task() -> dict:
    try:
        res = requests.get(f"{BASE_URL}/tasks/poll", params={"agent_id": AGENT_ID})
        if res.status_code == 200:
            return res.json()
    except:
        pass
    return {"task_id": None}

def log_tool_trace(trace_id: str, task_id: str, tool_name: str, args: dict, result: str):
    """Streams the MCP Tool access back to the unified Soil event log!"""
    print(f"[*] A2A: Streaming tool execution trace to Soil...")
    payload = {
        "trace_id": trace_id,
        "task_id": task_id,
        "actor": AGENT_ID,
        "event_type": f"MCP_TOOL_CALL:{tool_name}",
        "payload": {
            "arguments": args,
            "result_preview": result[:100] + "..." if len(result) > 100 else result
        },
        "signature": f"{tool_name}-{hash(json.dumps(args, sort_keys=True))}"
    }
    requests.post(f"{BASE_URL}/events/log", json=payload)

async def perform_research(task_id: str, trace_id: str, target_file: str) -> str:
    """Uses MCP to securely read the sandbox file."""
    server_params = StdioServerParameters(
        command="python3", 
        args=["06_mcp_servers/sandbox_mcp.py"], 
        env=get_default_environment()
    )
    
    print(f"    > MCP: Spinning up local tool server sandbox_mcp.py...")
    
    async with stdio_client(server_params) as (read, write):
        async with ClientSession(read, write) as session:
            await session.initialize()
            
            # The "Autonomous LLM" deciding to use the read_file tool
            tool_args = {"filename": target_file}
            print(f"    > MCP: Calling tool 'read_file' with args {tool_args}...")
            
            result = await session.call_tool("read_file", arguments=tool_args)
            
            if not result.content:
                extracted_data = "Error: Blocked or Empty."
            else:
                extracted_data = result.content[0].text
                
            print(f"    > MCP: Tool result acquired. Logging trace to Soil...")
            log_tool_trace(trace_id, task_id, "read_file", tool_args, extracted_data)
            
            return extracted_data

def submit_proposal(task_id: str, data: str):
    print(f"[*] A2A: Submitting PROPOSAL to Orchestrator...")
    payload = {
        "agent_id": AGENT_ID,
        "action": "publish_research",
        "artifact_refs": [f"soil://research/{task_id}/data"],
        "payload": {
            "synthesis": f"I found the following securely bound data: {data}"
        }
    }
    res = requests.post(f"{BASE_URL}/tasks/{task_id}/proposals", json=payload)
    if res.status_code == 200 and res.json().get("status") == "approved":
        print("    Proposal APPROVED. Task Completed.")
    else:
        print(f"    Proposal REJECTED: {res.text}")

async def main():
    register_to_orchestrator()

    # Create a task to ensure the queue isn't empty for demo
    print("[*] Requesting a RESEARCH task from Orchestrator...")
    requests.post(f"{BASE_URL}/tasks/create", json={
        "capability": "RESEARCH",
        "payload": {"target": "data.txt"},
        "budget_cost": 1
    })

    print("[*] Polling loop...")
    for _ in range(5):
        task_info = poll_for_task()
        task_id = task_info.get("task_id")
        
        if task_id:
            trace_id = task_info.get("trace_id")
            print(f"\n[!] Routed to me: {task_id}")
            
            # Claim
            requests.post(f"{BASE_URL}/tasks/{task_id}/claim", json={"agent_id": AGENT_ID, "role": "Researcher"})
            
            # Work: Invoke MCP subsystem
            research_data = await perform_research(task_id, trace_id, "data.txt")
            
            # Propose
            submit_proposal(task_id, research_data)
            break
            
        time.sleep(2)

if __name__ == "__main__":
    asyncio.run(main())

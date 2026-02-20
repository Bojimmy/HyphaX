#!/usr/bin/env python3
"""
OpenClaw A2A Adapter -> 04_integration/openclaw_a2a_adapter.py

A thin Python worker that act as the execution bridge between OpenClaw and the Orchestrator.
Complies with Phase 3 Constraints:
1. One OpenClaw session per task. Session dies on completion. No cross-trace memory bleed.
2. Adapter intercepts all LLM tool intents, proxies them to MCP, and streams traces to `colony.py`.
3. Adapter normalizes all irreversible LLM intents into strict JSON PROPOSAL schemas.
4. Gatekeeper rejections are fed back into the session context.
"""

import os
import sys
import time
import json
import asyncio
import requests
import re
from typing import Any

try:
    from dotenv import load_dotenv
    load_dotenv()
except ImportError:
    pass

from mcp.client.stdio import stdio_client, get_default_environment, StdioServerParameters
from mcp.client.session import ClientSession

BASE_URL = "http://localhost:8000"
AGENT_ID = "OpenClaw-Executor-01"
HEADERS = {"X-Colony-Auth": "mycorrhizal-secret-token"}

def call_kimi_llm(messages: list) -> str:
    nvidia_key = os.getenv("NVIDIA_API_KEY")
    kimi_key = os.getenv("KIMI_API_KEY")
    
    if nvidia_key:
        try:
            print("    > Adapter: Querying Nvidia NIM Kimi...")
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
        print("    > Adapter: Querying Moonshot API...")
        res = requests.post(
            "https://api.moonshot.cn/v1/chat/completions",
            headers={"Authorization": f"Bearer {kimi_key}"},
            json={"model": "moonshot-v1-8k", "messages": messages, "max_tokens": 1024},
            timeout=15
        )
        res.raise_for_status()
        return res.json()["choices"][0]["message"]["content"]
        
    raise RuntimeError("No valid API keys found for Kimi.")


# --- Orchestrator A2A Methods ---

def register_to_orchestrator():
    print(f"[*] A2A Adapter: Registering {AGENT_ID}...")
    try:
        res = requests.post(f"{BASE_URL}/agents/register", json={
            "agent_id": AGENT_ID,
            "role": "OpenClawExecutor",
            "capabilities": ["RESEARCH", "EXECUTE"]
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

def log_tool_trace(trace_id: str, task_id: str, tool_name: str, args: dict, result: str):
    print(f"[*] Adapter Proxy: Streaming intercepted tool trace to Orchestrator...")
    payload = {
        "trace_id": trace_id,
        "task_id": task_id,
        "actor": AGENT_ID,
        "event_type": f"MCP_TOOL_CALL:{tool_name}",
        "payload": {
            "arguments": args,
            "result_preview": result[:150] + "..." if len(result) > 150 else result
        },
        "signature": f"{tool_name}-{hash(json.dumps(args, sort_keys=True))}"
    }
    requests.post(f"{BASE_URL}/events/log", json=payload, headers=HEADERS)

def submit_proposal(task_id: str, action: str, target: str, content: str) -> dict:
    print(f"[*] Adapter Proxy: Storing artifact in Soil and Normalizing Intent...")
    
    # Target 4: Strict Artifact Abstraction
    art_res = requests.post(f"{BASE_URL}/artifacts/store", json={
        "agent_id": AGENT_ID,
        "content": content,
        "filename_hint": target
    }, headers=HEADERS)
    
    if art_res.status_code != 200:
        return {"status": "rejected", "reason": f"Artifact Store Error: {art_res.text}"}
        
    artifact_ref = art_res.json().get("artifact_ref", "")
    
    proposal = {
        "agent_id": AGENT_ID,
        "action": action,
        "artifact_refs": [artifact_ref],
        "payload": {"target": target}
    }
    
    res = requests.post(f"{BASE_URL}/tasks/{task_id}/proposals", json=proposal, headers=HEADERS)
    return res.json()


# --- Isolated OpenClaw Session Runner ---

async def run_openclaw_session(task_id: str, trace_id: str, task_payload: dict):
    """
    Session Containment: This function represents a single, isolated execution session.
    When this function returns, the session memory is destroyed. No cross-task state.
    """
    print(f"\n[!] Session Started for Task: {task_id}")
    
    system_prompt = (
        "You are an OpenClaw agent acting within a strict Mycorrhizal governed colony.\n"
        "1. You may only access tools via the provided tool interface.\n"
        "2. You may not assume actions have occurred.\n"
        "3. All irreversible actions must be expressed as intent and will be evaluated externally."
    )
    
    # Tool Proxy Enforcement: Instantiate strictly bounded MCP client
    server_params = StdioServerParameters(
        command="python3", 
        args=["06_mcp_servers/sandbox_mcp.py"], 
        env=get_default_environment()
    )
    
    async with stdio_client(server_params) as (read, write):
        async with ClientSession(read, write) as mcp_session:
            await mcp_session.initialize()
            
            print(f"    > Adapter: Initializing Live Kimi 2.5 context...")
            
            system_prompt = (
                "You are an OpenClaw agent acting within a strict Mycorrhizal governed colony.\n"
                "You have access to the following tools:\n"
                "- read_file(filename: str): Reads a file from the sandbox.\n"
                "Your objective is to read 'data.txt', summarize it, and propose a new file with the summary.\n"
                "To propose an irreversible action like writing a file, strictly use the format: PROPOSAL: WRITE_FILE <path> <content>\n"
                "To use a tool, output a JSON block exactly like: {\"tool\": \"read_file\", \"args\": {\"filename\": \"data.txt\"}}\n"
                "You must wait for the environment to return the tool result."
            )
            messages = [{"role": "system", "content": system_prompt}]
            messages.append({"role": "user", "content": "Begin task: " + str(task_payload)})
            
            max_steps = 6
            for step in range(max_steps):
                print(f"    > OpenClaw (Kimi) thinking... (Step {step+1}/{max_steps})")
                try:
                    response_text = call_kimi_llm(messages)
                except Exception as e:
                    print(f"    [!] Fatal LLM Error: {e}")
                    break
                    
                messages.append({"role": "assistant", "content": response_text})
                preview = response_text.replace("\n", " ")[:100]
                print(f"    > OpenClaw Response: {preview}...")
                
                # Check for proposal first
                prop_match = re.search(r'PROPOSAL:\s*WRITE_FILE\s+(\S+)\s+(.+)', response_text, re.DOTALL)
                if prop_match:
                    target_path = prop_match.group(1)
                    content = prop_match.group(2)
                    print(f"    > OpenClaw Intent: Irreversible action WRITE_FILE to '{target_path}'")
                    
                    decision_res = submit_proposal(task_id, "WRITE_FILE", target_path, content)
                    
                    if decision_res.get("status") == "approved":
                        print(f"    > Adapter: Gatekeeper APPROVED. Task marked complete. Killing session.")
                        break
                    else:
                        reject_reason = decision_res.get('reason')
                        print(f"    > Adapter: Gatekeeper REJECTED: {reject_reason}. Feeding back to Context.")
                        messages.append({"role": "user", "content": f"Gatekeeper REJECTED proposal. Reason: {reject_reason}. Try again with a valid path inside 'sandbox/' or valid action."})
                        continue
                
                # Check for tool usage
                tool_match = re.search(r'\{.*"tool".*\}', response_text, re.DOTALL)
                if tool_match:
                    try:
                        tool_call = json.loads(tool_match.group(0))
                        intent_tool = tool_call.get("tool")
                        intent_args = tool_call.get("args", {})
                        
                        if intent_tool == "read_file":
                            print(f"    > OpenClaw Intent: Use tool '{intent_tool}' with args {intent_args}")
                            result = await mcp_session.call_tool(intent_tool, arguments=intent_args)
                            extracted_data = result.content[0].text if result.content else "Error"
                            
                            log_tool_trace(trace_id, task_id, intent_tool, intent_args, extracted_data)
                            messages.append({"role": "user", "content": f"Tool result: {extracted_data}"})
                            continue
                    except Exception as e:
                        messages.append({"role": "user", "content": f"Failed to parse tool JSON: {e}"})
                        continue
                
                # If neither, prompt it to continue
                if step < max_steps - 1:
                    messages.append({"role": "user", "content": "Please continue. Use a tool (JSON format) or submit a PROPOSAL."})
            else:
                print(f"    > Adapter: Maximum steps reached. Task incomplete.")

    print(f"[!] Session Destroyed for Task: {task_id}")


# --- Main Loop ---

async def main():
    register_to_orchestrator()

    # Create MVP flow task 
    print("[*] Requesting the MVP Phase 3 RESEARCH task...")
    requests.post(f"{BASE_URL}/tasks/create", json={
        "capability": "RESEARCH",
        "payload": {"target": "data.txt"},
        "budget_cost": 2,
        "role_hint": "OpenClawExecutor"
    }, headers=HEADERS)

    print("[*] Polling loop active...")
    for _ in range(5):
        task_info = poll_for_task()
        task_id = task_info.get("task_id")
        
        if task_id:
            trace_id = task_info.get("trace_id")
            
            # Claim task
            requests.post(f"{BASE_URL}/tasks/{task_id}/claim", json={"agent_id": AGENT_ID, "role": "OpenClawExecutor"}, headers=HEADERS)
            
            # Execute bounded session
            await run_openclaw_session(task_id, trace_id, task_info.get("payload", {}))
            break
            
        time.sleep(2)

if __name__ == "__main__":
    asyncio.run(main())

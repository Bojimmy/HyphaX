# HydraX Phase 2: Hardened Tooling via MCP (Model Context Protocol)

## The Strategic Goal
Before we attach OpenClaw (the execution hands) in Phase 3, we must give our "brain" agents structured, safe access to the environment. We achieve this by implementing the Model Context Protocol (MCP) layer.

By standardizing tool access via MCP, we ensure that agents (e.g., Research Agent, Analysis Agent) interact with APIs, Data Stores, and the File System through rigorously defined boundaries, rather than unstructured bash commands.

## Architecture: Colony as the Tool Broker

In Phase 1.5, we created the A2A Orchestrator (`colony.py`). In Phase 2, we expand this ecosystem to support Tool capability through MCP.

### Option A: Distributed MCP Servers (Recommended)
Standard third-party MCP servers (e.g., `mcp-server-sqlite`, `mcp-server-filesystem`, `mcp-server-brave-search`) run alongside the Orchestrator. 
The Orchestrator defines which agents are allowed to connect to which MCP servers as part of their `capabilities` in the `agent_registry`.

### Option B: Orchestrator-Hosted MCP Server
`colony.py` acts as an MCP Server itself, exposing specific controlled tools to the A2A agents over SSE (Server-Sent Events) or HTTP. 

**Decision:** We will combine these. We will create a native MCP Client wrapper inside our agent stubs to connect to standard isolated MCP servers (like FileSystem or Search). This proves the A2A agents can think and use structured tools before proposing results to the Orchestrator.

## The Key Components to Build

1. **`02_x_agents/tool_auditor.py` (New X-Agent)**
   - Before an A2A agent is allowed to execute an external tool, it could optionally pass intent through the Orchestrator. However, MCP natively handles tool boundaries. We will rely on MCP's strict schema definitions, but log tool usage into the `SoilStore` event log to maintain perfect replayability.

2. **The Research Agent (`04_integration/research_agent.py`)**
   - An evolution of the `a2a_client_stub.py`. 
   - Connects to the A2A Orchestrator to claim tasks (e.g., type: `RESEARCH`).
   - Acts as an **MCP Client**, connecting to a local MCP Server (e.g., Web Search or Filesystem) to gather data.
   - Formats the data into a thin `<artifact>` and proposes it to the Orchestrator.

3. **Tool Servers (`06_mcp_servers/`)**
   - We will configure a safe bounded environment for the MCP servers to run (e.g., a scratch directory for the FileSystem server).

## Step-by-Step Implementation

1. **Setup MCP Environment**: Integrate an open-source MCP server (e.g., standard filesystem MCP server restricted to a specific `/sandbox` folder).
2. **Build `research_agent.py`**: Upgrade our A2A client to include an LLM loop (using an AI API or mock LLM) that consumes the MCP tool schema and autonomously calls the tool to satisfy its routed task.
3. **Trace Logging**: Ensure that the `research_agent.py` forwards its MCP tool invocation events to the Orchestrator's new `/events/log` endpoint so Soil captures the full tool trace.
4. **Validation Test**: Create a task "Summarize the contents of /sandbox/data.txt". Route to the Research Agent -> Agent uses MCP FileSystem tool -> Reads file -> Submits `PROPOSAL` -> Gatekeeper approves -> Done.

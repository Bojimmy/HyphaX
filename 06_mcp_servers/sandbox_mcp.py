#!/usr/bin/env python3
"""
Simple Filesystem MCP Server -> 06_mcp_servers/sandbox_mcp.py

Exposes basic file reading capabilities strictly bounded to the `sandbox/` directory.
Communicates via standard input/output (stdio) natively supported by MCP clients.
"""

import os
import sys
import asyncio
from typing import Any
from mcp.server import Server
from mcp.server.stdio import stdio_server
import mcp.types as types

app = Server("sandbox-filesystem")

# Enforce Security Boundary
SANDBOX_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', 'sandbox'))

def _get_safe_path(filename: str) -> str:
    """Ensures the requested file resolves inside the sandbox directory."""
    target_path = os.path.abspath(os.path.join(SANDBOX_DIR, filename))
    if not target_path.startswith(SANDBOX_DIR):
        raise ValueError(f"Access Denied: Path '{filename}' attempts to escape the sandbox.")
    return target_path

@app.list_tools()
async def list_tools() -> list[types.Tool]:
    """Provide the schema for tools available to the MCP Client."""
    return [
        types.Tool(
            name="read_file",
            description="Reads the content of a file located within the restricted sandbox.",
            inputSchema={
                "type": "object",
                "properties": {
                    "filename": {
                        "type": "string",
                        "description": "Name of the file to read (e.g., 'data.txt')"
                    }
                },
                "required": ["filename"]
            }
        ),
        types.Tool(
            name="list_sandbox",
            description="Lists all files available in the restricted sandbox.",
            inputSchema={
                "type": "object",
                "properties": {}
            }
        )
    ]

@app.call_tool()
async def call_tool(name: str, arguments: dict[str, Any]) -> list[types.TextContent]:
    """Execute the requested tool."""
    
    if name == "list_sandbox":
        try:
            files = os.listdir(SANDBOX_DIR)
            content = "Sandbox contents:\n" + "\n".join(f"- {f}" for f in files)
            return [types.TextContent(type="text", text=content)]
        except Exception as e:
            return [types.TextContent(type="text", text=f"Error listing sandbox: {str(e)}")]

    elif name == "read_file":
        filename = arguments.get("filename")
        if not filename:
            return [types.TextContent(type="text", text="Error: filename argument is required.")]
            
        try:
            safe_path = _get_safe_path(filename)
            with open(safe_path, 'r', encoding='utf-8') as f:
                content = f.read()
            return [types.TextContent(type="text", text=content)]
        except Exception as e:
            return [types.TextContent(type="text", text=f"Error reading file '{filename}': {str(e)}")]
            
    else:
        raise ValueError(f"Unknown tool: {name}")

async def main():
    print(f"Starting Sandbox MCP Server bounded to: {SANDBOX_DIR}", file=sys.stderr)
    # stdio_server() yields (read_stream, write_stream)
    async with stdio_server() as (read_stream, write_stream):
        await app.run(read_stream, write_stream, app.create_initialization_options())

if __name__ == "__main__":
    asyncio.run(main())

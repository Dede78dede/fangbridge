"""FangBridge Plugin System — external agent integration via MCP protocol.

Plugins are MCP-compatible servers that register with FangBridge.
Each plugin exposes tools via JSON-RPC, discovered automatically.

Plugin structure:
  ~/.deepseek/plugins/
    my_plugin/
      plugin.json   — metadata (name, description, tools)
      server.py     — MCP server entry point
"""
from __future__ import annotations

import glob
import json
import os
import subprocess
from dataclasses import dataclass, field
from typing import Any

PLUGIN_DIR = os.path.expanduser("~/.deepseek/plugins")


@dataclass
class Plugin:
    """A registered plugin with its tools."""
    name: str
    description: str = ""
    path: str = ""
    tools: list[dict[str, Any]] = field(default_factory=list)
    enabled: bool = True

    def call(self, tool_name: str, args: dict[str, Any] | None = None) -> dict[str, Any]:
        """Call a tool on this plugin via subprocess."""
        server_path = os.path.join(self.path, "server.py")
        if not os.path.exists(server_path):
            return {"error": f"Plugin server not found: {server_path}"}

        req = json.dumps({
            "jsonrpc": "2.0", "id": 1, "method": "tools/call",
            "params": {"name": tool_name, "arguments": args or {}}
        }) + "\n"

        try:
            r = subprocess.run(["python3", server_path], input=req,
                              capture_output=True, text=True, timeout=30)
            for line in r.stdout.strip().split("\n"):
                if line.startswith("{"):
                    return json.loads(line)
            return {"error": r.stderr[:200]}
        except subprocess.TimeoutExpired:
            return {"error": "Plugin timeout"}
        except Exception as e:
            return {"error": str(e)}


class PluginManager:
    """Discover, register, and manage plugins."""

    def __init__(self) -> None:
        self.plugins: dict[str, Plugin] = {}
        self._discover()

    def _discover(self) -> None:
        """Scan PLUGIN_DIR for plugin.json files."""
        os.makedirs(PLUGIN_DIR, exist_ok=True)
        for plugin_json in glob.glob(f"{PLUGIN_DIR}/*/plugin.json"):
            try:
                with open(plugin_json) as f:
                    meta = json.load(f)
                name = meta.get("name", os.path.basename(os.path.dirname(plugin_json)))
                self.plugins[name] = Plugin(
                    name=name,
                    description=meta.get("description", ""),
                    path=os.path.dirname(plugin_json),
                    tools=meta.get("tools", []),
                    enabled=meta.get("enabled", True),
                )
            except (json.JSONDecodeError, KeyError):
                pass

    def register(self, name: str, path: str, tools: list[dict[str, Any]],
                 description: str = "") -> Plugin:
        """Register a new plugin programmatically."""
        plugin = Plugin(name=name, description=description, path=path, tools=tools)
        self.plugins[name] = plugin
        # Save plugin.json
        os.makedirs(os.path.join(path), exist_ok=True)
        with open(os.path.join(path, "plugin.json"), "w") as f:
            json.dump({
                "name": name, "description": description,
                "tools": tools, "enabled": True
            }, f, indent=2)
        return plugin

    def list_plugins(self) -> list[dict[str, Any]]:
        """List all registered plugins."""
        return [
            {"name": p.name, "description": p.description,
             "tools": len(p.tools), "enabled": p.enabled}
            for p in self.plugins.values()
        ]

    def get(self, name: str) -> Plugin | None:
        return self.plugins.get(name)

    def call(self, plugin_name: str, tool_name: str,
             args: dict[str, Any] | None = None) -> dict[str, Any]:
        """Call a tool on a specific plugin."""
        plugin = self.plugins.get(plugin_name)
        if not plugin:
            return {"error": f"Plugin not found: {plugin_name}"}
        if not plugin.enabled:
            return {"error": f"Plugin disabled: {plugin_name}"}
        return plugin.call(tool_name, args)


# Singleton
_manager: PluginManager | None = None


def get_plugin_manager() -> PluginManager:
    global _manager
    if _manager is None:
        _manager = PluginManager()
    return _manager

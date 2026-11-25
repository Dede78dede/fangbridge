# mypy: ignore-errors
"""FangBridge Textual TUI — interactive terminal dashboard.

Widgets: Header, Sidebar, Content area, Footer.
Navigate with Tab/Enter. Updates every 5s via set_interval.
"""
from __future__ import annotations
import os, sys, asyncio, time, json

SRC = os.path.expanduser("~/.deepseek/src")
sys.path.insert(0, SRC)

from textual.app import App, ComposeResult
from textual.widgets import Header, Footer, Static, Button, Input, RichLog
from textual.containers import Horizontal, Vertical, Container
from textual.reactive import reactive
from textual.binding import Binding


class DashboardWidget(Static):
    """Live system status display."""
    def on_mount(self):
        self.set_interval(5, self.refresh_status)
    
    async def refresh_status(self):
        try:
            from fangbridge.cli.tui import TUIBridge
            from fangbridge.core.gateway import LLMGateway
            from fangbridge.core.semantic_cache import get_cache
            tui = TUIBridge()
            s = await tui.status()
            h = await tui.health()
            gw = LLMGateway()
            cache = get_cache()
            cs = cache.stats()
            self.update(
                f"[bold cyan]System Status[/bold cyan]\n\n"
                f"Version:  [green]{s.get('version', '?')}[/green]\n"
                f"MCP:      [green]{h.get('mcp_servers', '?')} servers[/green]\n"
                f"RAM Free: [green]{h.get('ram_free_mb', '?')} MB[/green]\n"
                f"Gateway:  [yellow]{gw._best_free()}[/yellow]\n"
                f"Cache:    {cs['entries']} entries, {cs['total_hits']} hits\n"
                f"Failures: [red]{gw._failures}[/red]"
            )
        except Exception as e:
            self.update(f"[red]Error: {e}[/red]")


class MemoryWidget(Static):
    """Memory tier display."""
    def on_mount(self):
        self.set_interval(10, self.refresh_memory)
    
    async def refresh_memory(self):
        try:
            from fangbridge.core.memory_tiers import get_tiered_memory
            mem = get_tiered_memory()
            s = mem.stats()
            self.update(
                f"[bold cyan]Memory Tiers[/bold cyan]\n\n"
                f"L0 Raw:      [green]{s['l0_raw']}[/green]\n"
                f"L1 Atomic:   [green]{s['l1_atomic']}[/green]\n"
                f"L2 Scenario: [yellow]{s['l2_scenario']}[/yellow]\n"
                f"L3 Profile:  [yellow]{s['l3_profile']}[/yellow]"
            )
        except Exception as e:
            self.update(f"[red]Error: {e}[/red]")


class ChatWidget(Static):
    """Chat interface."""
    input_text = reactive("")
    
    def compose(self):
        yield Static("[bold cyan]Chat[/bold cyan]\nType below and press Ctrl+Enter to send")
        yield Input(placeholder="Ask FangBridge...", id="chat-input")
        yield RichLog(id="chat-log", max_lines=50, auto_scroll=True)
    
    async def on_input_submitted(self, event: Input.Submitted):
        prompt = event.value.strip()
        if not prompt:
            return
        log = self.query_one("#chat-log", RichLog)
        inp = self.query_one("#chat-input", Input)
        inp.value = ""
        log.write(f"[bold]You:[/bold] {prompt}")
        try:
            from fangbridge.core.gateway import LLMGateway
            gw = LLMGateway()
            result = await gw.call(prompt)
            text = result.get("text", "No response") if result else "Error"
            provider = result.get("provider", "?") if result else "?"
            cached = result.get("cached", False) if result else False
            tag = f" (cached)" if cached else ""
            log.write(f"[bold green]{provider}{tag}:[/bold green] {text[:500]}")
        except Exception as e:
            log.write(f"[red]Error: {e}[/red]")



class DebateWidget(Static):
    """Debate interface."""
    def compose(self):
        yield Static("[bold cyan]Multi-Agent Debate[/bold cyan]")
        yield Input(placeholder="Topic to debate...", id="debate-topic")
        yield Button("Start Debate", id="debate-start")
        yield RichLog(id="debate-log", max_lines=30, auto_scroll=True)
    
    async def on_button_pressed(self, event: Button.Pressed):
        if event.button.id != "debate-start":
            return
        topic = self.query_one("#debate-topic", Input).value.strip()
        if not topic:
            return
        log = self.query_one("#debate-log", RichLog)
        log.write(f"[bold yellow]Debating: {topic}...[/bold yellow]")
        try:
            from fangbridge.patterns.debate import DebateChain
            chain = DebateChain(rounds=2)
            result = await chain.run(topic)
            for h in result.get("history", []):
                side = "green" if h["agent"] == "proponent" else "red"
                log.write(f"[bold {side}]{h['agent'].upper()}:[/bold {side}] {h['argument'][:300]}")
            log.write(f"[bold cyan]VERDICT:[/bold cyan] {result.get('verdict', 'N/A')[:500]}")
        except Exception as e:
            log.write(f"[red]Error: {e}[/red]")


class FangBridgeTUI(App):
    """Main Textual application."""
    
    CSS = """
    Screen { layout: horizontal; }
    #sidebar { width: 20; background: $surface; border-right: solid $primary; padding: 1; }
    #sidebar Button { width: 100%; margin-bottom: 1; }
    #content { padding: 1; }
    #content Static { height: auto; }
    #chat-input { dock: bottom; margin-top: 1; }
    .hidden { display: none; }
    """
    
    BINDINGS = [
        Binding("q", "quit", "Quit"),
        Binding("1", "show_dashboard", "Dashboard"),
        Binding("2", "show_chat", "Chat"),
        Binding("3", "show_memory", "Memory"),
        Binding("4", "show_debate", "Debate"),
    ]
    
    def compose(self):
        with Horizontal():
            with Vertical(id="sidebar"):
                yield Button("Dashboard", id="btn-dash")
                yield Button("Chat", id="btn-chat")
                yield Button("Memory", id="btn-mem")
                yield Button("Debate", id="btn-deb")
                yield Button("Quit", id="btn-quit")
            with Container(id="content"):
                yield DashboardWidget(id="dash-view")
                yield ChatWidget(id="chat-view")
                yield MemoryWidget(id="mem-view")
                yield DebateWidget(id="deb-view")
    
    def on_mount(self):
        self.show_dashboard()
    
    def on_button_pressed(self, event: Button.Pressed):
        btn_id = event.button.id
        if btn_id == "btn-dash":
            self.show_dashboard()
        elif btn_id == "btn-chat":
            self.show_chat()
        elif btn_id == "btn-mem":
            self.show_memory()
        elif btn_id == "btn-deb":
            self.show_debate()
        elif btn_id == "btn-quit":
            self.exit()
    
    def action_show_dashboard(self):
        self.show_dashboard()
    
    def action_show_chat(self):
        self.show_chat()
    
    def action_show_memory(self):
        self.show_memory()
    
    def action_show_debate(self):
        self.show_debate()
    
    def show_dashboard(self):
        self._show("dash-view")
    
    def show_chat(self):
        self._show("chat-view")
    
    def show_memory(self):
        self._show("mem-view")
    
    def show_debate(self):
        self._show("deb-view")
    
    def _show(self, view_id: str):
        for wid in ["dash-view", "chat-view", "mem-view", "deb-view"]:
            w = self.query_one(f"#{wid}")
            w.display = (wid == view_id)


def main():
    app = FangBridgeTUI()
    app.run()

if __name__ == "__main__":
    main()

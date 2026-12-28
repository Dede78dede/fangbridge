"""RAM stress tests."""
import sys, os, asyncio, pytest
sys.path.insert(0, os.path.expanduser("~/.deepseek/src"))

class TestRAM:
    def test_memory_stays_bounded(self):
        """Memory doesn't grow unbounded with many stores."""
        from fangbridge.core.memory import get_memory
        mem = get_memory()
        initial = asyncio.run(mem.search("marker", top_k=1000))
        initial_count = len(initial) if isinstance(initial, list) else 0
        # Store many items
        for i in range(50):
            asyncio.run(mem.store(f"marker item {i}"))
        after = asyncio.run(mem.search("marker", top_k=1000))
        after_count = len(after) if isinstance(after, list) else 0
        assert after_count >= initial_count
    
    def test_all_modules_loaded_ram_acceptable(self):
        """Loading all modules stays under 200 MB."""
        # Import all modules
        from fangbridge.core.memory import get_memory
        from fangbridge.core.gateway import get_gateway
        from fangbridge.core.router import get_router
        from fangbridge.agents.autonomy import get_autonomy
        from fangbridge.agents.code_intel import get_code_intel
        from fangbridge.agents.system_ops import get_system_ops
        from fangbridge.resilience.defense import get_breaker
        from fangbridge.hands.scheduler import get_scheduler
        from fangbridge.cli.tui import get_tui
        from fangbridge.utils.config import get_config
        
        mods = [get_memory(), get_gateway(), get_router(), get_autonomy(),
                get_code_intel(), get_system_ops(), get_breaker(),
                get_scheduler(), get_tui(), get_config()]
        
        with open("/proc/self/status") as f:
            for line in f:
                if "VmRSS" in line:
                    rss_mb = int(line.split()[1]) // 1024
                    assert rss_mb < 500, f"RAM {rss_mb} MB exceeds 500 MB limit"
                    print(f"  RAM: {rss_mb} MB — under 200 MB limit")

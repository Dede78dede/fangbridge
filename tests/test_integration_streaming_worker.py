"""V7.4.0 Sprint 2 — Test: Streaming + Worker."""
import sys, os, asyncio, pytest
sys.path.insert(0, "src")

class TestStreaming:
    def test_stream_endpoint_exists(self):
        from fangbridge.webui.server import app
        routes = [r.path for r in app.routes if hasattr(r, 'path')]
        assert '/api/chat/stream' in routes
    
    def test_stream_import(self):
        from fastapi.responses import StreamingResponse
        assert StreamingResponse is not None

class TestWorker:
    def test_worker_start(self):
        from fangbridge.core.work import WorkDispatcher, WorkItem
        dp = WorkDispatcher()
        w = WorkItem(id="worker_test", task="background task")
        dp.submit(w)
        dp.start_worker(interval=0.5)
        import time
        time.sleep(1)
        s = dp.status()
        assert isinstance(s, dict)
    
    def test_worker_thread_alive(self):
        from fangbridge.core.work import WorkDispatcher
        dp = WorkDispatcher()
        dp.start_worker(interval=10)
        assert hasattr(dp, '_worker_thread')
        assert dp._worker_thread.is_alive()

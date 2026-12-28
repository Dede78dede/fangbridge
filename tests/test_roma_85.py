import sys, os, asyncio, pytest
sys.path.insert(0, "src")
class TestRoma85:
    def test_roma_init(self):
        from fangbridge.patterns.roma import ROMAChain
        c = ROMAChain()
        assert c is not None
    
    def test_roma_has_run(self):
        from fangbridge.patterns.roma import ROMAChain
        c = ROMAChain()
        assert hasattr(c, "run")
    
    def test_roma_task_node(self):
        from fangbridge.patterns.roma import TaskNode
        node = TaskNode(task="test task")
        assert node.task == "test task"
        assert node.is_leaf()
        assert len(node.children) == 0

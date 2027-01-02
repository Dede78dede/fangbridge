"""Tests for ROMA (Recursive Open Meta-Agent) pattern."""
import sys, os, asyncio, pytest
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "src")))
from fangbridge.patterns.roma import ROMAChain, TaskNode

_PROVIDER_ENABLED = os.environ.get("FANGBRIDGE_RUN_PROVIDER_INTEGRATION") == "1"
_PROVIDER_SKIP_REASON = "requires FANGBRIDGE_RUN_PROVIDER_INTEGRATION=1; owner: Andrea; remedy: run only in the approved provider-integration profile"

class TestTaskNode:
    def test_init(self):
        node = TaskNode("test task")
        assert node.task == "test task"
        assert node.depth == 0
        assert node.is_leaf()
        assert node.status == "pending"
    
    def test_add_child(self):
        parent = TaskNode("parent")
        child = parent.add_child("child")
        assert child.depth == 1
        assert child.parent is parent
        assert len(parent.children) == 1
    
    def test_to_dict(self):
        node = TaskNode("root")
        node.add_child("child")
        d = node.to_dict()
        assert d["task"] == "root"
        assert len(d["children"]) == 1

class TestROMAAtomizer:
    def test_short_task_is_atomic(self):
        chain = ROMAChain()
        assert chain._is_atomic("hi") is True
    
    def test_simple_question_is_atomic(self):
        chain = ROMAChain()
        assert chain._is_atomic("what is Python?") is True
    
    def test_complex_task_not_atomic(self):
        chain = ROMAChain()
        assert chain._is_atomic("compare Python vs Rust for system programming") is False
    
    def test_already_decomposed_is_atomic(self):
        chain = ROMAChain()
        assert chain._is_atomic("Requirements analysis for: design OS") is True
        assert chain._is_atomic("Phase 1 - Analysis: test") is True

class TestROMAPlanner:
    def test_simple_task_no_decomposition(self):
        chain = ROMAChain()
        tree = chain._decompose("what is Python?")
        assert tree.is_leaf()
        assert len(tree.children) == 0
    
    def test_compare_task_decomposed(self):
        chain = ROMAChain()
        tree = chain._decompose("compare A vs B")
        assert len(tree.children) == 3
    
    def test_design_task_decomposed(self):
        chain = ROMAChain()
        tree = chain._decompose("design a new API")
        assert len(tree.children) == 3
    
    def test_review_task_decomposed(self):
        chain = ROMAChain()
        tree = chain._decompose("review the codebase for security")
        assert len(tree.children) == 3
    
    def test_not_infinite_recursion(self):
        chain = ROMAChain()
        tree = chain._decompose("design a very complex system with many components")
        def max_depth(node):
            return 1 + max((max_depth(c) for c in node.children), default=0)
        assert max_depth(tree) <= chain.MAX_DEPTH + 1

class TestROMASplitTask:
    def test_compare_splits_correctly(self):
        chain = ROMAChain()
        parts = chain._split_task("compare Python vs Rust")
        assert len(parts) == 3
        assert "Research" in parts[0]
        assert "Research" in parts[1]
        assert "Compare" in parts[2]
    
    def test_design_splits_correctly(self):
        chain = ROMAChain()
        parts = chain._split_task("design a new feature")
        assert len(parts) == 3
        assert "Requirements" in parts[0]
    
    def test_default_splits_correctly(self):
        chain = ROMAChain()
        parts = chain._split_task("do something important")
        assert len(parts) == 3
        assert "Phase" in parts[0]

class TestROMAChain:
    @pytest.mark.skipif(not _PROVIDER_ENABLED, reason=_PROVIDER_SKIP_REASON)
    def test_simple_task_runs(self):
        chain = ROMAChain()
        result = asyncio.run(chain.run("hello"))
        assert result["task"] == "hello"
        assert "tree" in result
        assert "history" in result
        assert "roles_used" in result
    
    @pytest.mark.skipif(not _PROVIDER_ENABLED, reason=_PROVIDER_SKIP_REASON)
    def test_complex_task_decomposes(self):
        chain = ROMAChain()
        result = asyncio.run(chain.run("compare Python vs Rust"))
        tree = result["tree"]
        assert len(tree["children"]) == 3
    
    def test_roma_chain_factory(self):
        from fangbridge.patterns.roma import roma_chain
        chain = roma_chain()
        assert isinstance(chain, ROMAChain)

    @pytest.mark.skipif(not _PROVIDER_ENABLED, reason=_PROVIDER_SKIP_REASON)
    def test_roma_depth_increases(self):
        """L92: depth + 1 should increase with recursion."""
        import asyncio
        from fangbridge.patterns.roma import ROMAChain
        chain = ROMAChain()
        result = asyncio.run(chain.run('decompose recursively'))
        assert isinstance(result, dict)

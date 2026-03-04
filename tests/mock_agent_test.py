import sys
import os
import json
import unittest
from unittest.mock import MagicMock, patch

# Add project root to path
sys.path.append(os.getcwd())

from backend.agent import build_workflow, AgentState

class TestAgentOrchestration(unittest.TestCase):
    
    def setUp(self):
        # Mock LLM to avoid API requirements
        self.mock_llm = MagicMock()
        self.mock_llm.invoke.return_value.content = ""
        
    @patch('backend.agent.ChatGroq')
    def test_workflow_compilation(self, mock_groq):
        """Verify that the graph compiles and can be instantiated."""
        try:
            app = build_workflow()
            self.assertIsNotNone(app)
            print("[PASS] Workflow compilation")
        except Exception as e:
            self.fail(f"Workflow compilation failed: {e}")

    @patch('backend.agent.get_llm')
    def test_planner_node_logic(self, mock_get_llm):
        """Verify planner node correctly splits text into steps."""
        mock_llm = MagicMock()
        mock_llm.invoke.return_value.content = "Step 1: Search text\nStep 2: Run SQL"
        mock_get_llm.return_value = mock_llm
        
        from backend.agent import planner_node
        state = {"query": "test query", "plan": [], "tasks_completed": []}
        result = planner_node(state)
        
        self.assertEqual(len(result['plan']), 2)
        self.assertIn("Step 1:", result['plan'][0])
        print("[PASS] Planner node logic")

    def test_router_node_routing(self):
        """Verify routing logic based on keywords."""
        from backend.agent import router_node
        
        # Test Search routing
        state = {"plan": ["Step 1: find details", "Step 2: stats"], "tasks_completed": []}
        self.assertEqual(router_node(state), "retrieve")
        
        # Test SQL routing
        state = {"plan": ["Step 1: find details", "Step 2: sql data"], "tasks_completed": ["Step 1"]}
        self.assertEqual(router_node(state), "sql")
        
        # Test End routing
        state = {"plan": ["Step 1"], "tasks_completed": ["Step 1"]}
        self.assertEqual(router_node(state), "format")
        print("[PASS] Router node routing")

    @patch('backend.agent.get_llm')
    @patch('backend.agent.retrieve_semantic')
    def test_execution_node_flow(self, mock_retrieve, mock_get_llm):
        """Verify execution node calls the right tools."""
        mock_llm = MagicMock()
        mock_llm.invoke.return_value.content = json.dumps({"tool": "retrieve_semantic", "params": {"query": "test"}})
        mock_get_llm.return_value = mock_llm
        mock_retrieve.return_value = [{"content": "found", "metadata": {"page": 1}}]
        
        from backend.agent import execution_node
        state = {
            "query": "test", 
            "plan": ["Step 1: search"], 
            "tasks_completed": [], 
            "intermediate_steps": []
        }
        result = execution_node(state)
        
        self.assertEqual(len(result['intermediate_steps']), 1)
        self.assertEqual(result['intermediate_steps'][0]['result'][0]['content'], "found")
        print("[PASS] Execution node flow")

if __name__ == "__main__":
    unittest.main()

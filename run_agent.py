import sys
import os
import json
from dotenv import load_dotenv

# Add project root to path
sys.path.append(os.getcwd())

from backend.agent import build_workflow

def run_query(query: str):
    load_dotenv()
    if not os.getenv("GROQ_API_KEY") or os.getenv("GROQ_API_KEY") == "your_groq_api_key_here":
        print("\n[!] ERROR: Please set your GROQ_API_KEY in the .env file first.")
        return

    print(f"\n>>> Querying: {query}")
    app = build_workflow()
    
    initial_state = {
        "query": query,
        "plan": [],
        "tasks_completed": [],
        "context": [],
        "intermediate_steps": [],
        "verification_results": [],
        "final_response": {},
        "error": ""
    }
    
    config = {"recursion_limit": 20}
    
    try:
        # Use .stream for incremental updates OR .invoke for final result
        result = app.invoke(initial_state, config=config)
        
        print("\n=== FINAL RESPONSE ===")
        print(json.dumps(result['final_response'], indent=2))
        
        if result['error']:
            print(f"\n[!] Errors encountered: {result['error']}")
            
    except Exception as e:
        print(f"\n[!] Workflow failed: {e}")

if __name__ == "__main__":
    test_query = "What is the regional distribution of firms in Dublin and Cork, and what is the estimated revenue of the sector?"
    run_query(test_query)

import sys
import os
import json

# Add project root to path to import backend
sys.path.append(os.getcwd())

from backend.tools import retrieve_semantic, query_structured_db, calculate_cagr

def test_tools():
    print("--- Testing Tools ---")
    
    # 1. Test Semantic Retrieval
    try:
        print("\n[1] Testing retrieve_semantic...")
        results = retrieve_semantic("How many firms are in Dublin?")
        print(f"Success: Found {len(results)} results.")
        if results:
            print(f"Top Result Metadata: {results[0]['metadata']}")
    except Exception as e:
        print(f"Failed retrieve_semantic: {e}")

    # 2. Test SQL Query
    try:
        print("\n[2] Testing query_structured_db...")
        # Querying the table created in previous phase
        sql = "SELECT * FROM regional_distribution WHERE region = 'Dublin'"
        rows = query_structured_db(sql)
        print(f"Success: Found {len(rows)} rows for Dublin.")
        print(f"Data: {rows}")
    except Exception as e:
        print(f"Failed query_structured_db: {e}")

    # 3. Test Math Tool
    try:
        print("\n[3] Testing calculate_cagr...")
        # Example: 100 to 200 over 5 years
        res = calculate_cagr(100.0, 200.0, 5)
        print(f"Success: CAGR is {res:.4%} (expected ~14.87%)")
    except Exception as e:
        print(f"Failed calculate_cagr: {e}")

if __name__ == "__main__":
    test_tools()

import sys
import os
sys.path.append(os.getcwd())
import logging
from backend.tools import retrieve_semantic, query_structured_db, calculate_cagr

# Quiet down logs for validation script
logging.getLogger("tools").setLevel(logging.INFO)

def validate_all():
    print("=== TOOL VALIDATION REPORT ===")
    
    # 1. Semantic Tool Validation
    print("\n1. Semantic Search (Qdrant):")
    try:
        res = retrieve_semantic("Dublin", k=1)
        if len(res) > 0 and 'content' in res[0]:
            print("   [PASS] Successfully retrieved chunks.")
        else:
            print("   [FAIL] Retrieval returned empty or malformed data.")
    except Exception as e:
        print(f"   [FAIL] Exception: {e}")

    # 2. SQL Tool Validation
    print("\n2. SQL Execution (SQLite):")
    try:
        sql = "SELECT * FROM regional_distribution LIMIT 1"
        res = query_structured_db(sql)
        if len(res) > 0 and 'region' in res[0]:
            print(f"   [PASS] Query successful. Result: {res[0]}")
        else:
            print("   [FAIL] SQL query returned no data.")
    except Exception as e:
        print(f"   [FAIL] Exception: {e}")

    # 3. Math Tool Validation
    print("\n3. Math Operation (CAGR):")
    try:
        res = calculate_cagr(100, 150, 3)
        if round(res, 4) == 0.1447: # (1.5^(1/3)) - 1
            print(f"   [PASS] CAGR calculation correct: {res:.4%}")
        else:
            print(f"   [FAIL] CAGR logic mismatch. Got {res}")
    except Exception as e:
        print(f"   [FAIL] Exception: {e}")

    # 4. Error Handling & Logging
    print("\n4. Error Handling (Negative Tests):")
    try:
        print("   Testing invalid SQL...")
        query_structured_db("SELECT * FROM non_existent_table")
        print("   [FAIL] SQL tool did not raise error for missing table.")
    except Exception:
        print("   [PASS] SQL tool correctly raised error for invalid table.")

    try:
        print("   Testing invalid CAGR (zero start value)...")
        calculate_cagr(0, 100, 5)
        print("   [FAIL] Math tool did not raise error for zero start value.")
    except Exception:
        print("   [PASS] Math tool correctly raised error for math constraints.")

    # 5. Log Verification
    print("\n5. Log Persistence:")
    if os.path.exists("logs/tools.log"):
        size = os.path.getsize("logs/tools.log")
        print(f"   [PASS] tools.log exists ({size} bytes).")
    else:
        print("   [FAIL] tools.log missing.")

if __name__ == "__main__":
    validate_all()

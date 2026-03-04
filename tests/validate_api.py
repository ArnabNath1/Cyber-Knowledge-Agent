import sys, os
sys.path.append(os.getcwd())
import requests
import json

BASE_URL = "http://127.0.0.1:8000"

def test_health():
    print("[1] Health Check:")
    res = requests.get(f"{BASE_URL}/health")
    j = res.json()
    assert res.status_code == 200
    assert j["status"] == "healthy"
    print(f"    PASS - Status: {j['status']}")

def test_query_semantic():
    print("[2] POST /query - Semantic:")
    payload = {"question": "What is the Gross Value Added of the cyber security sector in Ireland?"}
    res = requests.post(f"{BASE_URL}/query", json=payload, timeout=60)
    assert res.status_code == 200
    j = res.json()
    assert j.get("answer"), "Missing 'answer' field"
    assert j.get("execution_trace"), "Missing 'execution_trace' field"
    print(f"    PASS - Answer snippet: {j['answer'][:100]}...")
    print(f"    Steps taken: {j['execution_trace']['steps_taken']}")
    print(f"    Duration: {j['execution_trace']['duration_seconds']}s")

def test_query_sql():
    print("[3] POST /query - SQL:")
    payload = {"question": "How many firms are registered in Dublin according to the data?"}
    res = requests.post(f"{BASE_URL}/query", json=payload, timeout=60)
    assert res.status_code == 200
    j = res.json()
    assert j.get("answer"), "Missing 'answer' field"
    print(f"    PASS - Answer snippet: {j['answer'][:100]}...")

def test_execution_trace_structure():
    print("[4] Execution Trace Structure:")
    payload = {"question": "What is the revenue of the sector?"}
    res = requests.post(f"{BASE_URL}/query", json=payload, timeout=60)
    j = res.json()
    trace = j["execution_trace"]
    assert "plan" in trace, "Missing 'plan'"
    assert "steps_taken" in trace, "Missing 'steps_taken'"
    assert "duration_seconds" in trace, "Missing 'duration_seconds'"
    assert "verification_status" in trace, "Missing 'verification_status'"
    print(f"    PASS - Trace keys: {list(trace.keys())}")

def test_log_file():
    print("[5] Log File Check:")
    with open("logs/api.log", "r") as f:
        content = f.read()
    assert "Received query" in content or "Query processed" in content, "No query logs found"
    print("    PASS - logs/api.log contains request logs")

if __name__ == "__main__":
    print("=== FastAPI Backend Validation Report ===\n")
    tests = [test_health, test_query_semantic, test_query_sql, test_execution_trace_structure, test_log_file]
    passed = 0
    for test in tests:
        try:
            test()
            passed += 1
        except Exception as e:
            print(f"    FAIL - {e}")
    print(f"\n{passed}/{len(tests)} tests passed.")

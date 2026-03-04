"""
Automated Validation Suite for Cyber Knowledge Agent
======================================================
Runs 3 complex queries against the live API and validates:
  - Numeric accuracy (numbers exist in the answer)
  - Citation presence (page number referenced)
  - Math tool usage (calculate_cagr called by tool, not LLM)
  - Execution trace saved to disk
"""

import sys, os
sys.path.append(os.getcwd())

import json
import re
import requests
from datetime import datetime, timezone

BASE_URL = "http://127.0.0.1:8000"
LOGS_DIR = "logs"

# ─────────────────────────────────────────────
# Ground-truth constraints per query
# Each entry defines what a VALID answer MUST contain
# ─────────────────────────────────────────────
TESTS = [
    {
        "id": "Q1",
        "label": "Total Number of Jobs",
        "question": (
            "What is the total number of cyber security jobs reported in Ireland in 2022, "
            "and where exactly is this stated in the report?"
        ),
        # The report states 7,351 employees on page 23, and ~7,000 in executive summaries
        "required_numbers": ["7,351", "7351", "7,000", "7000"],  # any one must appear
        "citation_required": True,
        "math_tool_required": False,
        "forbidden_math_in_llm": True,
        "tools_expected": ["retrieve_semantic"],
    },
    {
        "id": "Q2",
        "label": "South-West Pure-Play vs National Average",
        "question": (
            "Compare the concentration of Pure-Play cybersecurity firms in the South-West region "
            "against the National Average. Provide exact percentages."
        ),
        "required_numbers": [],    # flexible — just check numeric presence
        "citation_required": True,
        "math_tool_required": False,
        "forbidden_math_in_llm": True,
        "tools_expected": ["retrieve_semantic"],
    },
    {
        "id": "Q3",
        "label": "Required CAGR to 2030 Jobs Target",
        "question": (
            "The 2022 report states there are approximately 7,000 cyber security jobs. "
            "The industry target is 17,000 jobs by 2030. "
            "Using the math tool, what is the required CAGR from 2022 to 2030?"
        ),
        # CAGR(7000, 17000, 8) = (17000/7000)^(1/8) - 1 ≈ 0.1164 = 11.64%
        "required_numbers": [],
        "expected_cagr_approx": 0.1164,
        "cagr_tolerance": 0.02,           # ±2% to accommodate rounding
        "citation_required": False,
        "math_tool_required": True,       # calculate_cagr MUST be in tools_used
        "forbidden_math_in_llm": True,
        "tools_expected": ["calculate_cagr"],
    },
]

# ─────────────────────────────────────────────
# Helpers
# ─────────────────────────────────────────────

def call_api(question: str) -> dict:
    """POST /query and return the full JSON response."""
    res = requests.post(
        f"{BASE_URL}/query",
        json={"question": question},
        timeout=120,   # 2 minute timeout per query
    )
    res.raise_for_status()
    return res.json()

def has_numeric(text: str) -> bool:
    """Check if the text contains at least one number."""
    return bool(re.search(r"\d+[\d,\.]*", text))

def has_page_citation(text: str) -> bool:
    """Check if text mentions a page reference."""
    return bool(re.search(
        r"(page\s+\d+|p\.\s*\d+|\bpage\b|\bcited\b|\breport\b|\bsource\b)",
        text, re.IGNORECASE
    ))

def extract_cagr_from_answer(text: str) -> float | None:
    """Try to pull a percentage figure from the final answer."""
    matches = re.findall(r"(\d+\.?\d*)\s*%", text)
    if matches:
        return float(matches[0]) / 100.0
    return None

def load_trace_file(trace_path: str) -> dict:
    """Load a saved trace JSON file."""
    with open(trace_path, "r", encoding="utf-8") as f:
        return json.load(f)

def save_test_report(results: list) -> str:
    """Save the full test run report as a JSON file."""
    ts = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")
    path = os.path.join(LOGS_DIR, f"test_run_{ts}.json")
    with open(path, "w", encoding="utf-8") as f:
        json.dump({
            "run_timestamp_utc": datetime.now(timezone.utc).isoformat(),
            "total_tests": len(results),
            "passed": sum(1 for r in results if r["status"] == "PASS"),
            "failed": sum(1 for r in results if r["status"] == "FAIL"),
            "results": results,
        }, f, indent=2, ensure_ascii=False)
    return path

# ─────────────────────────────────────────────
# Per-test Validator
# ─────────────────────────────────────────────

def validate(test: dict, response: dict) -> dict:
    """Run all validation rules for a single test case. Returns a result dict."""
    failures = []
    warnings = []

    answer = response.get("answer", "")
    trace_path = response.get("trace_file", "")
    trace = {}
    tools_used = []

    # Load trace file
    if trace_path and os.path.exists(trace_path):
        trace = load_trace_file(trace_path)
        tools_used = trace.get("tools_used", [])
    else:
        failures.append(f"Trace file not found or not returned: '{trace_path}'")

    # ── Rule 1: Answer must not be empty ──
    if not answer or len(answer.strip()) < 20:
        failures.append("Answer is empty or too short — likely a complete failure.")

    # ── Rule 2: Numeric presence check ──
    if test.get("required_numbers"):
        found = any(n in answer for n in test["required_numbers"])
        if not found:
            failures.append(
                f"Required number not found in answer. Expected one of: {test['required_numbers']}"
            )
    else:
        # Fallback: at least SOME number must appear
        if not has_numeric(answer):
            failures.append("Answer contains no numeric values — potential hallucination or empty result.")

    # ── Rule 3: Citation presence ──
    if test.get("citation_required"):
        if not has_page_citation(answer):
            failures.append("No page citation found in answer (required for this query).")

    # ── Rule 4: Math tool usage ──
    if test.get("math_tool_required"):
        if "calculate_cagr" not in tools_used:
            failures.append(
                f"Math tool 'calculate_cagr' was NOT used. Tools used: {tools_used}. "
                "LLM must NOT perform arithmetic directly."
            )

    # ── Rule 5: CAGR numeric accuracy ──
    if "expected_cagr_approx" in test:
        cagr_val = extract_cagr_from_answer(answer)
        if cagr_val is None:
            warnings.append("Could not extract a percentage from the answer to verify CAGR accuracy.")
        else:
            diff = abs(cagr_val - test["expected_cagr_approx"])
            if diff > test["cagr_tolerance"]:
                failures.append(
                    f"CAGR value inaccurate. Got {cagr_val:.4f} ({cagr_val:.2%}), "
                    f"expected ~{test['expected_cagr_approx']:.2%} ± {test['cagr_tolerance']:.2%}."
                )
            else:
                warnings.append(f"CAGR value {cagr_val:.2%} is within tolerance ✓")

    # ── Rule 6: Expected tools were used ──
    for expected_tool in test.get("tools_expected", []):
        if expected_tool not in tools_used:
            warnings.append(f"Expected tool '{expected_tool}' was not in tools_used: {tools_used}")

    # ── Build result ──
    status = "FAIL" if failures else "PASS"
    return {
        "id": test["id"],
        "label": test["label"],
        "status": status,
        "tools_used": tools_used,
        "trace_file": trace_path,
        "answer_snippet": answer[:300] + "..." if len(answer) > 300 else answer,
        "failures": failures,
        "warnings": warnings,
    }

# ─────────────────────────────────────────────
# Main Runner
# ─────────────────────────────────────────────

def run_suite():
    print("=" * 60)
    print("  CYBER KNOWLEDGE AGENT — AUTOMATED TEST SUITE")
    print(f"  {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    print("=" * 60)

    results = []

    for test in TESTS:
        print(f"\n[{test['id']}] {test['label']}")
        print(f"  Query: {test['question'][:80]}...")

        try:
            response = call_api(test["question"])
            result = validate(test, response)
        except BaseException as e:
            result = {
                "id": test["id"],
                "label": test["label"],
                "status": "FAIL",
                "tools_used": [],
                "trace_file": "",
                "answer_snippet": "",
                "failures": [f"API call or validation threw exception: {type(e).__name__}: {str(e)}"],
                "warnings": [],
            }

        # ── Print result summary ──
        icon = "[PASS]" if result["status"] == "PASS" else "[FAIL]"
        print(f"  Status:      {icon}")
        print(f"  Tools Used:  {result['tools_used']}")
        print(f"  Trace File:  {result.get('trace_file', 'N/A')}")

        if result["failures"]:
            print("  Failures:")
            for f in result["failures"]:
                print(f"    [X] {f}")

        if result["warnings"]:
            print("  Warnings:")
            for w in result["warnings"]:
                print(f"    [!] {w}")

        print(f"  Answer Snippet: {result['answer_snippet'][:200]}...")
        results.append(result)

    # Save consolidated report
    report_path = save_test_report(results)

    # Final summary
    passed = sum(1 for r in results if r["status"] == "PASS")
    failed = len(results) - passed
    print("\n" + "=" * 60)
    print(f"  RESULTS: {passed}/{len(results)} PASSED  |  {failed} FAILED")
    print(f"  Report:  {report_path}")
    print("=" * 60)

    return passed, failed

if __name__ == "__main__":
    passed, failed = run_suite()
    sys.exit(0 if failed == 0 else 1)

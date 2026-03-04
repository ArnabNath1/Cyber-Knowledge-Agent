import json
import os
import logging
from datetime import datetime, timezone
from typing import Dict, Any, List

logger = logging.getLogger("tracer")

TRACE_DIR = "logs"


def _make_serializable(obj: Any) -> Any:
    """Recursively convert objects into JSON-safe types."""
    if isinstance(obj, dict):
        return {k: _make_serializable(v) for k, v in obj.items()}
    if isinstance(obj, (list, tuple)):
        return [_make_serializable(i) for i in obj]
    if isinstance(obj, float):
        return round(obj, 6)
    try:
        json.dumps(obj)
        return obj
    except (TypeError, ValueError):
        return str(obj)


def save_trace(
    query: str,
    plan: List[str],
    intermediate_steps: List[Dict[str, Any]],
    final_response: Dict[str, Any],
    duration_seconds: float,
) -> str:
    """
    Build a human-readable structured trace and save it to logs/query_<timestamp>.json.
    Returns the file path.
    """
    timestamp = datetime.now(timezone.utc)
    ts_str = timestamp.strftime("%Y%m%d_%H%M%S_%f")[:21]

    # Build a clean list of tools used
    tools_used = []
    intermediate_results = []
    for step in intermediate_steps:
        step_label = step.get("step", "")
        result = step.get("result")

        # Infer the tool name from the step description
        if "sql" in step_label.lower() or "statistic" in step_label.lower():
            tool_name = "query_structured_db"
        elif "cagr" in step_label.lower() or "calculat" in step_label.lower():
            tool_name = "calculate_cagr"
        else:
            tool_name = "retrieve_semantic"

        if tool_name not in tools_used:
            tools_used.append(tool_name)

        # Summarise the result concisely for readability
        if isinstance(result, list) and len(result) > 0:
            first = result[0]
            if isinstance(first, dict) and "content" in first:
                # Semantic result – show snippet + page
                summary = {
                    "snippet": first["content"][:300],
                    "page": first.get("metadata", {}).get("page"),
                    "score": round(first.get("score", 0), 4),
                    "total_chunks": len(result),
                }
            elif isinstance(first, dict):
                # SQL result – show raw rows
                summary = {"rows": result}
            else:
                summary = {"raw": result}
        elif isinstance(result, (int, float)):
            summary = {"value": result}
        else:
            summary = {"raw": str(result)}

        intermediate_results.append({
            "step": step_label,
            "tool": tool_name,
            "output_summary": _make_serializable(summary),
        })

    trace = {
        "trace_id": ts_str,
        "timestamp_utc": timestamp.isoformat(),
        "query": query,
        "plan": plan,
        "tools_used": tools_used,
        "intermediate_results": intermediate_results,
        "final_answer": {
            "answer": final_response.get("answer", ""),
            "supporting_data": _make_serializable(final_response.get("supporting_data")),
            "calculations": _make_serializable(final_response.get("calculations")),
        },
        "performance": {
            "duration_seconds": round(duration_seconds, 2),
            "total_steps": len(intermediate_steps),
        },
    }

    os.makedirs(TRACE_DIR, exist_ok=True)
    file_path = os.path.join(TRACE_DIR, f"query_{ts_str}.json")
    with open(file_path, "w", encoding="utf-8") as f:
        json.dump(trace, f, indent=2, ensure_ascii=False)

    logger.info("Trace saved to %s", file_path)
    return file_path

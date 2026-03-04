import logging
import time
import os
from fastapi import FastAPI, HTTPException
from pydantic import BaseModel
from typing import Dict, Any, List, Optional
from backend.agent import build_workflow
from backend.tracer import save_trace
from dotenv import load_dotenv

load_dotenv()

# Configure logging
logger = logging.getLogger("api")
logger.setLevel(logging.INFO)
# Clear existing handlers
if logger.hasHandlers():
    logger.handlers.clear()
file_handler = logging.FileHandler("logs/api.log")
stream_handler = logging.StreamHandler()
formatter = logging.Formatter("%(asctime)s - %(name)s - %(levelname)s - %(message)s")
file_handler.setFormatter(formatter)
stream_handler.setFormatter(formatter)
logger.addHandler(file_handler)
logger.addHandler(stream_handler)
logger.propagate = False

app = FastAPI(
    title="Cyber Knowledge Agent API",
    description="Headless backend for autonomous document intelligence on the Cyber Ireland 2022 Report.",
    version="1.0.0"
)

# Initialize the workflow once at startup
agent_app = build_workflow()

class QueryRequest(BaseModel):
    question: str

class QueryResponse(BaseModel):
    answer: str
    supporting_data: Optional[Dict[str, Any]] = None
    calculations: Optional[List[Any]] = None
    execution_trace: Dict[str, Any]
    trace_file: Optional[str] = None

@app.post("/query", response_model=QueryResponse)
async def query_agent(request: QueryRequest):
    start_time = time.time()
    logger.info(f"Received query: {request.question}")
    
    initial_state = {
        "query": request.question,
        "plan": [],
        "tasks_completed": [],
        "context": [],
        "intermediate_steps": [],
        "verification_results": [],
        "final_response": {},
        "error": ""
    }
    
    try:
        # Run the agent workflow
        result = agent_app.invoke(initial_state, config={"recursion_limit": 25})

        execution_duration = time.time() - start_time
        logger.info(f"Query processed in {execution_duration:.2f}s")

        final_res = result.get("final_response", {})
        plan = result.get("plan", [])
        intermediate_steps = result.get("intermediate_steps", [])
        verification_results = result.get("verification_results", [])

        # Persist structured trace to disk
        trace_file = save_trace(
            query=request.question,
            plan=plan,
            intermediate_steps=intermediate_steps,
            final_response=final_res,
            duration_seconds=execution_duration,
        )

        # Prepare execution trace for API response
        execution_trace = {
            "duration_seconds": round(execution_duration, 2),
            "plan": plan,
            "steps_taken": len(result.get("tasks_completed", [])),
            "verification_status": verification_results,
        }

        return QueryResponse(
            answer=final_res.get("answer", "No answer generated."),
            supporting_data=final_res.get("supporting_data"),
            calculations=final_res.get("calculations"),
            execution_trace=execution_trace,
            trace_file=trace_file,
        )

    except Exception as e:
        logger.error(f"Error processing query: {str(e)}", exc_info=True)
        raise HTTPException(status_code=500, detail=str(e))

@app.get("/health")
async def health_check():
    return {"status": "healthy", "timestamp": time.time()}

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)

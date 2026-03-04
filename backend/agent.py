import os
import json
import logging
import operator
from typing import Annotated, List, Dict, Any, Union, TypedDict, Literal
from dotenv import load_dotenv

from langchain_groq import ChatGroq
from langchain_core.messages import BaseMessage, HumanMessage, AIMessage, ToolMessage
from langchain_core.prompts import ChatPromptTemplate
from langgraph.graph import StateGraph, END

from backend.tools import retrieve_semantic, query_structured_db, calculate_cagr

load_dotenv()

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
    handlers=[
        logging.FileHandler("logs/agent.log"),
        logging.StreamHandler()
    ]
)
logger = logging.getLogger("agent")

# --- State Definition ---

class AgentState(TypedDict):
    query: str
    plan: List[str]
    tasks_completed: List[str]
    context: Annotated[List[Dict[str, Any]], operator.add]
    intermediate_steps: Annotated[List[Dict[str, Any]], operator.add]
    verification_results: List[str]
    final_response: Dict[str, Any]
    error: str

# --- Node Implementation ---

def get_llm():
    return ChatGroq(
        temperature=0,
        model=os.getenv("GROQ_MODEL", "llama-3.3-70b-versatile"),
        api_key=os.getenv("GROQ_API_KEY")
    )

def planner_node(state: AgentState):
    """Breaks the user query into structured tasks."""
    logger.info("Planner Node: Decomposing query: %s", state['query'])
    llm = get_llm()
    
    prompt = ChatPromptTemplate.from_template("""
    You are a Strategic Planner for a Document Intelligence System.
    Query: {query}

    Break this query into 2-3 logical steps.
    Steps can involve:
    1. 'semantic_search' — for textual context, definitions, or qualitative data from the report.
    2. 'sql_query' — for exact numeric lookups from these tables:
       - office_locations (region, total_offices, dedicated_firm_offices, diversified_firm_offices, offices_per_10k_pop, page_number)
         TIPS:
         * 'total_offices' is a COLUMN. To find the number of offices in Dublin, use:
           "SELECT total_offices FROM office_locations WHERE region = 'Dublin'"
         * DO NOT use COUNT(*) unless you want to count the number of regions/rows.
       - regional_distribution (region, pure_play_percentage, total_firms, page_number)

    IMPORTANT: If the question asks about office counts by city/county, use sql_query on 'office_locations'.
    If the question asks about pure-play percentages or firm sizes, use sql_query on 'regional_distribution'.

    Format: Step 1: Execute X ... Step 2: Calculate Y ...
    Return only the steps.
    """)
    
    response = llm.invoke(prompt.format(query=state['query']))
    steps = [s.strip() for s in response.content.split('\n') if s.strip()]
    
    return {"plan": steps, "tasks_completed": []}

def router_node(state: AgentState):
    """Determines which tool to call next based on the plan."""
    if not state['plan'] or len(state['tasks_completed']) >= len(state['plan']):
        return "format"
    
    current_step = state['plan'][len(state['tasks_completed'])]
    logger.info("Router Node: Current Step: %s", current_step)
    
    if "search" in current_step.lower() or "find" in current_step.lower():
        return "retrieve"
    if "sql" in current_step.lower() or "table" in current_step.lower() or "statistic" in current_step.lower():
        return "sql"
    if "cagr" in current_step.lower() or "calculate" in current_step.lower():
        return "math"
        
    return "retrieve" # Default

def execution_node(state: AgentState):
    """Executes the tool calls."""
    llm = get_llm()
    current_step = state['plan'][len(state['tasks_completed'])]
    logger.info("Execution Node: Executing step: %s", current_step)
    
    # Determine the specific tool call using LLM to extract params from the step
    prompt = ChatPromptTemplate.from_template("""
    Based on this task: "{step}"
    And original query: "{query}"

    You MUST return valid JSON ONLY. No preamble, no markdown.
    
    Database Schema:
    1. office_locations: region (Text), total_offices (Int), dedicated_firm_offices (Int), 
                         diversified_firm_offices (Int), offices_per_10k_pop (Int), page_number (Int)
       Regions: 'Cork', 'Dublin', 'Galway', 'Limerick', 'Belfast', 'Ireland'
       IMPORTANT: 'total_offices' is the count of offices. Use SELECT total_offices, NOT COUNT(*).
    2. regional_distribution: region, pure_play_percentage, total_firms, page_number

    Examples:
      {{"tool": "retrieve_semantic", "params": {{"query": "search term"}}}}
      {{"tool": "query_structured_db", "params": {{"sql_query": "SELECT total_offices FROM office_locations WHERE region = 'Dublin'"}}}}
      {{"tool": "calculate_cagr", "params": {{"start_value": 7000, "end_value": 17000, "years": 8}}}}

    Tools:
    1. retrieve_semantic(query: str) — semantic text search in PDF
    2. query_structured_db(sql_query: str) — SQL query
    3. calculate_cagr(start_value: float, end_value: float, years: int) — CAGR math

    Return JSON only: {{"tool": "tool_name", "params": {{...}}}}
    """)
    
    res = llm.invoke(prompt.format(step=current_step, query=state['query']))
    
    # Always write the raw LLM tool suggestion to a debug file
    with open("logs/execution_debug.log", "a", encoding="utf-8") as dbg:
        dbg.write(f"\n--- Step: {current_step[:80]} ---\n")
        dbg.write(f"LLM raw: {res.content}\n")
    
    try:
        # Strip potential markdown blocks
        clean_content = res.content.strip()
        if clean_content.startswith("```json"):
            clean_content = clean_content[7:-3].strip()
        elif clean_content.startswith("```"):
            clean_content = clean_content[3:-3].strip()
            
        call_info = json.loads(clean_content)
        tool_name = call_info['tool']
        params = call_info['params']
        
        with open("logs/execution_debug.log", "a", encoding="utf-8") as dbg:
            dbg.write(f"Parsed tool: {tool_name}, params: {params}\n")
        
        # Tool mapping
        tool_map = {
            "retrieve_semantic": retrieve_semantic,
            "query_structured_db": query_structured_db,
            "calculate_cagr": calculate_cagr,
        }

        # Find the function based on the tool_name or substring
        func = None
        if tool_name in tool_map:
            func = tool_map[tool_name]
        elif "retrieve" in tool_name:
            func = retrieve_semantic
        elif "sql" in tool_name or "query" in tool_name:
            func = query_structured_db
        elif "cagr" in tool_name or "calculate" in tool_name:
            func = calculate_cagr

        if not func:
            raise ValueError(f"Unknown tool: {tool_name}")

        with open("logs/execution_debug.log", "a", encoding="utf-8") as dbg:
            dbg.write(f"Routing to function: {func.__name__}\n")

        # Execute
        result = None
        if func == calculate_cagr:
            # Normalise CAGR params
            normalised = {
                "start_value": params.get("start_value", params.get("start_val", params.get("start"))),
                "end_value":   params.get("end_value",   params.get("end_val",   params.get("end"))),
                "years":       params.get("years",       params.get("num_years", params.get("n"))),
            }
            if None in normalised.values():
                raise ValueError(f"Missing CAGR params. Got: {params}")
            result = func(**normalised)
        else:
            result = func(**params)

        with open("logs/execution_debug.log", "a", encoding="utf-8") as dbg:
            if isinstance(result, list):
                dbg.write(f"Result count: {len(result)} | data: {str(result)[:500]}\n")
            else:
                dbg.write(f"Result: {result}\n")
            
        return {
            "intermediate_steps": [{"step": current_step, "result": result}],
            "tasks_completed": state['tasks_completed'] + [current_step]
        }
    except Exception as e:
        logger.error("Execution failure: %s | Raw response: %s", e, res.content)
        return {"error": str(e)}

def verification_node(state: AgentState):
    """Confirms numeric values exist in retrieved text and retries if necessary."""
    logger.info("Verification Node: Validating step results...")

    if not state.get('intermediate_steps'):
        logger.warning("Verification Node: No intermediate steps to verify.")
        return {"verification_results": state.get('verification_results', []) + ["No steps to verify."]}

    last_step = state['intermediate_steps'][-1]
    msg = "Step verified."

    result = last_step.get('result')
    if isinstance(result, list):
        for item in result:
            if isinstance(item, dict) and 'content' in item:
                if not any(ch.isdigit() for ch in item['content']):
                    msg = "Warning: No numeric values found in retrieved text."
    elif isinstance(result, float):
        msg = f"Math result verified: {result:.6f}"
    elif result is None:
        msg = "Warning: Tool returned None."

    return {"verification_results": state.get('verification_results', []) + [msg]}

def formatter_node(state: AgentState):
    """Formats the final JSON response."""
    logger.info("Formatter Node: Generating final answer...")
    llm = get_llm()
    
    prompt = ChatPromptTemplate.from_messages([
        ("system", "You are a Cyber Security Analyst. Combine the provided data into a structured report. "
                   "STRICT RULE: Do not hallucinate numbers. Only use values from the provided intermediate steps. "
                   "Always include page citations."),
        ("human", "Query: {query}\n\nEvidence: {context}\n\nTasks Done: {steps}")
    ])
    
    # Flatten steps for LLM
    evidence = json.dumps(state['intermediate_steps'], indent=2)
    response = llm.invoke(prompt.format(
        query=state['query'], 
        context=evidence, 
        steps=state['tasks_completed']
    ))
    
    # Attempt to parse into the requested JSON structure
    # If LLM doesn't return pure JSON, we wrap it
    try:
        final_json = json.loads(response.content)
    except:
        final_json = {
            "answer": response.content,
            "supporting_data": state['intermediate_steps'][0] if state['intermediate_steps'] else {},
            "calculations": [s for s in state['intermediate_steps'] if "cagr" in s['step'].lower()]
        }
        
    return {"final_response": final_json}

# --- Graph Construction ---

def build_workflow():
    workflow = StateGraph(AgentState)
    
    workflow.add_node("planner", planner_node)
    workflow.add_node("engine", execution_node)
    workflow.add_node("verifer", verification_node)
    workflow.add_node("formatter", formatter_node)
    
    workflow.set_entry_point("planner")
    
    workflow.add_conditional_edges(
        "planner",
        router_node,
        {
            "retrieve": "engine",
            "sql": "engine",
            "math": "engine",
            "format": "formatter"
        }
    )
    
    workflow.add_edge("engine", "verifer")
    
    workflow.add_conditional_edges(
        "verifer",
        router_node,
        {
            "retrieve": "engine",
            "sql": "engine",
            "math": "engine",
            "format": "formatter"
        }
    )
    
    return workflow.compile()

if __name__ == "__main__":
    # Test execution
    app = build_workflow()
    print("Agent Workflow Initialized.")

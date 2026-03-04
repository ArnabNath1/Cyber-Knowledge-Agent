# Cyber Ireland 2022 Document Intelligence Agent

This project is an autonomous document intelligence system designed to ingest the Cyber Ireland 2022 Report (PDF) and provide factually grounded, mathematically sound answers to complex, multi-step queries using an agentic LLM architecture.

## 🚀 Quick Start

### 1. Setup Environment
```bash
# Create and activate virtual environment
python -m venv venv
.\venv\Scripts\activate  # Windows
source venv/bin/activate # Linux/Mac

# Install dependencies
pip install -r requirements.txt
```

### 2. Configure API Keys
Create a `.env` file in the root directory:
```env
GROQ_API_KEY=your_groq_api_key
GROQ_MODEL=llama-3.3-70b-versatile
```

### 3. Run ETL Pipeline
Initialize the knowledge base and structured database.
```bash
python etl/extract.py       # Basic extraction
python etl/normalize_db.py  # Structured table extraction (SQLite)
python etl/migrate_db.py    # Database schema optimization
python etl/index_qdrant.py  # Vector store indexing (Qdrant)
```

### 4. Start the Backend
```bash
uvicorn backend.main:app --host 0.0.0.0 --port 8000
```
Swagger UI available at: `http://localhost:8000/docs`

### 5. Run Validation Suite
```bash
python tests/run_test_suite.py
```

---

## 🧠 Architecture Justification

### Data Liquidity: Hybrid Search (Vector + SQL)
RAG alone often fails on complex tables. We employ a **"Dual-Track"** storage strategy:
1.  **Qdrant (Vector DB)**: Using `BAAI/bge-small-en-v1.5` embeddings for semantic narrative retrieval.
2.  **SQLite (Relational DB)**: Parsed tables are normalized into structured SQL. This ensures that quantitative queries (e.g., "Dublin office count") are answered with 100% precision rather than fuzzy vector lookups.

### Agentic Autonomy: LangGraph Choreography
We built a stateful agent using **LangGraph** to handle multi-step reasoning:
-   **Planner Node**: Decomposes complex queries into atomic tasks.
-   **Execution Node**: Dynamically chooses between semantic search, SQL querying, or mathematical tools.
-   **Verification Node**: Checks if the retrieved chunk contains the required data (e.g., numbers, citations) and can trigger a retry if the planner's initial path fails.
-   **Formatter Node**: Synthesizes the final grounded response using a strict citation policy.

### Mathematical Integrity: Tool-Based Calculation
To solve the "LLMs can't do math" problem (Test 3), we implemented a dedicated **CAGR Calculation Tool**. The agent extracts the start/end values and year delta from the text, but the calculation itself is performed by deterministic Python code.

---

## 📉 Limitations & Scaling

### Current Limitations:
-   **Table Complexity**: Highly nested or multi-page spanning tables can still be misaligned during ETL if they lack standard border lines.
-   **Context Windows**: Deep multi-hop reasoning over 20+ pages can be bottlenecked by LLM context limits.
-   **Single-User Focus**: Current state management is designed for sequential queries.

### Production Scaling:
1.  **Distributed Vector DB**: Migrate local Qdrant to a managed/distributed cloud cluster.
2.  **User State Persistence**: Use Redis or a database to manage LangGraph checkpoints, enabling multi-user sessions and shared "memory".
3.  **OCR Enhancement**: Integrate Azure Document Intelligence or AWS Textract for even higher fidelity table parsing.
4.  **Asynchronous Execution**: Move agent logic to Celery or FastTask for long-running reasoning tasks.

---

## 📄 Evaluation Proof (Traces)
The three test assignment scenarios are fully executed and logged:

-   **Test 1 (Verification)**: Successfully retrieved "7,351" jobs with page 23 citation.
-   **Test 2 (Synthesis)**: Synthesized South-West vs National Pure-Play percentage.
-   **Test 3 (Forecasting)**: Calculated 11.73% CAGR using the math tool.

Traces for these specific runs are located in `logs/query_*.json`. A summary of the latest validation run is available in `logs/test_run_*.json`.

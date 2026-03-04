import logging
import sqlite3
import math
import os
from typing import List, Dict, Any
from langchain_qdrant import QdrantVectorStore
from langchain_community.embeddings import FastEmbedEmbeddings
from qdrant_client import QdrantClient

# Configure Logging
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
    handlers=[
        logging.FileHandler("logs/tools.log"),
        logging.StreamHandler()
    ]
)
logger = logging.getLogger("tools")

# Configuration
DB_PATH = "data/cyber_ireland.db"
QDRANT_PATH = "data/qdrant_db"
COLLECTION_NAME = "cyber_ireland_report"

# Initialize Vector Store once for reuse
try:
    embeddings = FastEmbedEmbeddings(model_name="BAAI/bge-small-en-v1.5")
    client = QdrantClient(path=QDRANT_PATH)
    vector_store = QdrantVectorStore(
        client=client, 
        collection_name=COLLECTION_NAME, 
        embedding=embeddings
    )
except Exception as e:
    logger.error(f"Failed to initialize Vector Store: {e}")
    vector_store = None

def retrieve_semantic(query: str, k: int = 5, score_threshold: float = 0.60) -> list:
    """
    Search the vector database for relevant document chunks.
    Filters out results below score_threshold to avoid low-quality matches.
    """
    logger.info(f"Tool Input [retrieve_semantic]: query='{query}', k={k}, threshold={score_threshold}")
    if not vector_store:
        raise RuntimeError("Vector Store is not initialized.")

    try:
        results = vector_store.similarity_search_with_score(query, k=k)
        output = [
            {
                "content": doc.page_content,
                "metadata": doc.metadata,
                "score": float(score)
            }
            for doc, score in results
            if float(score) >= score_threshold   # drop low-quality chunks
        ]
        logger.info(
            f"Tool Output [retrieve_semantic]: {len(output)}/{k} chunks passed "
            f"score threshold ({score_threshold})."
        )
        return output
    except Exception as e:
        logger.error(f"Error in retrieve_semantic: {e}")
        raise

def query_structured_db(sql_query: str) -> List[Dict[str, Any]]:
    """
    Execute a deterministic SQLite query against the structured database.
    """
    logger.info(f"Tool Input [query_structured_db]: sql_query='{sql_query}'")
    if not os.path.exists(DB_PATH):
        raise FileNotFoundError(f"Database not found at {DB_PATH}")

    try:
        conn = sqlite3.connect(DB_PATH)
        conn.row_factory = sqlite3.Row  # Return rows as dictionaries
        cursor = conn.cursor()
        cursor.execute(sql_query)
        rows = cursor.fetchall()
        
        output = [dict(row) for row in rows]
        conn.close()
        
        logger.info(f"Tool Output [query_structured_db]: Returned {len(output)} rows.")
        return output
    except Exception as e:
        logger.error(f"Error in query_structured_db: {e}")
        raise

def calculate_cagr(start_value: float, end_value: float, years: int) -> float:
    """
    Calculate the Compound Annual Growth Rate (CAGR).
    CAGR = [(End Value / Start Value)^(1 / Years)] - 1
    """
    logger.info(f"Tool Input [calculate_cagr]: start={start_value}, end={end_value}, years={years}")
    
    try:
        if start_value <= 0:
            raise ValueError("Start value must be greater than zero for CAGR calculation.")
        if years <= 0:
            raise ValueError("Number of years must be positive.")
            
        cagr = (pow((end_value / start_value), (1 / years)) - 1)
        
        logger.info(f"Tool Output [calculate_cagr]: {cagr:.4%}")
        return float(cagr)
    except Exception as e:
        logger.error(f"Error in calculate_cagr: {e}")
        raise

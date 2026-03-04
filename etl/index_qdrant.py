import json
import os
import logging
from typing import List
from langchain_text_splitters import RecursiveCharacterTextSplitter
from langchain_community.embeddings import FastEmbedEmbeddings
from langchain_qdrant import QdrantVectorStore
from qdrant_client import QdrantClient
from qdrant_client.http import models

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(levelname)s - %(message)s",
    handlers=[
        logging.FileHandler("logs/indexing.log"),
        logging.StreamHandler()
    ]
)
logger = logging.getLogger(__name__)

TEXT_JSON = "data/raw_text.json"
QDRANT_PATH = "data/qdrant_db"
COLLECTION_NAME = "cyber_ireland_report"
SOURCE_DOC = "Cyber Ireland State of the Sector 2022"

def run_indexing():
    if not os.path.exists(TEXT_JSON):
        logger.error(f"Text data not found at {TEXT_JSON}")
        return

    logger.info("Loading extracted text data from %s", TEXT_JSON)
    with open(TEXT_JSON, 'r', encoding='utf-8') as f:
        text_data = json.load(f)

    # Transform into LangChain Documents
    from langchain_core.documents import Document
    documents = [
        Document(
            page_content=item['content'],
            metadata={
                "page": item['page'], 
                "source": SOURCE_DOC,
                "type": item['type']
            }
        ) for item in text_data
    ]

    # Chunking Strategy: 800 tokens, 150 overlap (approx 3200 chars, 600 overlap)
    logger.info("Chunking documents...")
    text_splitter = RecursiveCharacterTextSplitter(
        chunk_size=3200, 
        chunk_overlap=600,
        separators=["\n\n", "\n", ".", "!", "?", " ", ""]
    )
    chunks = text_splitter.split_documents(documents)
    logger.info(f"Created {len(chunks)} chunks.")

    # Initialize Embeddings
    logger.info("Initializing embeddings...")
    embeddings = FastEmbedEmbeddings(model_name="BAAI/bge-small-en-v1.5")

    # Initialize Qdrant Client
    logger.info(f"Connecting to Qdrant at {QDRANT_PATH}")
    client = QdrantClient(path=QDRANT_PATH)

    # Recreate collection manually to be safe
    client.recreate_collection(
        collection_name=COLLECTION_NAME,
        vectors_config=models.VectorParams(size=384, distance=models.Distance.COSINE),
    )

    # Create VectorStore with the existing client
    vector_store = QdrantVectorStore(
        client=client,
        collection_name=COLLECTION_NAME,
        embedding=embeddings,
    )

    # Add chunks
    logger.info("Indexing chunks...")
    vector_store.add_documents(chunks)
    logger.info(f"Successfully indexed {len(chunks)} chunks.")

if __name__ == "__main__":
    run_indexing()

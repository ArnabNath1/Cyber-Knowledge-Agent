import logging
from langchain_community.embeddings import FastEmbedEmbeddings
from langchain_qdrant import QdrantVectorStore
from qdrant_client import QdrantClient

# Configure logging to be quiet
logging.basicConfig(level=logging.ERROR)
logging.getLogger('fastembed').setLevel(logging.ERROR)

def validate():
    try:
        embeddings = FastEmbedEmbeddings(model_name="BAAI/bge-small-en-v1.5")
        client = QdrantClient(path="data/qdrant_db")
        vector_store = QdrantVectorStore(client=client, collection_name="cyber_ireland_report", embedding=embeddings)

        query = "What is the economic impact of cyber security in Ireland?"
        print(f"Querying: {query}")
        results = vector_store.similarity_search_with_score(query, k=3)

        print("\nTop Results:")
        for doc, score in results:
            print(f"--- Score: {score:.4f} | Page: {doc.metadata.get('page')} ---")
            print(f"{doc.page_content[:200]}...")
        
        print("\nVector Store Validation: SUCCESS")
    except Exception as e:
        print(f"\nVector Store Validation: FAILED - {str(e)}")

if __name__ == "__main__":
    validate()

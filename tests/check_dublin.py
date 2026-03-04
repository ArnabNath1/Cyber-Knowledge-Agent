import sys, os
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))
from backend.tools import retrieve_semantic

queries = [
    "Dublin number of cyber security offices",
    "Dublin 397 offices cyber security",
    "number of offices by county Dublin Cork Galway",
]

for q in queries:
    print(f"\nQuery: '{q}'")
    results = retrieve_semantic(q, k=2)
    for r in results:
        score = round(r["score"], 4)
        page = r["metadata"]["page"]
        snippet = r["content"][:250].replace("\n", " ")
        print(f"  Score: {score} | Page: {page}")
        print(f"  Snippet: {snippet}")

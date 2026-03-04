import requests, json

def ask(question):
    res = requests.post(
        "http://127.0.0.1:8000/query",
        json={"question": question},
        timeout=90,
    )
    j = res.json()
    print(f"\nQ: {question}")
    print(f"Tools used : {j['execution_trace']['tools_used'] if 'tools_used' in j['execution_trace'] else 'see trace'}")
    print(f"Steps      : {j['execution_trace']['steps_taken']}")
    print(f"Verify     : {j['execution_trace']['verification_status']}")
    print(f"Answer     : {j['answer'][:400]}")
    print(f"Trace file : {j['trace_file']}")

ask("How many cyber security offices are there in Dublin?")

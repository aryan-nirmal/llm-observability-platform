import time
import requests
import random
import concurrent.futures

API_URL = "http://localhost:8010"

MODELS = ["gpt-4o", "claude-3-5-sonnet", "gemini-1-5-flash", "llama-3-70b", "gpt-3.5-turbo"]

PROMPTS = [
    "Write a Python function to compute Fibonacci numbers using dynamic programming.",
    "Summarize the key architectural benefits of microservices over monolithic backends.",
    "Draft a professional email requesting a code review for a pull request.",
    "Explain p50 and p95 latency percentiles in distributed observability systems.",
    "Optimize this SQL query: SELECT * FROM orders WHERE user_id = 42 ORDER BY created_at DESC;",
    "What are the primary differences between REST and GraphQL APIs?",
    "Generate a Dockerfile for a FastAPI application with Uvicorn worker process."
]

def send_mock_request(req_id):
    model = random.choice(MODELS)
    prompt = random.choice(PROMPTS)
    
    endpoint = f"{API_URL}/mock/{model}"
    payload = {
        "model": model,
        "messages": [
            {"role": "user", "content": f"{prompt} (Request #{req_id})"}
        ]
    }

    try:
        resp = requests.post(endpoint, json=payload, timeout=5.0)
        return resp.status_code == 200
    except Exception as e:
        return False

def run_traffic_simulation(total_requests=100, concurrency=10):
    print(f"🚀 Starting LLM Traffic Simulation: Sending {total_requests} requests across 5 models...")
    start_time = time.time()
    
    successful = 0
    with concurrent.futures.ThreadPoolExecutor(max_workers=concurrency) as executor:
        futures = [executor.submit(send_mock_request, i + 1) for i in range(total_requests)]
        for f in concurrent.futures.as_completed(futures):
            if f.result():
                successful += 1

    elapsed = time.time() - start_time
    rps = successful / elapsed if elapsed > 0 else 0
    
    print(f"✅ Simulation Complete: {successful}/{total_requests} requests logged successfully in {elapsed:.2f} seconds.")
    print(f"📈 Traffic Throughput: {rps:.1f} req/sec")

if __name__ == "__main__":
    run_traffic_simulation()

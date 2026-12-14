import argparse
import concurrent.futures
import math
import random
import threading
import time
import requests
from requests.adapters import HTTPAdapter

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


def _percentile(sorted_vals, pct):
    if not sorted_vals:
        return 0.0
    k = (len(sorted_vals) - 1) * (pct / 100.0)
    f, c = math.floor(k), math.ceil(k)
    if f == c:
        return sorted_vals[int(k)]
    return sorted_vals[f] * (c - k) + sorted_vals[c] * (k - f)


def _post_one(session, api_url, req_id, model, prompt, timeout=10.0):
    endpoint = f"{api_url}/mock/{model}"
    payload = {
        "model": model,
        "messages": [{"role": "user", "content": f"{prompt} (Request #{req_id})"}],
    }
    t0 = time.perf_counter()
    try:
        resp = session.post(endpoint, json=payload, timeout=timeout)
        lat_ms = (time.perf_counter() - t0) * 1000.0
        return (resp.status_code == 200), lat_ms
    except Exception:
        lat_ms = (time.perf_counter() - t0) * 1000.0
        return False, lat_ms


def send_mock_request(req_id, session=None, api_url=None, rng=None):
    r = rng or random
    client = session or requests
    ok, _ = _post_one(client, api_url or API_URL, req_id, r.choice(MODELS), r.choice(PROMPTS))
    return ok


def run_traffic_simulation(
    total_requests=100,
    concurrency=10,
    duration_seconds=None,
    api_url=None,
    timeout=10.0,
    seed=None,
):
    target_url = (api_url or API_URL).rstrip("/")
    session = requests.Session()
    adapter = HTTPAdapter(pool_connections=max(concurrency, 16), pool_maxsize=max(concurrency, 16))
    session.mount("http://", adapter)

    latencies_ms = []
    errors = 0
    lock = threading.Lock()
    counter = [0]

    def next_req(local_rng):
        with lock:
            counter[0] += 1
            req_id = counter[0]
        return req_id, local_rng.choice(MODELS), local_rng.choice(PROMPTS)

    start_wall = time.perf_counter()
    if duration_seconds is not None:
        print(
            f"Starting LLM Steady-State Benchmark: duration={duration_seconds}s, "
            f"concurrency={concurrency}, target={target_url}..."
        )
        deadline = start_wall + duration_seconds

        def worker_loop(worker_idx):
            local_rng = random.Random((seed + worker_idx) if seed is not None else None)
            local_lats = []
            local_errs = 0
            while time.perf_counter() < deadline:
                req_id, model, prompt = next_req(local_rng)
                ok, lat_ms = _post_one(session, target_url, req_id, model, prompt, timeout=timeout)
                if ok:
                    local_lats.append(lat_ms)
                else:
                    local_errs += 1
            return local_lats, local_errs

        with concurrent.futures.ThreadPoolExecutor(max_workers=concurrency) as executor:
            for lats, errs in executor.map(worker_loop, range(concurrency)):
                latencies_ms.extend(lats)
                errors += errs
    else:
        print(
            f"Starting LLM Traffic Simulation: total={total_requests}, "
            f"concurrency={concurrency}, target={target_url}..."
        )
        rng = random.Random(seed)
        jobs = [(i + 1, rng.choice(MODELS), rng.choice(PROMPTS)) for i in range(total_requests)]
        with concurrent.futures.ThreadPoolExecutor(max_workers=concurrency) as executor:
            futures = [
                executor.submit(_post_one, session, target_url, rid, m, p, timeout)
                for rid, m, p in jobs
            ]
            for f in concurrent.futures.as_completed(futures):
                ok, lat_ms = f.result()
                if ok:
                    latencies_ms.append(lat_ms)
                else:
                    errors += 1

    elapsed = time.perf_counter() - start_wall
    total_sent = len(latencies_ms) + errors
    successful = len(latencies_ms)
    rps = successful / elapsed if elapsed > 0 else 0.0
    err_pct = (errors / total_sent * 100.0) if total_sent else 0.0

    latencies_ms.sort()
    avg_ms = (sum(latencies_ms) / successful) if successful else 0.0
    p50_ms = _percentile(latencies_ms, 50)
    p95_ms = _percentile(latencies_ms, 95)
    p99_ms = _percentile(latencies_ms, 99)

    print(
        f"Benchmark Complete: {successful}/{total_sent} succeeded "
        f"(errors={errors}, {err_pct:.2f}%) in {elapsed:.2f}s"
    )
    print(f"Throughput: {rps:.2f} req/s")
    print(f"Client Latency (ms): avg={avg_ms:.2f} | p50={p50_ms:.2f} | p95={p95_ms:.2f} | p99={p99_ms:.2f}")

    # Allow brief flush of background SQLite writes before reading server summary
    time.sleep(0.3)
    try:
        summary = session.get(f"{target_url}/api/analytics/summary", timeout=5.0).json()
        print(f"Server Analytics Summary: {summary}")
    except Exception:
        pass
    session.close()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="LLM Observability Platform Load Generator")
    parser.add_argument("--duration", type=int, default=None, help="Steady-state duration in seconds")
    parser.add_argument("--total", type=int, default=100, help="Total requests when --duration is not set")
    parser.add_argument("--concurrency", type=int, default=10)
    parser.add_argument("--api-url", default=API_URL)
    parser.add_argument("--timeout", type=float, default=10.0)
    parser.add_argument("--seed", type=int, default=None)
    args = parser.parse_args()

    run_traffic_simulation(
        total_requests=args.total,
        concurrency=args.concurrency,
        duration_seconds=args.duration,
        api_url=args.api_url,
        timeout=args.timeout,
        seed=args.seed,
    )

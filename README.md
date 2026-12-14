# LLM Observability & Monitoring Platform

A lightweight LLM monitoring and observability platform built with **FastAPI** and **SQLAlchemy** to intercept, log, and analyze prompts, completions, token usage, cost-per-call, and latency across multiple model endpoints in real time.

Includes an intercepting FastAPI middleware layer that logs telemetry to SQLite/PostgreSQL asynchronously (`BackgroundTasks` + SQLite WAL mode) and a neumorphic dashboard UI showing p50/p95 latency percentiles, cost breakdowns, and live request logs.

---

## Benchmarks

Reproducible 60-second steady-state benchmarks comparing the original blocking implementation (`LLM_BLOCKING_MODE=1`) against the non-blocking implementation (`LLM_BLOCKING_MODE=0`, default) at `concurrency=10` across the 5-model mock workload.

### What Changed (Before vs. After)
1. **Unblocked the mock upstream endpoint ([`app.py`](app.py)):** Replaced blocking `time.sleep(delay)` inside `async def mock_llm_endpoint` with `await asyncio.sleep(delay)` so concurrent simulated inference calls (`50–750ms`, `~333ms` mean across the 5 models) do not serialize Uvicorn's single event loop.
2. **Non-blocking SQLite telemetry logging ([`middleware.py`](middleware.py), [`db.py`](db.py)):** Moved synchronous SQLite `log_request()` writes off the request path into Starlette `BackgroundTasks` (threadpool execution after dispatching the HTTP response), removed a redundant post-commit `session.refresh()`, and enabled SQLite `WAL` mode (`synchronous=NORMAL`, `busy_timeout=5000`).

> **Scope note:** Most of the throughput jump (`~2.9 → ~29.5 req/s`) comes from replacing blocking `time.sleep()` in the mock endpoint so `concurrency=10` requests overlap instead of queuing behind one thread, while moving SQLite inserts to `BackgroundTasks` + WAL keeps persistence non-blocking under concurrent traffic (`0.00%` errors, all `1,784–1,786` requests persisted).

### Before vs. After Results (60s Steady State, Concurrency = 10)

| Mode | Run | Requests (Succeeded / Total) | Wall Time | Error Rate | Throughput | Client Avg Latency | Client p50 | Client p95 | Client p99 | Server p95 (`/api/analytics/summary`) | Raw Log |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| **Before** (`LLM_BLOCKING_MODE=1`) | Run 1 (`seed=101`) | `180 / 180` | 63.26s | 0.00% | **2.85 req/s** | 3,442.41 ms | 3,343.54 ms | **4,792.42 ms** | 4,982.02 ms | 3,810.26 ms | [Before Run 1](benchmarks/2026-12-15-before-run1.txt) |
| **Before** (`LLM_BLOCKING_MODE=1`) | Run 2 (`seed=102`) | `180 / 180` | 62.12s | 0.00% | **2.90 req/s** | 3,403.54 ms | 3,393.03 ms | **4,351.13 ms** | 4,783.75 ms | 3,048.83 ms | [Before Run 2](benchmarks/2026-12-15-before-run2.txt) |
| **After** (`LLM_BLOCKING_MODE=0`) | Run 1 (`seed=101`) | `1,784 / 1,784` | 60.51s | 0.00% | **29.48 req/s** | 337.43 ms | 337.97 ms | **614.07 ms** (`-87.2%`) | 681.14 ms | 609.66 ms (`-84.0%`) | [After Run 1](benchmarks/2026-12-15-after-run1.txt) |
| **After** (`LLM_BLOCKING_MODE=0`) | Run 2 (`seed=102`) | `1,786 / 1,786` | 60.68s | 0.00% | **29.43 req/s** | 337.63 ms | 337.34 ms | **614.33 ms** (`-85.9%`) | 700.46 ms | 607.79 ms (`-80.1%`) | [After Run 2](benchmarks/2026-12-15-after-run2.txt) |

### Environment & Reproduce Commands

| Parameter | Value |
| :--- | :--- |
| **Machine** | Apple M3, 8 GB RAM, macOS 26.4.1 |
| **Runtime** | Python 3.11.14, FastAPI + Uvicorn (1 worker on `127.0.0.1:8010`) |
| **Storage** | Local SQLite (`Before`: default rollback journal + inline commit; `After`: WAL mode + `BackgroundTasks`) |
| **Endpoint & Payload** | `POST /mock/{model_name}` rotating 5 models (`gpt-4o`, `claude-3-5-sonnet`, `gemini-1-5-flash`, `llama-3-70b`, `gpt-3.5-turbo`) |
| **Load Profile** | `60s` steady-state, `concurrency=10`, HTTP keep-alive via `requests.Session` |

To reproduce locally:
```bash
# Terminal 1 — Before (blocking mode)
LLM_BLOCKING_MODE=1 uvicorn app:app --host 127.0.0.1 --port 8010
# Terminal 2
python load_generator.py --duration 60 --concurrency 10 --seed 101

# Restart Terminal 1 — After (default async + WAL + BackgroundTasks)
uvicorn app:app --host 127.0.0.1 --port 8010
# Terminal 2
python load_generator.py --duration 60 --concurrency 10 --seed 101
```

---

## Key Features

- **FastAPI Middleware Telemetry**: Automatically intercepts outgoing and incoming requests to model endpoints, capturing prompt/completion text, model names, latency, and status codes.
- **Cost & Token Consumption Tracking**: Calculates exact costs based on custom token pricing configuration for models including GPT-4o, Claude 3.5 Sonnet, Gemini 1.5 Flash, Llama 3, and GPT-3.5.
- **p50 & p95 Latency Telemetry**: Calculates statistical percentiles for API response times in pure Python (standard library `math` based, zero heavy external library requirements) to detect slow model endpoints and API degradation.
- **Real-Time Neumorphic Dashboard**: Beautiful matte light-gray / frosted glass dashboard UI featuring interactive metrics, real-time poll-based stats, and dynamic query filtering of logs.
- **Load Generation Sandbox**: Built-in traffic simulator (`load_generator.py`) to simulate batch requests and test telemetry performance.

---

## System Architecture

```
                      +-----------------------------+
                      |     Client Application      |
                      |  (Queries LLM Model Proxy)  |
                      +--------------+--------------+
                                     |
                                     v
                      +--------------+--------------+
                      |   FastAPI Middleware Layer  |  <--- (Intercepts payload, starts timer)
                      +--------------+--------------+
                                     |
           +-------------------------+-------------------------+
           |                                                   |
           v                                                   v
+----------+----------+                                     +--+----------+
|  Model Endpoints    |                                     |  SQL Store  |
|  (gpt-4o, Gemini,   |                                     | (Prompts,   |
|  Claude, Llama)     |                                     |  Latency,   |
|  (Calculates Cost)  |                                     |  Spend)     |
+---------------------+                                     +-------------+
```

---

## Tech Stack & Prerequisites

- **Language**: Python 3.9+
- **API Framework**: FastAPI & Uvicorn
- **ORM / Database**: SQLAlchemy (SQLite for local testing, compatible with PostgreSQL)
- **Frontend**: HTML5 / CSS3 / Vanilla JS (Neumorphic Matte Styling)

---

## Installation & Quickstart

1. Clone the repository:
   ```bash
   git clone https://github.com/aryan-nirmal/llm-observability-platform.git
   cd llm-observability-platform
   ```

2. Set up a virtual environment and install dependencies:
   ```bash
   python3 -m venv .venv
   source .venv/bin/activate
   pip install -r requirements.txt
   ```

3. Launch the FastAPI server:
   ```bash
   uvicorn app:app --host 0.0.0.0 --port 8010
   ```

4. Run the load simulator in another terminal tab to populate mock logs:
   ```bash
   python load_generator.py
   ```

5. Open your browser and navigate to:
   ```
   http://localhost:8010
   ```

---

## API Reference

### 1. Intercept / Proxy Completions
- **Endpoint**: `POST /mock/{model_name}` or `/v1/chat/completions`
- **Request Body**:
  ```json
  {
    "model": "gpt-4o",
    "messages": [
      { "role": "user", "content": "Explain p50 and p95 latency percentiles." }
    ]
  }
  ```

### 2. Fetch Aggregated Metrics Summary
- **Endpoint**: `GET /api/analytics/summary`
- **Response**:
  ```json
  {
    "total_requests": 101,
    "total_spend_usd": 0.017571,
    "total_tokens": 4524,
    "avg_latency_ms": 1840.45,
    "p50_latency_ms": 1860.23,
    "p95_latency_ms": 2494.75
  }
  ```

### 3. Fetch Model Breakdowns
- **Endpoint**: `GET /api/analytics/models`
- **Response**:
  ```json
  [
    {
      "model": "gpt-4o",
      "requests": 25,
      "total_cost_usd": 0.0084,
      "total_tokens": 1240,
      "p50_latency_ms": 1920.0,
      "p95_latency_ms": 2490.5
    }
  ]
  ```

---

## Repository Structure

```
llm-observability-platform/
├── app.py                  # API routes, toggleable mock upstream, & dashboard serving
├── middleware.py           # FastAPI request interceptor & BackgroundTasks logger
├── pricing.py              # Custom model cost calculation utility
├── db.py                   # SQLAlchemy schemas, SQLite WAL pragmas, & percentiles logic
├── load_generator.py       # Steady-state & burst HTTP benchmark runner
├── test_platform.py        # Self-check unit tests
├── benchmarks/             # Raw reproducible Before/After outputs (2026-12-15)
├── requirements.txt        # Python dependencies
└── static/
    ├── index.html          # Neumorphic dashboard template
    └── style.css           # Soft matte & glass styling system
```

---

## License

MIT License - feel free to build upon and use for your own LLM applications.

# LLM Observability & Monitoring Platform

A production-grade, lightweight LLM monitoring and observability platform designed to intercept, log, and analyze prompts, completions, token usage, cost-per-call, and latency across multiple model endpoints in real time.

Includes a FastAPI middleware layer to automatically capture telemetry and log requests to a local SQL database (SQLite/PostgreSQL), and a gorgeous neumorphic dashboard UI showing p50/p95 latency percentiles, cost breakdowns, and live log telemetry.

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
├── app.py                  # API routes & static dashboard serving
├── middleware.py           # FastAPI request interceptor & logger
├── pricing.py              # Custom model cost calculation utility
├── db.py                   # SQLAlchemy schemas & percentiles logic
├── load_generator.py       # Concurrent traffic simulator
├── requirements.txt        # Python dependencies
├── static/
│   ├── index.html          # Neumorphic dashboard template
│   └── style.css           # Soft matte & glass styling system
```

---

## License

MIT License - feel free to build upon and use for your own LLM applications.

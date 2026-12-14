import asyncio
import os
import time
import random
from fastapi import FastAPI, Request
from fastapi.responses import HTMLResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field
from middleware import LLMObservabilityMiddleware
from db import get_summary_analytics, get_model_breakdown, get_recent_logs

app = FastAPI(title="LLM Observability & Monitoring Platform")

# Add Observability Middleware
app.add_middleware(LLMObservabilityMiddleware)

# Mount static files
static_dir = os.path.join(os.path.dirname(__file__), "static")
os.makedirs(static_dir, exist_ok=True)
app.mount("/static", StaticFiles(directory=static_dir), name="static")

class ChatMessage(BaseModel):
    role: str = "user"
    content: str

class ChatCompletionRequest(BaseModel):
    model: str = Field(default="gpt-4o")
    messages: list[ChatMessage]
    temperature: float = 0.7

BLOCKING_MODE = os.getenv("LLM_BLOCKING_MODE", "0") == "1"

# --- Mock Upstream LLM Endpoints ---
MOCK_RESPONSES = [
    "Here is a summary of the requested dataset based on your parameters.",
    "The code refactoring is complete with O(n) runtime complexity.",
    "Based on the prompt, the primary risk factors are latency spikes and unhandled 429 rate limit exceptions.",
    "Generated SQL query: SELECT id, status, cost_usd FROM llm_request_logs WHERE cost_usd > 0.01 ORDER BY timestamp DESC;",
    "Analysis complete: The LLM model endpoint exhibits an average response latency of 142ms."
]

@app.post("/mock/{model_name}")
async def mock_llm_endpoint(model_name: str, req: ChatCompletionRequest):
    """Simulates an upstream LLM API call (OpenAI/Anthropic/Gemini/Llama)."""
    # Simulate realistic inference delay
    delay = random.uniform(0.05, 0.45)
    if "70b" in model_name or "claude" in model_name:
        delay += random.uniform(0.1, 0.3)
    if BLOCKING_MODE:
        time.sleep(delay)
    else:
        await asyncio.sleep(delay)

    response_content = random.choice(MOCK_RESPONSES)
    prompt_tokens = sum(len(m.content) // 4 for m in req.messages)
    completion_tokens = len(response_content) // 4

    return {
        "id": f"chatcmpl-{random.randint(10000, 99999)}",
        "object": "chat.completion",
        "model": model_name,
        "choices": [
            {
                "index": 0,
                "message": {
                    "role": "assistant",
                    "content": response_content
                },
                "finish_reason": "stop"
            }
        ],
        "usage": {
            "prompt_tokens": max(10, prompt_tokens),
            "completion_tokens": max(5, completion_tokens),
            "total_tokens": max(15, prompt_tokens + completion_tokens)
        }
    }

@app.post("/v1/chat/completions")
async def chat_completions_proxy(req: ChatCompletionRequest):
    """Standard OpenAI-compatible Proxy endpoint."""
    return await mock_llm_endpoint(req.model, req)

# --- Analytics REST API ---
@app.get("/api/analytics/summary")
def api_summary_analytics():
    return get_summary_analytics()

@app.get("/api/analytics/models")
def api_model_breakdown():
    return get_model_breakdown()

@app.get("/api/logs")
def api_recent_logs(limit: int = 50):
    return get_recent_logs(limit=limit)

@app.get("/", response_class=HTMLResponse)
def get_dashboard():
    index_path = os.path.join(static_dir, "index.html")
    if os.path.exists(index_path):
        with open(index_path, "r") as f:
            return f.read()
    return "<h1>LLM Observability Platform</h1>"

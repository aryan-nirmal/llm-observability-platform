import json
import os
import time
from starlette.background import BackgroundTasks
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.requests import Request
from starlette.responses import Response
from pricing import estimate_tokens, calculate_cost
from db import log_request

BLOCKING_MODE = os.getenv("LLM_BLOCKING_MODE", "0") == "1"

class LLMObservabilityMiddleware(BaseHTTPMiddleware):
    """FastAPI Middleware that intercepts LLM requests, measures latency, 
    calculates token usage and dollar cost, and persists logs to Database."""

    async def dispatch(self, request: Request, call_next):
        # Only intercept proxy endpoints and mock model endpoints
        if not (request.url.path.startswith("/v1/") or request.url.path.startswith("/mock/")):
            return await call_next(request)

        start_time = time.time()
        
        # Read request body
        body_bytes = await request.body()
        prompt_text = ""
        model = "unknown"
        
        if body_bytes:
            try:
                body_json = json.loads(body_bytes)
                model = body_json.get("model", "unknown")
                messages = body_json.get("messages", [])
                if isinstance(messages, list):
                    prompt_text = " ".join([m.get("content", "") for m in messages if isinstance(m, dict)])
                elif isinstance(body_json.get("prompt"), str):
                    prompt_text = body_json.get("prompt", "")
            except Exception:
                pass

        # Re-inject body for downstream route handlers
        async def receive():
            return {"type": "http.request", "body": body_bytes}
        
        request = Request(request.scope, receive=receive)

        # Call downstream handler
        response = await call_next(request)
        
        end_time = time.time()
        latency_ms = (end_time - start_time) * 1000.0

        # Read response body
        response_body = [section async for section in response.body_iterator]
        response.body_iterator = iterate_in_chunks(response_body)
        
        response_text = ""
        prompt_tokens = estimate_tokens(prompt_text)
        completion_tokens = 0

        if response_body:
            try:
                resp_data = json.loads(b"".join(response_body).decode("utf-8"))
                
                # Check for OpenAI format usage
                if "usage" in resp_data:
                    usage = resp_data["usage"]
                    prompt_tokens = usage.get("prompt_tokens", prompt_tokens)
                    completion_tokens = usage.get("completion_tokens", 0)
                
                # Extract text
                if "choices" in resp_data and isinstance(resp_data["choices"], list):
                    choice = resp_data["choices"][0]
                    if "message" in choice:
                        response_text = choice["message"].get("content", "")
                    elif "text" in choice:
                        response_text = choice.get("text", "")
                elif "response" in resp_data:
                    response_text = str(resp_data["response"])

                if completion_tokens == 0:
                    completion_tokens = estimate_tokens(response_text)
            except Exception:
                pass

        cost_usd = calculate_cost(model, prompt_tokens, completion_tokens)

        log_kwargs = dict(
            endpoint=request.url.path,
            model=model,
            prompt_text=prompt_text,
            response_text=response_text,
            prompt_tokens=prompt_tokens,
            completion_tokens=completion_tokens,
            latency_ms=latency_ms,
            cost_usd=cost_usd,
            status_code=response.status_code,
        )

        if BLOCKING_MODE:
            log_request(**log_kwargs)
        else:
            tasks = BackgroundTasks()
            if response.background is not None:
                tasks.add_task(response.background)
            tasks.add_task(log_request, **log_kwargs)
            response.background = tasks

        return response

async def iterate_in_chunks(chunks):
    for chunk in chunks:
        yield chunk

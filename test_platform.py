import os
import time
from pricing import estimate_tokens, calculate_cost
from db import log_request, get_summary_analytics, get_model_breakdown

def test_pricing():
    assert estimate_tokens("Hello world!") == 3, "Token estimation failed"
    cost_gpt4 = calculate_cost("gpt-4o", 1000, 1000)
    assert cost_gpt4 == 0.0125, f"GPT-4o cost calculation error: got {cost_gpt4}"
    print("[PASS] test_pricing")

def test_db_logging():
    log_id = log_request(
        endpoint="/mock/gpt-4o",
        model="gpt-4o",
        prompt_text="Test prompt for self-check",
        response_text="Test response",
        prompt_tokens=100,
        completion_tokens=50,
        latency_ms=120.5,
        cost_usd=0.00075
    )
    assert log_id is not None, "Failed to log request to database"
    
    summary = get_summary_analytics()
    assert summary["total_requests"] > 0, "Summary analytics returned 0 requests"
    assert summary["p50_latency_ms"] > 0, "p50 latency calculation failed"
    print("[PASS] test_db_logging")

def test_model_breakdown():
    breakdown = get_model_breakdown()
    assert isinstance(breakdown, list), "Model breakdown must return a list"
    assert len(breakdown) > 0, "Model breakdown returned empty list"
    print("[PASS] test_model_breakdown")

if __name__ == "__main__":
    test_pricing()
    test_db_logging()
    test_model_breakdown()
    print("\n✅ All self-check assertions passed!")

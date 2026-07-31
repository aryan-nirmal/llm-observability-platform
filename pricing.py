from __future__ import annotations

# LLM Model Pricing Lookup Table (USD per 1,000 tokens)
MODEL_PRICING = {
    "gpt-4o": {"prompt": 0.0025, "completion": 0.0100},
    "claude-3-5-sonnet": {"prompt": 0.0030, "completion": 0.0150},
    "gemini-1-5-flash": {"prompt": 0.00035, "completion": 0.00105},
    "llama-3-70b": {"prompt": 0.0007, "completion": 0.0009},
    "gpt-3.5-turbo": {"prompt": 0.0005, "completion": 0.0015},
}

DEFAULT_PRICING = {"prompt": 0.0010, "completion": 0.0020}

def estimate_tokens(text: str | None) -> int:
    """Fast estimation of token count (~4 characters per token)."""
    if not text:
        return 0
    return max(1, len(text) // 4)

def calculate_cost(model: str, prompt_tokens: int, completion_tokens: int) -> float:
    """Calculate exact USD cost for a model call given token counts."""
    model_key = model.lower().strip()
    pricing = MODEL_PRICING.get(model_key, DEFAULT_PRICING)
    
    prompt_cost = (prompt_tokens / 1000.0) * pricing["prompt"]
    completion_cost = (completion_tokens / 1000.0) * pricing["completion"]
    
    return round(prompt_cost + completion_cost, 6)

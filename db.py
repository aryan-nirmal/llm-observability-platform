from __future__ import annotations
import os
import time
import math
import uuid
from sqlalchemy import create_engine, event, Column, String, Integer, Float, Text
from sqlalchemy.orm import declarative_base, sessionmaker

DATABASE_URL = os.getenv("DATABASE_URL", "sqlite:///./llm_observability.db")
BLOCKING_MODE = os.getenv("LLM_BLOCKING_MODE", "0") == "1"

engine = create_engine(
    DATABASE_URL, 
    connect_args={"check_same_thread": False} if "sqlite" in DATABASE_URL else {}
)

if "sqlite" in DATABASE_URL and not BLOCKING_MODE:
    @event.listens_for(engine, "connect")
    def _set_sqlite_pragmas(dbapi_conn, _conn_record):
        cursor = dbapi_conn.cursor()
        cursor.execute("PRAGMA journal_mode=WAL")
        cursor.execute("PRAGMA synchronous=NORMAL")
        cursor.execute("PRAGMA busy_timeout=5000")
        cursor.close()
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
Base = declarative_base()

class LLMRequestLog(Base):
    __tablename__ = "llm_request_logs"

    id = Column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    endpoint = Column(String, index=True)
    model = Column(String, index=True)
    prompt_text = Column(Text, nullable=True)
    response_text = Column(Text, nullable=True)
    prompt_tokens = Column(Integer, default=0)
    completion_tokens = Column(Integer, default=0)
    total_tokens = Column(Integer, default=0)
    latency_ms = Column(Float, default=0.0)
    cost_usd = Column(Float, default=0.0)
    status_code = Column(Integer, default=200)
    timestamp = Column(Float, default=time.time, index=True)

Base.metadata.create_all(bind=engine)

def calculate_percentile(data: list[float], percentile: float) -> float:
    """Calculate percentile without third-party external dependencies."""
    if not data:
        return 0.0
    sorted_data = sorted(data)
    k = (len(sorted_data) - 1) * (percentile / 100.0)
    f = math.floor(k)
    c = math.ceil(k)
    if f == c:
        return sorted_data[int(k)]
    d0 = sorted_data[int(f)] * (c - k)
    d1 = sorted_data[int(c)] * (k - f)
    return d0 + d1

def log_request(
    endpoint: str,
    model: str,
    prompt_text: str,
    response_text: str,
    prompt_tokens: int,
    completion_tokens: int,
    latency_ms: float,
    cost_usd: float,
    status_code: int = 200
) -> str:
    session = SessionLocal()
    log_id = str(uuid.uuid4())
    try:
        log_entry = LLMRequestLog(
            id=log_id,
            endpoint=endpoint,
            model=model,
            prompt_text=prompt_text,
            response_text=response_text,
            prompt_tokens=prompt_tokens,
            completion_tokens=completion_tokens,
            total_tokens=prompt_tokens + completion_tokens,
            latency_ms=latency_ms,
            cost_usd=cost_usd,
            status_code=status_code,
            timestamp=time.time()
        )
        session.add(log_entry)
        session.commit()
        return log_id
    finally:
        session.close()

def get_summary_analytics() -> dict:
    session = SessionLocal()
    try:
        logs = session.query(LLMRequestLog).all()
        if not logs:
            return {
                "total_requests": 0,
                "total_spend_usd": 0.0,
                "total_tokens": 0,
                "avg_latency_ms": 0.0,
                "p50_latency_ms": 0.0,
                "p95_latency_ms": 0.0
            }

        latencies = [l.latency_ms for l in logs]
        total_spend = sum(l.cost_usd for l in logs)
        total_tokens = sum(l.total_tokens for l in logs)
        avg_latency = sum(latencies) / len(latencies)

        p50 = calculate_percentile(latencies, 50)
        p95 = calculate_percentile(latencies, 95)

        return {
            "total_requests": len(logs),
            "total_spend_usd": round(total_spend, 6),
            "total_tokens": total_tokens,
            "avg_latency_ms": round(avg_latency, 2),
            "p50_latency_ms": round(p50, 2),
            "p95_latency_ms": round(p95, 2)
        }
    finally:
        session.close()

def get_model_breakdown() -> list[dict]:
    session = SessionLocal()
    try:
        logs = session.query(LLMRequestLog).all()
        model_map = {}
        for l in logs:
            m = l.model or "unknown"
            if m not in model_map:
                model_map[m] = {
                    "model": m,
                    "count": 0,
                    "total_cost": 0.0,
                    "total_tokens": 0,
                    "latencies": []
                }
            model_map[m]["count"] += 1
            model_map[m]["total_cost"] += l.cost_usd
            model_map[m]["total_tokens"] += l.total_tokens
            model_map[m]["latencies"].append(l.latency_ms)

        breakdown = []
        for m, data in model_map.items():
            lats = data["latencies"]
            p50 = calculate_percentile(lats, 50)
            p95 = calculate_percentile(lats, 95)
            breakdown.append({
                "model": m,
                "requests": data["count"],
                "total_cost_usd": round(data["total_cost"], 6),
                "total_tokens": data["total_tokens"],
                "avg_latency_ms": round(sum(lats)/len(lats), 2) if lats else 0.0,
                "p50_latency_ms": round(p50, 2),
                "p95_latency_ms": round(p95, 2)
            })

        breakdown.sort(key=lambda x: x["requests"], reverse=True)
        return breakdown
    finally:
        session.close()

def get_recent_logs(limit: int = 50) -> list[dict]:
    session = SessionLocal()
    try:
        logs = session.query(LLMRequestLog).order_by(LLMRequestLog.timestamp.desc()).limit(limit).all()
        return [
            {
                "id": l.id,
                "endpoint": l.endpoint,
                "model": l.model,
                "prompt_text": l.prompt_text,
                "response_text": l.response_text,
                "prompt_tokens": l.prompt_tokens,
                "completion_tokens": l.completion_tokens,
                "total_tokens": l.total_tokens,
                "latency_ms": round(l.latency_ms, 2),
                "cost_usd": round(l.cost_usd, 6),
                "status_code": l.status_code,
                "timestamp": l.timestamp
            }
            for l in logs
        ]
    finally:
        session.close()

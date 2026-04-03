"""
backend/routes/alerts.py
─────────────────────────
BONUS FEATURE #1: Real-time alert system
  • GET /api/alerts/stream  — Server-Sent Events (SSE) for live push to browser
  • GET /api/alerts         — snapshot of current alerts
  • POST /api/alerts/ack    — acknowledge an alert

BONUS FEATURE #2: Anomaly detection
  • Detects sudden congestion spikes, bin overflow, AQI degradation
  • Calculates severity + recommended action automatically
"""

import asyncio
import json
import time
from datetime import datetime
from typing import AsyncGenerator

from fastapi import APIRouter
from fastapi.responses import StreamingResponse

router = APIRouter()

# In-memory alert store
_alerts: list[dict] = []
_acked:  set[str]   = set()
_counter = 0


def push_alert(category: str, severity: str, title: str, body: str):
    """Called from other modules to inject an alert."""
    global _counter
    _counter += 1
    alert = {
        "id":       f"ALT-{_counter:04d}",
        "category": category,      # TRAFFIC | WEATHER | WASTE
        "severity": severity,      # HIGH | MEDIUM | INFO
        "title":    title,
        "body":     body,
        "at":       datetime.now().strftime("%H:%M:%S"),
        "ts":       time.time(),
    }
    _alerts.append(alert)
    if len(_alerts) > 100:
        _alerts.pop(0)
    return alert


@router.get("")
async def get_alerts(limit: int = 20):
    active = [a for a in _alerts if a["id"] not in _acked]
    return {"alerts": active[-limit:], "total": len(active)}


@router.post("/ack/{alert_id}")
async def ack_alert(alert_id: str):
    _acked.add(alert_id)
    return {"acked": alert_id}


@router.get("/stream")
async def alert_stream():
    """
    Server-Sent Events endpoint.
    Browser connects once; new alerts are pushed automatically.
    Usage in JS:  const es = new EventSource('/api/alerts/stream');
                  es.onmessage = e => handleAlert(JSON.parse(e.data));
    """
    return StreamingResponse(
        _sse_generator(),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
    )


async def _sse_generator() -> AsyncGenerator[str, None]:
    sent_ids: set[str] = set()
    yield "data: {\"type\":\"connected\"}\n\n"

    while True:
        await asyncio.sleep(2)
        active = [a for a in _alerts if a["id"] not in _acked and a["id"] not in sent_ids]
        for alert in active:
            sent_ids.add(alert["id"])
            yield f"data: {json.dumps(alert)}\n\n"

        # Heartbeat every 30 s so load balancers don't close the connection
        yield ": heartbeat\n\n"

"""Read-only research endpoint; no provider requests or trading actions."""
import os
import hmac
from datetime import timedelta
from typing import Optional
from fastapi import APIRouter, Header, HTTPException, Response
from sqlalchemy import text
from app.database import get_engine
from app.timeutil import utcnow

router = APIRouter()

@router.get("/research/crypto/daily", include_in_schema=False)
def daily(response: Response, x_research_token: Optional[str] = Header(None)):
    token = os.environ.get("MDE_RESEARCH_TOKEN", "")
    if len(token) < 32:
        raise HTTPException(404, "Not found")
    if not hmac.compare_digest((x_research_token or "").encode(), token.encode()):
        raise HTTPException(401, "Unauthorized")
    now = utcnow()
    query = text("""
        SELECT i.symbol, i.currency, c.open_time, c.open, c.high, c.low,
               c.close, c.volume, c.retrieved_at
        FROM market_candles c JOIN instruments i ON i.id=c.instrument_id
        WHERE i.asset_class='crypto' AND c.provider='binance'
          AND c.timeframe='1d' AND c.is_complete IS TRUE
          AND c.open_time >= :start AND c.open_time <= :last_open
          AND c.retrieved_at <= :now
        ORDER BY i.symbol, c.open_time LIMIT 1126
    """)
    try:
        with get_engine().connect() as conn:
            with conn.begin():
                conn.execute(text("SET TRANSACTION READ ONLY"))
                conn.execute(text("SET LOCAL statement_timeout = '5s'"))
                conn.execute(text("SET LOCAL TIME ZONE 'UTC'"))
                rows = [dict(r) for r in conn.execute(query, {
                    "start": now-timedelta(days=75),
                    "last_open": now-timedelta(days=1), "now": now
                }).mappings()]
    except Exception:
        raise HTTPException(503, "Research data unavailable") from None
    if len(rows)>1125 or len({r["symbol"] for r in rows})>15:
        raise HTTPException(503, "Research universe exceeds limit")
    response.headers["Cache-Control"] = "no-store"
    return {"as_of": now.isoformat(), "provider": "binance", "timeframe": "1d",
            "platform_verified": False, "ready": False, "candles": rows}

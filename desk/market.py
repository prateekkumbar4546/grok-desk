"""Market data for Grok Desk — paper only.

Free sources first: Yahoo Finance chart API (no key), then Stooq daily
CSV (no key). Stooq currently returns a JS bot-check page to plain
requests, so Yahoo is the working live route as of 2026-11-03. If both
are unavailable, fall back to clearly-labelled deterministic demo data
so the desk still runs and its logic can be tested. Demo data is NEVER
presented as real market data.
"""
from __future__ import annotations

import hashlib
import math
import os
from datetime import date, timedelta

import requests

CACHE_DIR = os.path.join(os.path.dirname(__file__), "..", "data", "cache")


def _demo_series(ticker: str, days: int = 120):
    """Deterministic demo prices: same ticker -> same series, every run."""
    seed = int(hashlib.sha256(ticker.encode()).hexdigest()[:8], 16)
    prices, volumes = [], []
    price = 100.0 + (seed % 80)
    for i in range(days):
        # Gentle pseudo-random walk, fully deterministic.
        seed = (seed * 1103515245 + 12345) % (2**31)
        drift = ((seed % 200) - 96) / 1000.0
        price = max(5.0, price * (1 + drift))
        vol = 1_000_000 + (seed % 2_000_000)
        prices.append(round(price, 2))
        volumes.append(vol)
    start = date.today() - timedelta(days=days)
    rows = [
        {"date": (start + timedelta(days=i)).isoformat(), "close": p, "volume": v}
        for i, (p, v) in enumerate(zip(prices, volumes))
    ]
    return rows


def fetch_daily(ticker: str, use_demo: bool = False):
    """Return (rows, source) where rows are {date, close, volume} dicts.

    source is 'stooq' or 'demo'. Raises only on a bad ticker string;
    network failure degrades to demo, it does not crash the desk.
    """
    ticker = ticker.strip().upper()
    if not ticker.isalpha() or len(ticker) > 6:
        raise ValueError(f"Invalid ticker: {ticker!r}")
    if use_demo:
        return _demo_series(ticker), "demo"

    os.makedirs(CACHE_DIR, exist_ok=True)
    # Route 1: Yahoo Finance chart API (no key, working 2026-11-03).
    try:
        r = requests.get(
            f"https://query1.finance.yahoo.com/v8/finance/chart/{ticker}?range=6mo&interval=1d",
            timeout=15, headers={"User-Agent": "Mozilla/5.0"})
        r.raise_for_status()
        res = r.json()["chart"]["result"][0]
        stamps = res["timestamp"]
        quote = res["indicators"]["quote"][0]
        rows = []
        from datetime import datetime, timezone
        for ts, close, vol in zip(stamps, quote["close"], quote["volume"]):
            if close is None:
                continue
            rows.append({"date": datetime.fromtimestamp(ts, tz=timezone.utc).date().isoformat(),
                         "close": round(float(close), 2),
                         "volume": int(vol or 0)})
        if len(rows) >= 30:
            return rows, "yahoo"
    except Exception:
        pass
    # Route 2: Stooq daily CSV.
    url = f"https://stooq.com/q/d/l/?s={ticker.lower()}.us&i=d"
    try:
        r = requests.get(url, timeout=15, headers={"User-Agent": "grok-desk-paper/1.0"})
        r.raise_for_status()
        lines = [ln.strip() for ln in r.text.strip().splitlines() if ln.strip()]
        rows = []
        for ln in lines[1:]:  # skip header
            parts = ln.split(",")
            if len(parts) < 6:
                continue
            try:
                rows.append(
                    {"date": parts[0], "close": float(parts[4]), "volume": int(float(parts[5]))}
                )
            except ValueError:
                continue
        if len(rows) >= 30:
            cache = os.path.join(CACHE_DIR, f"{ticker}.csv")
            with open(cache, "w") as f:
                f.write("date,close,volume\n")
                for row in rows:
                    f.write(f"{row['date']},{row['close']},{row['volume']}\n")
            return rows, "stooq"
    except Exception:
        pass
    return _demo_series(ticker), "demo"


def indicators(rows):
    """SMA-20, SMA-50, RSI-14, volume ratio, 5-day return. Pure functions."""
    closes = [r["close"] for r in rows]
    vols = [r["volume"] for r in rows]
    n = len(closes)
    sma20 = sum(closes[-20:]) / min(20, n)
    sma50 = sum(closes[-50:]) / min(50, n)
    avg_vol20 = sum(vols[-21:-1]) / max(1, len(vols[-21:-1])) if n > 1 else vols[-1]
    vol_ratio = vols[-1] / avg_vol20 if avg_vol20 else 1.0
    ret5 = (closes[-1] / closes[-6] - 1) if n >= 6 else 0.0
    # RSI-14, Wilder-smoothed approximation on gains/losses.
    gains, losses = [], []
    for i in range(max(1, n - 14), n):
        d = closes[i] - closes[i - 1]
        gains.append(max(d, 0.0))
        losses.append(max(-d, 0.0))
    ag = sum(gains) / max(1, len(gains))
    al = sum(losses) / max(1, len(losses))
    rsi = 100 - (100 / (1 + ag / al)) if al else 100.0
    return {
        "last": closes[-1],
        "prev": closes[-2] if n > 1 else closes[-1],
        "sma20": round(sma20, 2),
        "sma50": round(sma50, 2),
        "rsi14": round(rsi, 1),
        "vol_ratio": round(vol_ratio, 2),
        "ret5_pct": round(ret5 * 100, 2),
        "last_date": rows[-1]["date"],
    }


def place_live_order(*args, **kwargs):
    """Hard guard: this build can NEVER place a real order."""
    raise RuntimeError(
        "Live trading is disabled in Grok Desk by design. "
        "This build is paper-only; a live broker route needs a separate, "
        "explicitly approved build with its own guardrails."
    )

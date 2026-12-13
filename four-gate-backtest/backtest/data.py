"""Free daily bars from the public Yahoo chart endpoint, cached to disk.

Read-only. No account, no key, no paid data. One symbol at a time with backoff.
"""
from __future__ import annotations

import json
import os
import time
import urllib.parse
import urllib.request
from datetime import datetime, timezone

import numpy as np
import pandas as pd

CHART_URL = (
    "https://query2.finance.yahoo.com/v8/finance/chart/{sym}"
    "?interval=1d&period1={p1}&period2={p2}&events=div%2Csplit"
)
UA = {"User-Agent": "Mozilla/5.0 (research; read-only)"}


def _cache_path(cache_dir: str, sym: str) -> str:
    return os.path.join(cache_dir, sym.replace("^", "_") + ".json")


def fetch_daily(sym: str, start: str, end: str, cache_dir: str, max_attempts: int = 3) -> dict:
    """Return raw chart JSON for sym, using the cache when present."""
    os.makedirs(cache_dir, exist_ok=True)
    path = _cache_path(cache_dir, sym)
    if os.path.exists(path):
        with open(path) as f:
            return json.load(f)
    p1 = int(datetime.fromisoformat(start).replace(tzinfo=timezone.utc).timestamp())
    p2 = int(datetime.fromisoformat(end).replace(tzinfo=timezone.utc).timestamp())
    url = CHART_URL.format(sym=urllib.parse.quote(sym), p1=p1, p2=p2)
    last_err = None
    for attempt in range(max_attempts):  # fleet rule 8: max 3 attempts
        try:
            req = urllib.request.Request(url, headers=UA)
            with urllib.request.urlopen(req, timeout=30) as resp:
                raw = json.loads(resp.read().decode())
            if raw.get("chart", {}).get("error"):
                raise RuntimeError(str(raw["chart"]["error"]))
            raw["_fetched_utc"] = datetime.now(timezone.utc).isoformat()
            raw["_url"] = url
            with open(path, "w") as f:
                json.dump(raw, f)
            return raw
        except Exception as e:  # noqa: BLE001
            last_err = e
            time.sleep(5 * (attempt + 1))
    raise RuntimeError(f"BLOCKED fetching {sym} after {max_attempts} attempts: {last_err}")


def to_frame(raw: dict) -> pd.DataFrame:
    """Chart JSON -> DataFrame indexed by session date (exchange-local)."""
    res = raw["chart"]["result"][0]
    ts = res.get("timestamp") or []
    if not ts:
        return pd.DataFrame(columns=["open", "high", "low", "close", "adjclose", "volume"])
    q = res["indicators"]["quote"][0]
    adj = res["indicators"].get("adjclose", [{}])[0].get("adjclose") or q["close"]
    gmt = res["meta"].get("gmtoffset", -18000)
    idx = pd.to_datetime(np.array(ts) + gmt, unit="s").normalize()
    df = pd.DataFrame(
        {
            "open": q["open"], "high": q["high"], "low": q["low"], "close": q["close"],
            "adjclose": adj, "volume": q["volume"],
        },
        index=idx,
    ).astype(float)
    df = df[~df.index.duplicated(keep="last")].dropna(subset=["open", "high", "low", "close"])
    # Back-adjust OHLC by the adjclose/close ratio so splits and dividends don't create fake gaps.
    ratio = (df["adjclose"] / df["close"]).replace([np.inf, -np.inf], np.nan).fillna(1.0)
    for c in ("open", "high", "low"):
        df[c + "_adj"] = df[c] * ratio
    df["close_adj"] = df["adjclose"]
    return df


if __name__ == "__main__":
    import sys
    import urllib.parse  # noqa: F401
    from backtest.config import UNIVERSE_ALL, REGIME_EXTRA, DATA_START, DATA_END, CACHE_DIR
    syms = list(dict.fromkeys(UNIVERSE_ALL + REGIME_EXTRA))
    ok, bad = [], []
    for s in syms:
        try:
            fetch_daily(s, DATA_START, DATA_END, CACHE_DIR)
            ok.append(s)
        except Exception as e:  # noqa: BLE001
            bad.append((s, str(e)))
        time.sleep(1.5)
    print("ok", len(ok), "failed", bad)
    sys.exit(0)

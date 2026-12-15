"""Indicators on closed daily bars. Wilder smoothing for RSI and ATR (Edge's assumption; ThinkScript smoothing is UNKNOWN in source)."""
from __future__ import annotations

import numpy as np
import pandas as pd


def wilder(s: pd.Series, n: int) -> pd.Series:
    return s.ewm(alpha=1.0 / n, adjust=False, min_periods=n).mean()


def rsi(close: pd.Series, n: int) -> pd.Series:
    d = close.diff()
    up = wilder(d.clip(lower=0), n)
    dn = wilder((-d).clip(lower=0), n)
    rs = up / dn.replace(0, np.nan)
    out = 100 - 100 / (1 + rs)
    return out.where(dn != 0, 100.0).where(up.notna())


def atr(high: pd.Series, low: pd.Series, close: pd.Series, n: int = 14) -> pd.Series:
    pc = close.shift(1)
    tr = pd.concat([high - low, (high - pc).abs(), (low - pc).abs()], axis=1).max(axis=1)
    return wilder(tr, n)


def stoch_full_k(high: pd.Series, low: pd.Series, close: pd.Series, k: int = 14, slow: int = 3) -> pd.Series:
    hh = high.rolling(k).max()
    ll = low.rolling(k).min()
    raw = 100 * (close - ll) / (hh - ll).replace(0, np.nan)
    return raw.rolling(slow).mean()


def macd_hist(close: pd.Series, fast: int = 12, slow: int = 26, sig: int = 9) -> pd.Series:
    m = close.ewm(span=fast, adjust=False).mean() - close.ewm(span=slow, adjust=False).mean()
    return m - m.ewm(span=sig, adjust=False).mean()


def ema_sma_seed(close: pd.Series, n: int) -> pd.Series:
    """EMA seeded with the first n-bar SMA (Edge regime-log method)."""
    vals = close.to_numpy(dtype=float)
    out = np.full(len(vals), np.nan)
    if len(vals) < n:
        return pd.Series(out, index=close.index)
    a = 2.0 / (n + 1)
    out[n - 1] = vals[:n].mean()
    for i in range(n, len(vals)):
        out[i] = a * vals[i] + (1 - a) * out[i - 1]
    return pd.Series(out, index=close.index)

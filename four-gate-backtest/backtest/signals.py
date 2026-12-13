"""Daily signals 1, 2, 4, 5 from Edge's spec (section 4). Output: +1 bull, -1 bear, 0 none, read at the bar's close."""
from __future__ import annotations

import numpy as np
import pandas as pd

from . import indicators as ind


def _ohlcv(df: pd.DataFrame):
    return df["open_adj"], df["high_adj"], df["low_adj"], df["close_adj"], df["volume"]


def s1_vol_compression_break(df: pd.DataFrame, body_max: float = 18, lookback: int = 5) -> pd.Series:
    """Prior bar body% < body_max; ATR(14) rising; close crosses above prior-N high (bull) / below prior-N low (bear)."""
    o, h, l, c, _ = _ohlcv(df)
    rng = (h - l).replace(0, np.nan)
    body = (c - o).abs() / rng * 100
    a = ind.atr(h, l, c, 14)
    hh = h.shift(1).rolling(lookback).max()
    ll = l.shift(1).rolling(lookback).min()
    base = (body.shift(1) < body_max) & (a > a.shift(1))
    bull = base & (c > hh) & (c.shift(1) <= hh.shift(1))
    bear = base & (c < ll) & (c.shift(1) >= ll.shift(1))
    return pd.Series(np.where(bull, 1, np.where(bear, -1, 0)), index=df.index)


def _transition(df: pd.DataFrame, rsi_len: int, vol_mult: float, bull: bool) -> pd.Series:
    _, h, l, c, v = _ohlcv(df)
    r = ind.rsi(c, rsi_len)
    k = ind.stoch_full_k(h, l, c, 14, 3)
    m = ind.macd_hist(c)
    if bull:
        now = (r > 50) & (k > 50) & (m > 0)
        prior = (r < 50) & (k < 50) & (m < 0)
        kcross = (k > 50) & (k.shift(1) <= 50)
    else:
        now = (r < 50) & (k < 50) & (m < 0)
        prior = (r > 50) & (k > 50) & (m > 0)
        kcross = (k < 50) & (k.shift(1) >= 50)
    within2 = prior.shift(1, fill_value=False) | prior.shift(2, fill_value=False)
    kc2 = kcross | kcross.shift(1, fill_value=False)
    sig = now & within2 & kc2
    if vol_mult and vol_mult > 0:
        sig &= v >= vol_mult * v.rolling(20).mean()
    first = sig & ~sig.shift(1, fill_value=False)
    return first.astype(int) * (1 if bull else -1)


def s2_rsm_transition_bull(df: pd.DataFrame, rsi_len: int = 7, vol_mult: float = 1.5) -> pd.Series:
    return _transition(df, rsi_len, vol_mult, True)


def s5_bearish_transition(df: pd.DataFrame, rsi_len: int = 7, vol_mult: float = 1.5) -> pd.Series:
    """Volume filter for S5 is UNKNOWN (U4); vol_mult=0 turns it off. Both are swept."""
    return _transition(df, rsi_len, vol_mult, False)


def s4_momentum_price_only(df: pd.DataFrame, rsi_len: int = 14, vol_mult: float = 1.5) -> pd.Series:
    """PROXY, IV filter missing: RSI(n) crosses 50 with volume >= mult x 20-day average. IV Rank >= 50 cannot be tested (U7)."""
    _, _, _, c, v = _ohlcv(df)
    r = ind.rsi(c, rsi_len)
    vol_ok = v >= vol_mult * v.rolling(20).mean()
    bull = (r > 50) & (r.shift(1) <= 50) & vol_ok
    bear = (r < 50) & (r.shift(1) >= 50) & vol_ok
    return pd.Series(np.where(bull, 1, np.where(bear, -1, 0)), index=df.index)


# Default settings are the spec's written values; grids are the parameter sweep for Gate 1 and the plateau check.
SIGNALS = {
    "S1": dict(name="Daily Vol Compression Break", fn=s1_vol_compression_break,
               default=dict(body_max=18, lookback=5),
               grid=dict(body_max=[12, 18, 24], lookback=[3, 5, 10]), sides="both"),
    "S2": dict(name="RSM Transition Daily (bullish)", fn=s2_rsm_transition_bull,
               default=dict(rsi_len=7, vol_mult=1.5),
               grid=dict(rsi_len=[5, 7, 9], vol_mult=[1.0, 1.5, 2.0]), sides="bull"),
    "S4": dict(name="Momentum Shift - price-only proxy (IV filter missing)", fn=s4_momentum_price_only,
               default=dict(rsi_len=14, vol_mult=1.5),
               grid=dict(rsi_len=[10, 14, 20], vol_mult=[1.25, 1.5, 2.0]), sides="both"),
    "S5": dict(name="Bearish Transition Daily", fn=s5_bearish_transition,
               default=dict(rsi_len=7, vol_mult=1.5),
               grid=dict(rsi_len=[5, 7, 9], vol_mult=[0.0, 1.5, 2.0]), sides="bear"),
}

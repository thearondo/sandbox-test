"""Positions, per-bar returns, regime tag and grading."""
from __future__ import annotations

import itertools

import numpy as np
import pandas as pd

from . import indicators as ind


def positions_from_signals(sig: np.ndarray, hold: int) -> np.ndarray:
    """Signal read at close t -> position held over bars t+1..t+hold (returned aligned to the bar the return is earned on).

    Rule 11: one open play per direction; a repeat signal restarts the hold; an opposite signal closes it and opens the other side.
    """
    n = len(sig)
    pos = np.zeros(n)
    cur, left = 0, 0
    for t in range(n):
        # position during bar t is decided at close t-1
        pos[t] = cur if left > 0 else 0
        if left > 0:
            left -= 1
        s = sig[t]
        if s != 0:
            cur, left = int(s), hold
        elif left == 0:
            cur = 0
    return pos


def log_returns(close: pd.Series) -> np.ndarray:
    r = np.log(close / close.shift(1)).to_numpy(dtype=float, copy=True)
    r[0] = 0.0
    return np.nan_to_num(r)


def regime_tag(spy: pd.DataFrame, qqq: pd.DataFrame) -> pd.Series:
    """UP / DOWN / MIXED from SPY and QQQ vs EMA20/EMA50 (SMA seed). Tag from close t applies to session t+1."""
    out = {}
    for k, df in (("spy", spy), ("qqq", qqq)):
        c = df["close"]
        e20, e50 = ind.ema_sma_seed(c, 20), ind.ema_sma_seed(c, 50)
        out[k + "_up"] = (c > e20) & (e20 > e50)
        out[k + "_dn"] = (c < e20) & (e20 < e50)
    d = pd.DataFrame(out).dropna()
    tag = np.where(d.spy_up & d.qqq_up, "UP", np.where(d.spy_dn & d.qqq_dn, "DOWN", "MIXED"))
    return pd.Series(tag, index=d.index)


def apply_regime_filter(sig: pd.Series, tag: pd.Series) -> pd.Series:
    """Keep bull signals in UP/MIXED and bear signals in DOWN/MIXED. Tag uses the prior session's close."""
    t = tag.shift(1).reindex(sig.index)
    keep = ((sig > 0) & t.isin(["UP", "MIXED"])) | ((sig < 0) & t.isin(["DOWN", "MIXED"]))
    return sig.where(keep, 0).astype(int)


def grid_combos(grid: dict, holds) -> list[dict]:
    keys = list(grid)
    out = []
    for vals in itertools.product(*[grid[k] for k in keys]):
        for h in holds:
            d = dict(zip(keys, vals))
            d["hold"] = h
            out.append(d)
    return out


def metrics(r: np.ndarray, pos: np.ndarray, sig: np.ndarray | None = None) -> dict:
    """Raw metrics on a per-bar strategy log-return series."""
    n = len(r)
    in_mkt = int((pos != 0).sum()) if pos is not None else int((r != 0).sum())
    eq = np.cumsum(r)
    dd = float((eq - np.maximum.accumulate(np.concatenate([[0.0], eq]))[1:]).min()) if n else 0.0
    sd = float(r.std(ddof=1)) if n > 1 else 0.0
    return {
        "bars": int(n),
        "bars_in_market": in_mkt,
        "signals": int((np.abs(sig) > 0).sum()) if sig is not None else None,
        "sum_log_return": float(r.sum()),
        "total_return_pct": float((np.exp(r.sum()) - 1) * 100),
        "mean_log_return_per_bar_bp": float(r.mean() * 1e4) if n else 0.0,
        "mean_log_return_per_market_bar_bp": float(r[pos != 0].mean() * 1e4) if in_mkt else 0.0,
        "ann_sharpe": float(r.mean() / sd * np.sqrt(252)) if sd > 0 else 0.0,
        "max_drawdown_log": dd,
    }


def grade_signals(df: pd.DataFrame, sig: pd.Series) -> list[dict]:
    """Rules v2 #8 grading for each signal: follow-through at 1/3/5/14 days, T1/T2 hits, 1.5x ATR line, MFE/MAE in ATR units."""
    h, l, c = df["high_adj"].to_numpy(), df["low_adj"].to_numpy(), df["close_adj"].to_numpy()
    a = ind.atr(df["high_adj"], df["low_adj"], df["close_adj"], 14).to_numpy()
    idx = np.flatnonzero(sig.to_numpy() != 0)
    out = []
    n = len(c)
    for i in idx:
        d = int(sig.iloc[i])
        if not np.isfinite(a[i]) or a[i] <= 0:
            continue
        e = c[i]
        t1, t2 = e + d * 0.5 * a[i], e + d * 1.0 * a[i]
        wrong = e - d * 1.5 * a[i]
        rec = {"date": str(sig.index[i].date()), "dir": d}
        for k in (1, 3, 5, 14):
            if i + k < n:
                mv = (c[i + k] - e) * d
                rec[f"ft{k}"] = "neutral" if abs(mv) < 0.25 * a[i] else ("win" if mv > 0 else "loss")
            else:
                rec[f"ft{k}"] = None
        end = min(n, i + 15)
        hit1 = hit2 = broke = None
        mfe = mae = 0.0
        for j in range(i + 1, end):
            fav = (h[j] - e) if d > 0 else (e - l[j])
            adv = (e - l[j]) if d > 0 else (h[j] - e)
            mfe, mae = max(mfe, fav), max(mae, adv)
            if broke is None and ((d > 0 and l[j] <= wrong) or (d < 0 and h[j] >= wrong)):
                broke = j - i
            if hit1 is None and ((d > 0 and h[j] >= t1) or (d < 0 and l[j] <= t1)):
                hit1 = j - i
            if hit2 is None and ((d > 0 and h[j] >= t2) or (d < 0 and l[j] <= t2)):
                hit2 = j - i
        rec.update(t1_day=hit1, t2_day=hit2, wrong_if_day=broke,
                   wrong_first=(broke is not None and (hit1 is None or broke < hit1)),
                   mfe_atr=mfe / a[i], mae_atr=mae / a[i], complete=(i + 14 < n))
        out.append(rec)
    return out


def summarize_grades(g: list[dict]) -> dict:
    done = [x for x in g if x["complete"]]
    if not done:
        return {"graded": 0}
    def rate(key, val):
        return sum(1 for x in done if x[key] == val) / len(done) * 100
    return {
        "graded": len(done),
        "ft5_win_pct": rate("ft5", "win"), "ft5_loss_pct": rate("ft5", "loss"), "ft5_neutral_pct": rate("ft5", "neutral"),
        "ft14_win_pct": rate("ft14", "win"),
        "t1_hit_pct": sum(1 for x in done if x["t1_day"] is not None) / len(done) * 100,
        "t2_hit_pct": sum(1 for x in done if x["t2_day"] is not None) / len(done) * 100,
        "wrong_if_first_pct": sum(1 for x in done if x["wrong_first"]) / len(done) * 100,
        "median_mfe_atr": float(np.median([x["mfe_atr"] for x in done])),
        "median_mae_atr": float(np.median([x["mae_atr"] for x in done])),
    }

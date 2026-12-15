"""Run the four-gate battery on free daily data and write results/ and site/.

Read-only research / paper test - not trade advice. No orders, no broker, no paid data.
"""
from __future__ import annotations

import json
import os
import sys
import time
from datetime import datetime
from zoneinfo import ZoneInfo

import numpy as np
import pandas as pd

from backtest import config as cfg
from backtest import data, engine, gates, paper_options
from backtest.signals import SIGNALS

FAST = "--fast" in sys.argv  # tests / smoke run: fewer shuffles
N2 = 50 if FAST else cfg.GATE2_SHUFFLES
N4 = 20 if FAST else cfg.GATE4_SHUFFLES
ET = ZoneInfo("America/New_York")


def load_all() -> dict[str, pd.DataFrame]:
    out = {}
    for s in cfg.UNIVERSE_ALL + cfg.REGIME_EXTRA:
        raw = data.fetch_daily(s, cfg.DATA_START, cfg.DATA_END, cfg.CACHE_DIR)
        out[s] = data.to_frame(raw)
    return out


def main() -> None:
    t0 = time.time()
    rng = np.random.default_rng(cfg.SEED)
    frames = load_all()
    spy = frames["SPY"]
    idx = spy.index[spy.index >= "2005-01-03"]
    tag = engine.regime_tag(frames["SPY"], frames["QQQ"])
    holds = cfg.PLACEHOLDERS["hold_bars_grid"][0]
    block = cfg.PLACEHOLDERS["shuffle_block_length_bars"][0]
    is_a, is_b = cfg.PLACEHOLDERS["in_sample_window"][0]
    hold_start = pd.Timestamp(cfg.PLACEHOLDERS["holdout_start"][0])
    train_len = 252 * cfg.PLACEHOLDERS["wf_train_years"][0]
    test_len = cfg.PLACEHOLDERS["wf_test_bars"][0]

    is_mask = (idx >= is_a) & (idx <= is_b)
    is_sl = np.flatnonzero(is_mask)
    stop = int(np.searchsorted(idx, hold_start))           # hold-out starts here, never touched
    first_test = int(is_sl[-1]) + 1
    # 4 calendar years of sessions = the in-sample length (about 1,007 bars), not a fixed 1,008
    train_len = min(train_len, len(is_sl))
    test_starts = list(range(first_test, stop, test_len))
    wf_years = (stop - first_test) / 252
    p4_bar = cfg.GATE4_P_BAR_2Y_PLUS if wf_years >= 2 else cfg.GATE4_P_BAR_1Y

    core = cfg.CORE_ETFS
    R = np.stack([engine.log_returns(frames[s]["close_adj"].reindex(idx).ffill()) for s in core])

    results = {"signals": {}, "meta": {}}
    for sid, spec in SIGNALS.items():
        combos = engine.grid_combos(spec["grid"], holds)
        shape = tuple(len(v) for v in spec["grid"].values()) + (len(holds),)
        for variant in ("no_regime_filter", "regime_filter"):
            P = np.zeros((len(combos), len(core), len(idx)))
            sigcount = np.zeros((len(combos),), dtype=int)
            sigs_is = np.zeros((len(combos),), dtype=int)
            cache = {}
            for ci, cmb in enumerate(combos):
                params = {k: v for k, v in cmb.items() if k != "hold"}
                key = tuple(sorted(params.items()))
                for ti, s in enumerate(core):
                    if (key, s) not in cache:
                        sig = spec["fn"](frames[s], **params).reindex(idx).fillna(0).astype(int)
                        if variant == "regime_filter":
                            sig = engine.apply_regime_filter(sig, tag)
                        cache[(key, s)] = sig.to_numpy()
                    sg = cache[(key, s)]
                    P[ci, ti] = engine.positions_from_signals(sg, cmb["hold"])
                    sigcount[ci] += int((sg[:stop] != 0).sum())
                    sigs_is[ci] += int((sg[is_sl] != 0).sum())
            S = gates.strat_returns(P, R)
            # Gate 1
            best, g1 = gates.gate1(S[:, is_sl])
            m1 = engine.metrics(S[best, is_sl], P[best][:, is_sl].any(axis=0).astype(float))
            m1["signals"] = int(sigs_is[best])
            g1_status = gates.gate1_status(g1["best_sum"], m1["signals"])
            # Plateau
            pl = gates.plateau(np.array(g1["grid_sums"]), shape, best)
            # Gate 2
            g2 = gates.gate2(P[:, :, is_sl], R[:, is_sl], g1["best_sum"], N2, block, rng)
            # Gate 3
            wf = gates.walk_forward(S[:, :stop], test_starts, train_len, test_len, stop)
            pos_oos = np.ones_like(wf["oos"])
            m3 = engine.metrics(wf["oos"], (wf["oos"] != 0).astype(float))
            pick_counts = pd.Series(wf["picks"]).value_counts().head(3)
            g3_status = "UNKNOWN (out-of-sample bar not set, U2)"
            # Gate 4
            g4 = gates.gate4(P, R, float(wf["oos"].sum()), test_starts, train_len, test_len, stop, N4, block, rng, p4_bar)
            # Overall, in check order; stop at first failure but log everything
            order = [("Gate 1", g1_status), ("Plateau", pl["status"]), ("Gate 2", g2["status"]),
                     ("Gate 3", g3_status), ("Gate 4", g4["status"])]
            first_fail = next((n for n, st in order if st.startswith("FAIL")), None)
            overall = (f"FAIL at {first_fail} (later gates logged for reference)" if first_fail
                       else "UNKNOWN - Gate 1, plateau and Gate 3 bars are not set; cannot be 4-GATE PASS")
            # buy-and-hold context for the same windows
            bh = R.mean(axis=0)
            results["signals"].setdefault(sid, {"name": spec["name"], "sides": spec["sides"],
                                                "default": spec["default"], "grid": spec["grid"],
                                                "holds": list(holds), "variants": {}})
            results["signals"][sid]["variants"][variant] = {
                "best_params_in_sample": combos[best],
                "gate1": {**m1, "status": g1_status},
                "plateau": pl,
                "gate2": g2,
                "gate3": {**m3, "test_windows": len(test_starts), "most_picked": {json.dumps(combos[int(k)]): int(v) for k, v in pick_counts.items()},
                          "status": g3_status},
                "gate4": g4,
                "overall": overall,
                "context_buy_hold_basket": {"in_sample_sum_log_return": float(bh[is_sl].sum()),
                                            "wf_sum_log_return": float(bh[first_test:stop].sum())},
                "signals_total_pre_holdout_best_combo": int(sigcount[best]),
            }
            print(sid, variant, overall, f"{time.time()-t0:.0f}s", flush=True)

    # Universe grading with the spec's default settings (Rules v2 #8), history before the hold-out only.
    uni = []
    for s in cfg.UNIVERSE_ALL:
        df = frames[s]
        df = df[(df.index >= "2005-01-03") & (df.index < hold_start)]
        if len(df) < 60:
            uni.append({"ticker": s, "first_bar": str(df.index[0].date()) if len(df) else None, "note": "too little history before hold-out"})
            continue
        liq = (df["close"] >= cfg.MIN_CLOSE) & (df["volume"].rolling(20).mean() >= cfg.MIN_AVG_VOLUME)
        row = {"ticker": s, "first_bar": str(df.index[0].date()), "bars": len(df),
               "group": "core" if s in cfg.CORE_ETFS else ("leveraged" if s in cfg.LEVERAGED_ALL else "stock/other"),
               "short_history": bool(df.index[0] > pd.Timestamp("2005-01-31"))}
        for sid, spec in SIGNALS.items():
            sig = spec["fn"](df, **spec["default"]).where(liq, 0).astype(int)
            row[sid] = engine.summarize_grades(engine.grade_signals(df, sig))
        uni.append(row)
    results["universe_grading"] = uni

    # Paper-options forward log: signals on the latest session, contract selection UNKNOWN.
    last = spy.index[-1]
    now_et = datetime.now(ET).strftime("%Y-%m-%d %I:%M %p ET")
    rows = []
    for s in cfg.UNIVERSE_ALL:
        df = frames[s]
        if df.index[-1] != last:
            continue
        liq_last = bool(df["close"].iloc[-1] >= cfg.MIN_CLOSE and df["volume"].tail(20).mean() >= cfg.MIN_AVG_VOLUME)
        if not liq_last:
            continue  # settled scan filters: close >= $30 and 20-day average volume >= 1,000,000
        for sid, spec in SIGNALS.items():
            v = int(spec["fn"](df, **spec["default"]).iloc[-1])
            if v:
                rows.append(paper_options.log_signal(paper_options.PaperRow(
                    edge_play_id=f"BT-{last.date()}-{s}-{sid}", logged_at_et=now_et, signal=sid, ticker=s,
                    direction="bull" if v > 0 else "bear", signal_bar_date=str(last.date()),
                    underlying_close=round(float(df["close"].iloc[-1]), 2)), chain=None))
    os.makedirs("results", exist_ok=True)
    plog = "results/paper_options_log.csv"
    if os.path.exists(plog):
        os.remove(plog)
    paper_options.append_rows(plog, rows)
    results["paper_options"] = {"session": str(last.date()), "rows": rows, "contract_rule": paper_options.CONTRACT_RULE}

    first_bars = {s: str(frames[s].index[0].date()) for s in frames}
    results["meta"] = {
        "label": "Read-only research / paper test - not trade advice",
        "run_at_et": now_et,
        "data_source": "Yahoo Finance public chart endpoint (free, daily bars), cached in data/raw",
        "data_first_session": str(idx[0].date()), "data_last_session": str(idx[-1].date()),
        "in_sample": [str(idx[is_sl[0]].date()), str(idx[is_sl[-1]].date())],
        "walk_forward": [str(idx[first_test].date()), str(idx[stop - 1].date())], "wf_years": round(wf_years, 2),
        "holdout": [str(idx[stop].date()), str(idx[-1].date())], "holdout_note": "untouched; not evaluated",
        "gate2_shuffles": N2, "gate4_shuffles": N4, "gate4_p_bar": p4_bar, "fast_mode": FAST,
        "placeholders": {k: {"value": v[0], "note": v[1]} for k, v in cfg.PLACEHOLDERS.items()},
        "open_items": cfg.OPEN_ITEMS, "not_testable": cfg.SIGNALS_NOT_TESTABLE,
        "first_bars": first_bars, "core_basket": cfg.CORE_ETFS, "seed": cfg.SEED,
        "runtime_s": round(time.time() - t0, 1),
        "survivorship_note": "Universe is today's list; no survivorship fix is possible on free data.",
        "cost_note": "GROSS of costs: U8 trading costs are UNKNOWN.",
    }
    with open("results/results.json", "w") as f:
        json.dump(results, f, indent=1, default=str)
    from backtest import report
    report.build("results/results.json", "site/index.html")
    print("done", f"{time.time()-t0:.0f}s")


if __name__ == "__main__":
    main()

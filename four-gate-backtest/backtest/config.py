"""Every setting in one place.

Values the owner has not decided are UNKNOWN (None) or a PLACEHOLDER that is
visibly flagged "PLACEHOLDER - not approved". Spec: Edge, 4-gate backtest spec,
Dec 13, 2026, section 7 (U1-U13).
"""
from __future__ import annotations

UNKNOWN = None
PLACEHOLDER_TAG = "PLACEHOLDER - not approved"

DATA_START = "2004-12-01"     # pull a month early so indicators warm up before 2005
DATA_END = "2026-12-13"       # exclusive; last full session in the pull is Fri Dec 11, 2026
CACHE_DIR = "data/raw"

# ---- Universe (spec section 2) -------------------------------------------
CORE_ETFS = ["SPY", "QQQ", "SMH", "IWM"]            # gates run on this equal-weight basket
LEVERAGED = ["TQQQ", "SOXL"]                         # reported separately, never pooled
# Edge shared universe as listed in the spec table (the table says 45 names; the list has 44).
EDGE_SHARED = [
    "SPY", "QQQ", "IWM", "TQQQ", "SOXL", "TNA", "SQQQ", "TECL", "FNGU", "LABU", "AAPL",
    "MSFT", "NVDA", "TSLA", "SPCX", "AMD", "MRNA", "CRWD", "PANW", "NFLX", "META", "AMZN",
    "GOOGL", "GOOG", "HOOD", "AVGO", "SMCI", "PLTR", "COIN", "MARA", "RIOT", "ARM", "MU",
    "INTC", "QCOM", "CRM", "ORCL", "ADBE", "NOW", "SNOW", "UBER", "LYFT", "RBLX", "SHOP",
]
LEVERAGED_ALL = ["TQQQ", "SOXL", "TNA", "SQQQ", "TECL", "FNGU", "LABU"]
UNIVERSE_ALL = list(dict.fromkeys(CORE_ETFS + EDGE_SHARED))
REGIME_EXTRA = ["^VIX"]

# Settled scan filters (scans doc): close >= $30, 20-day average volume >= 1,000,000.
MIN_CLOSE = 30.0
MIN_AVG_VOLUME = 1_000_000

# ---- Signals in this build --------------------------------------------------
SIGNALS_IN_BUILD = ["S1", "S2", "S4", "S5"]
SIGNALS_NOT_TESTABLE = {
    "S3": "0DTE ORB uses 30-minute bars; free history is about 60 days. NOT TESTABLE on free data - log forward only.",
    "S6": "Stochastic setup uses 1-hour bars (about 2 years free) and its trigger rule is UNKNOWN (U3). NOT TESTABLE on free data.",
    "S7": "RSI setup rules are UNKNOWN (U3). Not built.",
}

# ---- Open items (spec section 7) -------------------------------------------
OPEN_ITEMS = {
    "U1_plateau_required_and_order": UNKNOWN,
    "U2_gate1_excellent_bar": UNKNOWN,
    "U2_gate3_oos_bar": UNKNOWN,
    "U2_plateau_wide_rule": UNKNOWN,
    "U2_min_signal_count": UNKNOWN,
    "U2_shuffle_block_length": UNKNOWN,
    "U3_rsi_and_stochastic_setup_rules": UNKNOWN,
    "U4_signal5_volume_filter": UNKNOWN,
    "U5_intraday_windows_and_min_history": UNKNOWN,
    "U6_extended_hours_1h_depth": UNKNOWN,
    "U7_free_iv_rank_history": UNKNOWN,
    "U8_equity_cost_per_trade": UNKNOWN,
    "U8_option_slippage_and_fees": UNKNOWN,
    "U9_point_in_time_holdings": UNKNOWN,
    "U10_paper_options_rule": UNKNOWN,
    "U11_a17_variant": UNKNOWN,
    "U12_results_location": "Fleet/outputs/dev/sandbox-apps/2026/ (Forge proposal; Anchor to confirm)",
    "U13_data_terms_of_use": UNKNOWN,
}

# Gate pass bars. None = UNKNOWN -> gate status is reported UNKNOWN, never PASS.
GATE1_EXCELLENT_BAR = OPEN_ITEMS["U2_gate1_excellent_bar"]
GATE3_OOS_BAR = OPEN_ITEMS["U2_gate3_oos_bar"]
PLATEAU_RULE = OPEN_ITEMS["U2_plateau_wide_rule"]
MIN_SIGNAL_COUNT = OPEN_ITEMS["U2_min_signal_count"]

# Settled in the spec (article via Edge eval): permutation counts and p-bars.
GATE2_SHUFFLES = 1000
GATE2_P_BAR = 0.01
GATE4_SHUFFLES = 1000          # Edge: use 1,000 for any p < 1% bar
GATE4_P_BAR_1Y = 0.05
GATE4_P_BAR_2Y_PLUS = 0.01

# Values the engine needs to run at all. Each is flagged and shown on the page.
PLACEHOLDERS = {
    "shuffle_block_length_bars": (20, "U2 block length UNKNOWN; stationary bootstrap mean block 20 bars. " + PLACEHOLDER_TAG),
    "in_sample_window": (("2005-01-03", "2008-12-31"), "Gate 1/2 window = first 4 years of free data (article says 4 years; which 4 is not written). " + PLACEHOLDER_TAG),
    "wf_train_years": (4, "Article: 4-year train. Settled in the article; the spec allows 3 years where data is short."),
    "wf_test_bars": (21, "Article: test the next 30 days; step size UNKNOWN. 21 trading days (about 30 calendar days). " + PLACEHOLDER_TAG),
    "holdout_start": ("2026-01-02", "Untouched hold-out = 2026 sessions; hold-out length not written. " + PLACEHOLDER_TAG),
    "objective": ("sum_log_return", "Optimization objective not written; sum of per-bar log returns. " + PLACEHOLDER_TAG),
    "cost_per_side_bps": (0.0, "U8 trading costs UNKNOWN; results are GROSS of costs. " + PLACEHOLDER_TAG),
    "hold_bars_grid": ((1, 3, 5, 14), "Time exit UNKNOWN; hold N days swept over the settled grading horizons 1/3/5/14."),
    "gate_stop_rule": ("time exit only in gate returns", "ATR targets and 1.5x ATR line are graded separately (Rules v2 #8), not used in gate returns. " + PLACEHOLDER_TAG),
}

SEED = 20261213

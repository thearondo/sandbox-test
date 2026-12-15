import numpy as np
import pandas as pd
import pytest

from backtest import config as cfg, engine, gates, indicators as ind, paper_options
from backtest.signals import SIGNALS, s1_vol_compression_break


def frame(close, high=None, low=None, open_=None, vol=None):
    c = pd.Series(close, dtype=float, index=pd.bdate_range("2020-01-01", periods=len(close)))
    h = pd.Series(high if high is not None else c + 1, index=c.index, dtype=float)
    l = pd.Series(low if low is not None else c - 1, index=c.index, dtype=float)
    o = pd.Series(open_ if open_ is not None else c.shift(1).fillna(c.iloc[0]), index=c.index, dtype=float)
    v = pd.Series(vol if vol is not None else 2e6, index=c.index, dtype=float)
    return pd.DataFrame({"open": o, "high": h, "low": l, "close": c, "volume": v,
                         "open_adj": o, "high_adj": h, "low_adj": l, "close_adj": c})


def test_p_value_formula():
    assert gates.p_value(9, 1000) == pytest.approx(10 / 1001)
    assert gates.p_value(9, 1000) < 0.01
    assert gates.p_value(10, 1000) > 0.01
    assert gates.p_value(1, 200) == pytest.approx(2 / 201)


def test_block_permutation_is_a_permutation():
    rng = np.random.default_rng(1)
    p = gates.block_permutation(1000, 20, rng)
    assert sorted(p.tolist()) == list(range(1000))
    assert not np.array_equal(p, np.arange(1000))


def test_position_starts_next_bar_no_lookahead():
    sig = np.array([0, 1, 0, 0, 0, 0])
    pos = engine.positions_from_signals(sig, 2)
    assert pos.tolist() == [0, 0, 1, 1, 0, 0]


def test_repeat_restarts_and_opposite_flips():
    sig = np.array([1, 0, 1, 0, -1, 0, 0])
    pos = engine.positions_from_signals(sig, 2)
    assert pos.tolist() == [0, 1, 1, 1, 1, -1, -1]


def test_rsi_bounds_and_trend():
    c = pd.Series(np.linspace(100, 200, 100))
    r = ind.rsi(c, 7).dropna()
    assert (r <= 100).all() and (r >= 0).all()
    assert r.iloc[-1] > 90


def test_atr_constant_range():
    n = 60
    c = pd.Series(np.full(n, 100.0))
    a = ind.atr(c + 1, c - 1, c, 14)
    assert a.iloc[-1] == pytest.approx(2.0)


def test_s1_bull_breakout_after_tight_bar():
    # flat range, then a doji (tight body), then a wide bar closing above the 5-day high
    close = [100.0] * 30 + [100.2, 104.0]
    open_ = [100.0] * 30 + [100.1, 100.3]
    high = [101.0] * 30 + [101.0, 104.5]
    low = [99.0] * 30 + [99.0, 100.0]
    df = frame(close, high, low, open_)
    s = s1_vol_compression_break(df)
    assert s.iloc[-1] == 1
    assert (s.iloc[:-1] == 0).all()


def test_gate_status_never_pass_when_bar_unknown():
    assert cfg.GATE1_EXCELLENT_BAR is None
    assert gates.gate1_status(5.0, 100).startswith("UNKNOWN")
    assert gates.gate1_status(-0.1, 100).startswith("FAIL")
    pl = gates.plateau(np.arange(1, 9, dtype=float), (2, 4), 7)
    assert pl["status"].startswith("UNKNOWN")


def test_permutation_detects_real_edge_and_rejects_noise():
    rng = np.random.default_rng(7)
    T = 600
    R = rng.normal(0, 0.01, (1, T))
    # combo 0: perfect foresight of the next bar sign (an edge); combo 1: random positions
    P = np.zeros((2, 1, T))
    P[0, 0] = np.sign(R[0])
    P[1, 0] = rng.choice([-1, 0, 1], T)
    S = gates.strat_returns(P, R)
    best, g1 = gates.gate1(S)
    g2 = gates.gate2(P, R, g1["best_sum"], 200, 20, rng)
    assert g2["k_beat"] == 0
    Pn = P[1:2]
    Sn = gates.strat_returns(Pn, R)
    g2n = gates.gate2(Pn, R, Sn.sum(), 200, 20, rng)
    assert g2n["p_value"] > 0.01


def test_walk_forward_uses_only_past_for_selection():
    S = np.zeros((2, 100))
    S[0, :50] = 0.01   # combo 0 good early
    S[1, 50:] = 0.01   # combo 1 good late
    wf = gates.walk_forward(S, [50, 60, 70], 20, 10, 80)
    assert wf["picks"][0] == 0      # only saw the early half
    assert wf["picks"][-1] == 1


def test_signal_grids_include_defaults():
    for sid, s in SIGNALS.items():
        for k, v in s["default"].items():
            assert v in s["grid"][k], (sid, k)


def test_paper_options_unknown_without_selector():
    row = paper_options.PaperRow("id1", "2026-12-13 01:00 PM ET", "S1", "SPY", "bull", "2026-12-11", 600.0)
    out = paper_options.log_signal(row, chain=None)
    assert out["selection_status"].startswith("UNKNOWN")
    assert out["contract_symbol"] == "UNKNOWN"
    assert all(v is None for v in paper_options.CONTRACT_RULE.values())


def test_liquidity_gate():
    assert paper_options.liquidity_ok(1.00, 1.08, 1000)
    assert not paper_options.liquidity_ok(1.00, 1.20, 1000)
    assert not paper_options.liquidity_ok(1.00, 1.05, 999)
    assert not paper_options.liquidity_ok(1.00, 1.05, 1200, zero_dte=True)


def test_placeholders_are_flagged():
    for k, (val, note) in cfg.PLACEHOLDERS.items():
        if k in ("wf_train_years", "hold_bars_grid"):
            continue
        assert cfg.PLACEHOLDER_TAG in note, k


def _normalized(text: str) -> str:
    import unicodedata
    return unicodedata.normalize("NFKC", text).casefold()


def _banned_hits(text: str):
    import re
    norm = _normalized(text)
    words = (
        "forge", "anchor", "marshal", "sentinel", "tester", "builder", "proto",
        "coolify", "schwab", "claude", "cursor", "grok",
    )
    word_re = re.compile(r"\b(?:" + "|".join(words) + r")\b")
    phrases = ("fleet/", "sandbox-apps", "edge bot", "edge spec", "options desk chief")
    found = word_re.findall(norm)
    found += [p for p in phrases if p in norm]
    return found


def test_public_files_omit_internal_names(tmp_path):
    import pathlib
    from backtest.report import build

    root = pathlib.Path(__file__).resolve().parents[1]
    for folder in ("site", "results"):
        for path in (root / folder).rglob("*"):
            if not path.is_file():
                continue
            found = _banned_hits(path.read_text(encoding="utf-8"))
            assert not found, (str(path.relative_to(root)), found)

    out = tmp_path / "index.html"
    build(str(root / "results" / "results.json"), str(out))
    found = _banned_hits(out.read_text(encoding="utf-8"))
    assert not found, ("generated report", found)


def test_committed_page_matches_report():
    import pathlib
    from backtest.report import build

    root = pathlib.Path(__file__).resolve().parents[1]
    committed = (root / "site" / "index.html").read_text(encoding="utf-8")
    import tempfile
    with tempfile.TemporaryDirectory() as tmp:
        out = pathlib.Path(tmp) / "index.html"
        build(str(root / "results" / "results.json"), str(out))
        generated = out.read_text(encoding="utf-8")
    assert generated == committed


def test_page_states_results_are_hypothetical():
    import pathlib
    line = "Hypothetical backtest results, not actual trading. Past performance does not guarantee future results."
    root = pathlib.Path(__file__).resolve().parents[1]
    text = (root / "site" / "index.html").read_text(encoding="utf-8")
    assert line in text
    assert text.index(line) < text.index("<h2>Results by signal and gate</h2>")
    assert "hypothetical sum log ret" in text
    assert "Gate 1 hypothetical return" in text
    assert "hypothetical win5%" in text


def test_no_order_or_account_code_paths():
    import ast
    import pathlib
    banned = ["place_order", "submit_order", "/accounts", "broker", "api_key", "token"]
    allowed = {
        "__future__",
        "html", "json", "os", "itertools", "csv", "dataclasses", "typing",
        "time", "urllib", "datetime", "sys",
        "numpy", "pandas",
    }
    root = pathlib.Path(__file__).resolve().parents[1] / "backtest"
    for p in root.rglob("*.py"):
        txt = p.read_text(encoding="utf-8")
        low = txt.lower()
        for b in banned:
            assert b not in low, (p.name, b)
        tree = ast.parse(txt, filename=str(p))
        for node in ast.walk(tree):
            mods = []
            if isinstance(node, ast.Import):
                mods = [a.name.split(".")[0] for a in node.names]
            elif isinstance(node, ast.ImportFrom):
                if node.level and node.level > 0:
                    continue
                if not node.module or node.module.split(".")[0] == "backtest":
                    continue
                mods = [node.module.split(".")[0]]
            for mod in mods:
                assert mod in allowed, (p.name, mod)

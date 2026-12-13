"""Forward-only paper-options logger (spec section 6).

No historical chains exist on free data, so this only logs going forward.
The contract-selection rule is UNKNOWN (U10, owner Options Desk Chief): the
selector is pluggable and defaults to None. With no selector, every row is
logged with contract fields "UNKNOWN" and reason "selection rule not set".
Never places, stages or drafts an order. Never writes the ODC ledger.
"""
from __future__ import annotations

import csv
import os
from dataclasses import dataclass, asdict, field
from typing import Callable, Optional

from . import config as cfg

# Settled liquidity gate (scans doc)
MAX_SPREAD_PCT_OF_MID = 10.0
MIN_OPEN_INTEREST = 1000
MIN_OPEN_INTEREST_0DTE = 1500

# U10 - all UNKNOWN until Options Desk Chief decides. No defaults.
CONTRACT_RULE = {
    "structure": cfg.UNKNOWN,          # single leg vs debit spread
    "dte_band": cfg.UNKNOWN,
    "delta_or_strike": cfg.UNKNOWN,
    "premium_target": cfg.UNKNOWN,
    "premium_stop": cfg.UNKNOWN,
    "event_hold_rule": cfg.UNKNOWN,
    "slippage_and_fees": cfg.UNKNOWN,  # U8
}

Selector = Callable[[dict, list], Optional[dict]]  # (signal_row, chain_snapshot) -> chosen contract or None
SELECTOR: Optional[Selector] = None                 # pluggable; stays None until U10 is decided

FIELDS = [
    "edge_play_id", "logged_at_et", "signal", "ticker", "direction", "signal_bar_date", "underlying_close",
    "selection_status", "contract_symbol", "expiry", "strike", "right", "bid", "ask", "mid", "open_interest",
    "iv", "delta", "liquidity_gate", "entry_mid", "entry_conservative_ask", "exit_mid", "exit_conservative_bid",
    "pnl_mid", "pnl_conservative", "chain_source", "chain_seen_et", "note",
]


@dataclass
class PaperRow:
    edge_play_id: str
    logged_at_et: str
    signal: str
    ticker: str
    direction: str
    signal_bar_date: str
    underlying_close: float
    selection_status: str = "UNKNOWN - selection rule not set (U10)"
    note: str = "Paper only. Not an order, not a trade package."
    extra: dict = field(default_factory=dict)

    def row(self) -> dict:
        d = {k: "UNKNOWN" for k in FIELDS}
        base = asdict(self)
        base.pop("extra")
        d.update(base)
        d.update(self.extra)
        return d


def liquidity_ok(bid: float, ask: float, oi: int, zero_dte: bool = False) -> bool:
    mid = (bid + ask) / 2
    if mid <= 0:
        return False
    spread_pct = (ask - bid) / mid * 100
    return spread_pct <= MAX_SPREAD_PCT_OF_MID and oi >= (MIN_OPEN_INTEREST_0DTE if zero_dte else MIN_OPEN_INTEREST)


def log_signal(row: PaperRow, chain: list | None, selector: Optional[Selector] = None) -> dict:
    sel = selector if selector is not None else SELECTOR
    if sel is None:
        return row.row()
    if not chain:
        row.selection_status = "no chain snapshot"
        return row.row()
    pick = sel(row.row(), chain)
    if pick is None:
        row.selection_status = "no contract"
        return row.row()
    gate = liquidity_ok(pick["bid"], pick["ask"], pick["open_interest"])
    mid = (pick["bid"] + pick["ask"]) / 2
    row.selection_status = "selected" if gate else "no contract (liquidity gate)"
    row.extra = {**pick, "mid": mid, "liquidity_gate": "PASS" if gate else "FAIL",
                 "entry_mid": mid if gate else "", "entry_conservative_ask": pick["ask"] if gate else ""}
    return row.row()


def append_rows(path: str, rows: list[dict]) -> None:
    new = not os.path.exists(path)
    os.makedirs(os.path.dirname(path) or ".", exist_ok=True)
    with open(path, "a", newline="") as f:
        w = csv.DictWriter(f, fieldnames=FIELDS, extrasaction="ignore")
        if new:
            w.writeheader()
        for r in rows:
            w.writerow(r)

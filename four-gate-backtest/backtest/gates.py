"""The four gates plus the plateau check (spec section 5), in check order:
Gate 1 -> plateau -> Gate 2 -> Gate 3 -> Gate 4.

A gate whose bar is UNKNOWN never reports PASS. Raw metrics are always reported.
"""
from __future__ import annotations

import numpy as np

from . import config as cfg


def p_value(k: int, n: int) -> float:
    """(k + 1) / (N + 1), k = shuffles that beat or tie the real result."""
    return (k + 1) / (n + 1)


def block_permutation(n: int, mean_block: int, rng: np.random.Generator) -> np.ndarray:
    """Cut 0..n-1 into blocks with geometric lengths (mean mean_block) and shuffle the block order.
    Keeps short-run volatility clustering; every bar is used exactly once."""
    cuts = [0]
    while cuts[-1] < n:
        cuts.append(min(n, cuts[-1] + int(rng.geometric(1.0 / mean_block))))
    blocks = [np.arange(a, b) for a, b in zip(cuts[:-1], cuts[1:])]
    order = rng.permutation(len(blocks))
    return np.concatenate([blocks[i] for i in order])


def strat_returns(P: np.ndarray, R: np.ndarray) -> np.ndarray:
    """P: combos x tickers x bars positions; R: tickers x bars log returns -> combos x bars equal-weight basket returns."""
    return np.einsum("cit,it->ct", P, R) / P.shape[1]


def gate1(S_is: np.ndarray) -> tuple[int, dict]:
    sums = S_is.sum(axis=1)
    best = int(np.argmax(sums))
    return best, {"best_sum": float(sums[best]), "grid_sums": sums.tolist()}


def gate1_status(best_sum: float, signals: int) -> str:
    if best_sum <= 0:
        return "FAIL (at or below the no-signal baseline of 0)"
    if cfg.MIN_SIGNAL_COUNT is not None and signals < cfg.MIN_SIGNAL_COUNT:
        return "FAIL (too few signals)"
    if cfg.GATE1_EXCELLENT_BAR is None:
        return "UNKNOWN (pass bar not set, U2)"
    return "PASS" if best_sum >= cfg.GATE1_EXCELLENT_BAR else "FAIL"


def plateau(grid_sums: np.ndarray, shape: tuple[int, ...], best: int) -> dict:
    g = np.asarray(grid_sums).reshape(shape)
    bi = np.unravel_index(best, shape)
    neigh = []
    for ax in range(len(shape)):
        for step in (-1, 1):
            j = list(bi)
            j[ax] += step
            if 0 <= j[ax] < shape[ax]:
                neigh.append(float(g[tuple(j)]))
    bestv = float(g[bi])
    return {
        "share_of_grid_positive_pct": float((g > 0).mean() * 100),
        "neighbors": len(neigh),
        "neighbor_median_sum": float(np.median(neigh)) if neigh else None,
        "neighbor_min_sum": float(min(neigh)) if neigh else None,
        "neighbor_median_over_best": float(np.median(neigh) / bestv) if neigh and bestv > 0 else None,
        "best_on_grid_edge": any(i in (0, s - 1) for i, s in zip(bi, shape)),
        "status": "UNKNOWN (plateau rule not set, U2; required-or-not is U1)",
    }


def gate2(P_is: np.ndarray, R_is: np.ndarray, real_best: float, n_shuffles: int, block: int, rng) -> dict:
    T = R_is.shape[1]
    beat = 0
    maxes = np.empty(n_shuffles)
    for s in range(n_shuffles):
        perm = block_permutation(T, block, rng)
        m = strat_returns(P_is, R_is[:, perm]).sum(axis=1).max()  # re-optimize on the shuffled path
        maxes[s] = m
        beat += int(m >= real_best)
    p = p_value(beat, n_shuffles)
    return {"shuffles": n_shuffles, "k_beat": beat, "p_value": p, "p_bar": cfg.GATE2_P_BAR,
            "shuffle_best_median": float(np.median(maxes)),
            "status": _perm_status(p, cfg.GATE2_P_BAR)}


def _perm_status(p: float, bar: float) -> str:
    tag = "provisional: block length and costs are PLACEHOLDER"
    return f"MEETS P-BAR ({tag})" if p < bar else f"FAIL (p at or above bar; {tag})"


def walk_forward(S: np.ndarray, test_starts: list[int], train_len: int, test_len: int, stop: int) -> dict:
    """Re-optimize on each train window (objective: sum), trade the next test window, stitch the out-of-sample returns."""
    C, T = S.shape
    cs = np.concatenate([np.zeros((C, 1)), np.cumsum(S, axis=1)], axis=1)
    oos = []
    picks = []
    for s in test_starts:
        e = min(s + test_len, stop)
        tr = cs[:, s] - cs[:, s - train_len]
        c = int(np.argmax(tr))
        picks.append(c)
        oos.append(S[c, s:e])
    return {"oos": np.concatenate(oos) if oos else np.zeros(0), "picks": picks}


def gate4(P: np.ndarray, R: np.ndarray, real_oos_sum: float, test_starts, train_len, test_len, stop,
          n_shuffles: int, block: int, rng, p_bar: float) -> dict:
    first = test_starts[0]
    beat = 0
    sums = np.empty(n_shuffles)
    for s in range(n_shuffles):
        perm = block_permutation(stop - first, block, rng) + first
        Rp = R.copy()
        Rp[:, first:stop] = R[:, perm]
        Sp = strat_returns(P[:, :, :stop], Rp[:, :stop])
        wf = walk_forward(Sp, test_starts, train_len, test_len, stop)
        sums[s] = wf["oos"].sum()
        beat += int(sums[s] >= real_oos_sum)
    p = p_value(beat, n_shuffles)
    return {"shuffles": n_shuffles, "k_beat": beat, "p_value": p, "p_bar": p_bar,
            "shuffle_oos_median": float(np.median(sums)), "status": _perm_status(p, p_bar)}

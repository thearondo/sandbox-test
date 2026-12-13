"""Static, read-only results page (no scripts, no forms, no external requests)."""
from __future__ import annotations

import html
import json
import os


def _f(x, nd=2):
    if x is None:
        return "UNKNOWN"
    if isinstance(x, float):
        return f"{x:.{nd}f}"
    return html.escape(str(x))


def _cls(status: str) -> str:
    s = status.upper()
    if s.startswith("FAIL"):
        return "fail"
    if s.startswith("MEETS"):
        return "meets"
    return "unk"


def build(results_path: str, out_path: str) -> None:
    with open(results_path) as f:
        R = json.load(f)
    m = R["meta"]
    def e(x):
        return html.escape(str(x))
    parts = [f"""<!doctype html><html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<meta name="robots" content="noindex,nofollow">
<title>Four-gate backtest - read-only research</title>
<style>
body{{font:15px/1.5 system-ui,sans-serif;margin:0;background:#f7f7f5;color:#1d1d1f}}
main{{max-width:1100px;margin:auto;padding:16px}}
.banner{{background:#7a1f1f;color:#fff;padding:12px 16px;font-weight:700;text-align:center}}
table{{border-collapse:collapse;width:100%;margin:8px 0 20px;background:#fff;font-size:13px}}
th,td{{border:1px solid #ddd;padding:5px 7px;text-align:left;vertical-align:top}}
th{{background:#eee}} .fail{{color:#9b1c1c;font-weight:600}} .meets{{color:#14532d;font-weight:600}} .unk{{color:#8a5a00;font-weight:600}}
.ph{{background:#fff4d6}} code{{font-size:12px}} h2{{margin-top:28px}} .note{{color:#555;font-size:13px}}
.wrap{{overflow-x:auto}}
</style></head><body>
<div class="banner">Read-only research / paper test &ndash; not trade advice</div><main>
<h1>Four-gate backtest: daily stock and ETF signals</h1>
<p class="note">Run {e(m['run_at_et'])}. Data: {e(m['data_first_session'])} to {e(m['data_last_session'])} (daily). In-sample {e(' to '.join(m['in_sample']))}; walk-forward {e(' to '.join(m['walk_forward']))} ({m['wf_years']} years); hold-out {e(' to '.join(m['holdout']))} untouched. Gates run on an equal-weight basket of {e(', '.join(m['core_basket']))}. {e(m['cost_note'])} {e(m['survivorship_note'])}</p>
<p class="note">Gate order: Gate 1 (in-sample excellence) &rarr; plateau check &rarr; Gate 2 (in-sample permutation, {m['gate2_shuffles']} shuffles, p&lt;1%) &rarr; Gate 3 (walk-forward) &rarr; Gate 4 (walk-forward permutation, {m['gate4_shuffles']} shuffles, p&lt;{m['gate4_p_bar']}). A gate whose pass bar is not set shows UNKNOWN, never PASS.</p>
"""]
    parts.append("<h2>Results by signal and gate</h2><div class='wrap'><table><tr><th>Signal</th><th>Variant</th><th>Best in-sample settings</th><th>Gate 1</th><th>Plateau</th><th>Gate 2</th><th>Gate 3</th><th>Gate 4</th><th>Overall</th></tr>")
    for sid, s in R["signals"].items():
        for vn, v in s["variants"].items():
            g1, pl, g2, g3, g4 = v["gate1"], v["plateau"], v["gate2"], v["gate3"], v["gate4"]
            parts.append(
                f"<tr><td><b>{e(sid)}</b> {e(s['name'])}</td><td>{e(vn.replace('_',' '))}</td><td><code>{e(json.dumps(v['best_params_in_sample']))}</code></td>"
                f"<td>signals {g1['signals']}, bars in market {g1['bars_in_market']}/{g1['bars']}<br>sum log ret {_f(g1['sum_log_return'],4)} ({_f(g1['total_return_pct'])}%)<br>Sharpe {_f(g1['ann_sharpe'])}, max DD {_f(g1['max_drawdown_log'],4)}<br><span class='{_cls(g1['status'])}'>{e(g1['status'])}</span></td>"
                f"<td>grid positive {_f(pl['share_of_grid_positive_pct'],0)}%<br>neighbor median/best {_f(pl['neighbor_median_over_best'])}<br>best on grid edge: {pl['best_on_grid_edge']}<br><span class='unk'>{e(pl['status'])}</span></td>"
                f"<td>k={g2['k_beat']}/{g2['shuffles']}, p={_f(g2['p_value'],4)}<br><span class='{_cls(g2['status'])}'>{e(g2['status'])}</span></td>"
                f"<td>{g3['test_windows']} windows, sum log ret {_f(g3['sum_log_return'],4)} ({_f(g3['total_return_pct'])}%)<br>Sharpe {_f(g3['ann_sharpe'])}, max DD {_f(g3['max_drawdown_log'],4)}<br><span class='unk'>{e(g3['status'])}</span></td>"
                f"<td>k={g4['k_beat']}/{g4['shuffles']}, p={_f(g4['p_value'],4)}<br><span class='{_cls(g4['status'])}'>{e(g4['status'])}</span></td>"
                f"<td class='{_cls(v['overall'])}'>{e(v['overall'])}</td></tr>")
    parts.append("</table></div>")
    parts.append("<h2>Settings that are not approved</h2><table><tr><th>Setting</th><th>Value used</th><th>Note</th></tr>")
    for k, v in m["placeholders"].items():
        parts.append(f"<tr class='ph'><td>{e(k)}</td><td><code>{e(json.dumps(v['value']))}</code></td><td>{e(v['note'])}</td></tr>")
    parts.append("</table><h2>Open items (UNKNOWN until the owner decides)</h2><table><tr><th>Item</th><th>Value</th></tr>")
    for k, v in m["open_items"].items():
        parts.append(f"<tr><td>{e(k)}</td><td>{e(v) if v else 'UNKNOWN'}</td></tr>")
    parts.append("</table><h2>Not testable on free data</h2><ul>")
    for k, v in m["not_testable"].items():
        parts.append(f"<li><b>{e(k)}</b>: {e(v)}</li>")
    parts.append("</ul><h2>Universe grading (default settings, before the hold-out)</h2><p class='note'>Rules v2 #8 grading per signal: count graded, % winning at 5 days, % T1 hit, % where the 1.5&times; ATR line broke first. Filters: close &ge; $30 and 20-day average volume &ge; 1,000,000. Leveraged names reported separately and never pooled.</p><div class='wrap'><table><tr><th>Ticker</th><th>Group</th><th>First bar</th>")
    for sid in R["signals"]:
        parts.append(f"<th>{e(sid)} n / win5% / T1% / line-first%</th>")
    parts.append("</tr>")
    for u in sorted(R["universe_grading"], key=lambda x: (x.get("group", "z"), x["ticker"])):
        parts.append(f"<tr><td>{e(u['ticker'])}</td><td>{e(u.get('group',''))}</td><td>{e(u.get('first_bar') or '')}{' (short history)' if u.get('short_history') else ''}</td>")
        for sid in R["signals"]:
            g = u.get(sid) or {"graded": 0}
            if g.get("graded"):
                parts.append(f"<td>{g['graded']} / {_f(g['ft5_win_pct'],0)} / {_f(g['t1_hit_pct'],0)} / {_f(g['wrong_if_first_pct'],0)}</td>")
            else:
                parts.append(f"<td>{e(u.get('note','0 graded'))}</td>")
        parts.append("</tr>")
    po = R["paper_options"]
    parts.append(f"</table></div><h2>Paper-options forward log (session {e(po['session'])})</h2><p class='note'>Forward-only. Contract selection rule is UNKNOWN (U10), so contract fields are UNKNOWN. Paper only; nothing here is an order or a trade package.</p><table><tr><th>ID</th><th>Signal</th><th>Ticker</th><th>Direction</th><th>Close</th><th>Selection</th></tr>")
    for r in po["rows"]:
        parts.append(f"<tr><td>{e(r['edge_play_id'])}</td><td>{e(r['signal'])}</td><td>{e(r['ticker'])}</td><td>{e(r['direction'])}</td><td>{e(r['underlying_close'])}</td><td>{e(r['selection_status'])}</td></tr>")
    if not po["rows"]:
        parts.append("<tr><td colspan='6'>No default-setting signals on this session.</td></tr>")
    parts.append(f"</table><p class='note'>Data source credit: {e(m['data_source'])}. Seed {m['seed']}. Runtime {m['runtime_s']} s.</p></main></body></html>")
    os.makedirs(os.path.dirname(out_path), exist_ok=True)
    with open(out_path, "w") as f:
        f.write("".join(parts))

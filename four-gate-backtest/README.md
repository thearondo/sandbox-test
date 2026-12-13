# Four-gate backtest (read-only research / paper test - not trade advice)

Approval: Rondo, Anchor chat, Sun Dec 13, 2026, 12:52 PM ET: "A4: Yes, build the 4-gate backtest read-only with options as a paper test".
Spec: Edge, 4-gate backtest spec, Dec 13, 2026 (Google Doc 1qcgldeHDRQrAex5aDMZPsVSj0O1wOUPtJHpaV9--22Y).

## What it does
- Pulls free daily bars (public chart endpoint, cached in `data/raw/`, not committed).
- Daily signals S1, S2, S4 (price-only proxy, IV filter missing) and S5. S3, S6 and S7 are not testable on free data or have UNKNOWN rules.
- Runs, in check order, Gate 1 (in-sample excellence) -> plateau check -> Gate 2 (in-sample permutation, 1,000 block shuffles, p < 1%) -> Gate 3 (walk-forward) -> Gate 4 (walk-forward permutation, 1,000 shuffles, p < 1% for 2+ years of test) on an equal-weight SPY/QQQ/SMH/IWM basket, with and without the regime filter.
- Grades every default-setting signal across the universe (Rules v2 #8).
- Logs paper-options rows forward only; contract selection is UNKNOWN (U10) and pluggable.
- Writes `results/results.json`, `results/paper_options_log.csv` and a static page `site/index.html`.

## Rules baked in
- Any gate whose pass bar is UNKNOWN reports UNKNOWN, never PASS. Placeholders are flagged "PLACEHOLDER - not approved" in `backtest/config.py` and on the page.
- Gross of costs (U8 UNKNOWN). 2026 is an untouched hold-out.
- No orders, no broker or account endpoints, no paid data, no credentials.

## Run
```
pip install -r requirements.txt
python run_backtest.py          # full run (about 25 s after the data is cached)
python run_backtest.py --fast   # smoke run, few shuffles (results not valid for gates)
python -m pytest -q tests
docker build -t four-gate-backtest . && docker run -p 8080:8080 four-gate-backtest
```

The image listens on 8080 as uid 101. Its pid file, access log, and client/proxy/fastcgi/uwsgi/scgi temp paths are all under `/tmp`. A `--read-only` run needs a writable temp mount:

```
docker run --read-only --tmpfs /tmp -p 8080:8080 four-gate-backtest
```

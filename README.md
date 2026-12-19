# Grok Desk — paper-only multi-agent trading desk

A rule-based, fully auditable paper-trading desk built around six
specialist agents that each print their reasoning before a decision
is made:

- **Chief** — decides BUY (paper) / WAIT / SKIP from the other agents'
  signals; a Skeptic veto forces SKIP.
- **News** — scores only headlines the user supplies. With no verified
  headlines it stays neutral and says so; it never invents a catalyst.
- **Scout** — flags unusual volume versus the 20-day average.
- **Charts** — trend and entry/exit levels from SMA20/SMA50 and RSI.
- **Skeptic** — argues against every trade and can veto outright
  (overbought RSI, oversized position, daily-loss limit, volume-only
  bullish case with no trend).
- **Sentiment** — a labelled momentum proxy (5-day return), not
  scraped social-media sentiment.

## Risk rules

- Risk 1% of capital per trade, 5% stop, 10% target
- Maximum 25% of capital in one name, maximum 3 open positions
- 2% paper day-loss halt
- Data: Yahoo Finance daily prices (free, no key; Stooq as backup,
  clearly labelled demo data if both are unreachable). Every run
  records which data source it used.
- **Paper only, by design.** There is no broker connection and
  `place_live_order()` always raises. No real money can move through
  this code.

## Run it

```
python3 run.py --tickers AAPL,MSFT,NVDA --capital 10000
python3 run.py --tickers AAPL,MSFT --capital 10000 --demo   # reproducible demo data
python3 tests/test_desk.py
```

Outputs land in `runs/<timestamp>/`: `decisions.json`, `desk_log.md`,
and `dashboard.html`.

**Stop it:** create a file named `HALT` in this folder; the next run
refuses to start.

## Honest scoreboard

Backtest (Nov 4, 2026, same Chief rules as the paper desk, daily
closes, no fees/slippage/taxes, News neutral — see `backtest.py`):
**+0.14% ($30,042.55 on $30,000, 8 trades, 4 wins) vs buy-and-hold
+14.00%.** The desk did not beat buy-and-hold in that window. Paper
positions since then have also stopped out (for example MSFT in
Nov 2026); the book has spent long stretches in cash with no BUY
signal. That is the record — do not read this repo as evidence of a
profitable system.

Tests: `python3 tests/test_desk.py` — 8 tests, re-verified passing
2026-12-19, including that live orders are impossible by design.

Not financial advice. Backtests and paper runs are not profits.

## License and contributing

MIT — see `LICENSE`. See `CONTRIBUTING.md` before opening a PR; the
paper-only boundary and the honest-scoreboard rule are not negotiable.

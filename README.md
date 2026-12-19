# Grok Desk — built from the reel, paper-only

**What the reel showed:** a creator's "Grok Bot" trading desk — six bots
(Chief, News, Scout, Charts, Skeptic, Sentiment) in one group chat, running
24/7, with screenshots of rising balances and two eye-catching claims
($90 → $14,000 and $87 → $7,918). Those profit claims are **unverified** —
the reel shows screenshots, not audited brokerage statements, and the
comments are mostly people asking for the setup guide. Treat them as
marketing, not evidence.

**What this build is:** a working, rule-based version of that desk that
you can actually run and audit — with the hype removed:

- 6 agents, same roles as the reel, each printing its reasoning
- Chief decides BUY (paper) / WAIT / SKIP; Skeptic can veto outright
- Position sizing: risk 1% of capital per trade, 5% stop, 10% target,
  max 25% of capital in one name, max 3 positions, 2% paper day-loss halt
- Data: Yahoo Finance daily prices (free, no key; Stooq as backup,
  clearly-labelled demo data if both are unreachable — Stooq currently
  bot-walls plain requests). Every run records which source it used.
  News never invents headlines — with no headlines supplied it stays
  neutral and says so.
- **Paper only, by design.** There is no broker connection and
  `place_live_order()` always raises. No real money can move through
  this code.

**Run it:**

```
python3 run.py --tickers AAPL,MSFT,NVDA --capital 10000
python3 run.py --tickers AAPL,MSFT --capital 10000 --demo   # reproducible demo data
python3 tests/test_desk.py
```

Outputs land in `runs/<timestamp>/`: `decisions.json`, `desk_log.md`,
`dashboard.html` (the "6 bots · 1 chat · 1 floor" view).

**Stop it:** create a file named `HALT` in this folder; the next run refuses.

## What "don't stop" does and does not mean here

It built the desk and kept going through testing — it does not mean
live trading, real money, or skipping your approval. Before any live
money, the decisions only you can make are: (1) paper-track this for
weeks and show it actually beats buy-and-hold after fees, (2) pick a
broker route (the official Robinhood agentic route from your existing
playbook is the one already researched), and (3) set a hard small-account
cap. Until then this stays paper.

Not financial advice. Backtests and paper runs are not profits.

## Honest scoreboard

Backtest (Nov 4, 2026, same Chief rules as the live desk, daily closes,
no fees/slippage/taxes, News neutral — see `backtest.py`): **+0.14%
($30,042.55 on $30,000, 8 trades, 4 wins) vs buy-and-hold +14.00%.**
The desk did not beat buy-and-hold in that window. Paper positions
since then have also stopped out (for example MSFT in Nov 2026); the
book has spent long stretches in cash with no BUY signal. That is the
record — do not read this repo as evidence of a profitable system.

Tests: `python3 tests/test_desk.py` — 8 tests, re-verified passing
2026-12-19, including that live orders are impossible by design.

## License and contributing

MIT — see `LICENSE`. See `CONTRIBUTING.md` before opening a PR; the
paper-only boundary and the honest-scoreboard rule are not negotiable.

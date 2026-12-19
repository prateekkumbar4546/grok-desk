# Contributing to Grok Desk

Thanks for helping. Grok Desk is a **paper-only** research desk. That
boundary is the project, not a limitation to remove.

## Quick start

```bash
pip install -r requirements.txt
python3 examples/demo.py
python3 tests/test_desk.py
python3 run.py --tickers AAPL,MSFT --capital 10000 --demo
```

Please also read the [Code of Conduct](CODE_OF_CONDUCT.md).

The demo run uses reproducible demo data and needs no API key. Real
runs use Yahoo Finance daily prices (free, no key; Stooq as backup).

## Ground rules

- **Paper only, by design.** No broker connection, no live orders, no
  real money. `place_live_order()` always raises, and a test enforces
  that. Do not add a live-trading path.
- **Never invent data.** News stays neutral when no headlines are
  supplied, every run records which data source it used, and demo data
  must stay clearly labelled as demo.
- **Publish the scoreboard.** Backtest and paper results stay in the
  README even when they lose to buy-and-hold. Do not tune rules on the
  same window you report, and say which window a result covers.
- **Risk rules are load-bearing.** 1% risk sizing, 5% stop, 10% target,
  25% cap per name, max 3 positions, 2% paper day-loss halt, Skeptic
  veto, HALT-file stop. Changing any of them needs a test and a clear
  rationale in the PR.
- Never commit secrets, `runs/`, or `data/cache/`.

## Good first issues

- Add a `--tickers` config file instead of a CLI list.
- Add a README chart of a backtest equity curve.
- Add a test for the HALT file.

## Pull requests

Keep PRs small, run `python3 tests/test_desk.py` (8 tests), and state
in the PR description what changed and what result you observed.
Not financial advice; backtests and paper runs are not profits.

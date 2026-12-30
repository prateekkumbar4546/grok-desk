# Grok Desk: paper-only multi-agent trading desk

Most "AI trading bot" demos hide the reasoning, cherry-pick a winning
window, and quietly assume live execution. Grok Desk does the opposite:
six rule-based agents each print their reasoning before any decision, a
Skeptic agent can veto the trade outright, every run records which data
source it used, and the published scoreboard shows the desk **losing**
to buy-and-hold. It is a research and auditability exercise, not a
money-making system.

**Paper only, by design.** There is no broker connection, no API key,
and `place_live_order()` always raises (a test enforces this). No real
money can move through this code. Not financial advice.

## 30-second quickstart

Requires Python 3.10+. The offline demo needs no network and no key:

```bash
git clone https://github.com/prateekkumbar4546/grok-desk.git
cd grok-desk
pip install -r requirements.txt
python3 examples/demo.py
python3 tests/test_desk.py
```

To run the full desk (writes `decisions.json`, `desk_log.md`, and
`dashboard.html` under `runs/<timestamp>/`):

```bash
python3 run.py --tickers AAPL,MSFT --capital 10000 --demo   # offline, deterministic
python3 run.py --tickers AAPL,MSFT,NVDA --capital 10000     # live daily prices
python3 run.py --config examples/config.json --demo         # settings from a file
```

Tickers and capital can live in a JSON config file instead of flags
(see `examples/config.json`):

```json
{"tickers": ["AAPL", "MSFT", "NVDA"], "capital": 10000}
```

Either key may be omitted and falls back to the default. CLI flags
override the file, so `--config examples/config.json --capital 5000`
keeps the file's tickers and uses 5000 paper capital. An invalid config
file (missing, malformed JSON, wrong types, unknown keys) fails with a
clear error message and a non-zero exit code, not a traceback.

Live runs use Yahoo Finance daily prices (free, no key), Stooq as
backup, and clearly labelled demo data if both are unreachable. Every
run records which source it actually used.

**Stop it:** create a file named `HALT` in the repo root; the next run
refuses to start.

## Example output

Real output of `python3 examples/demo.py`. The prices are synthetic
demo data (seeded per ticker, identical on every run), **not** real
market prices:

```text
PAPER ONLY, no real money, no broker orders
Starting paper capital: $10,000.00

AAPL (data: demo) last $355.88  RSI 86.8  volume 1.5x  5d +10.14%
  News (+0): No verified headlines supplied for this run, so no news signal. A price move without a news catalyst is weaker, not stronger.
  Scout (+1): Volume is 1.5x average, elevated, worth watching.
  Charts (+0): Mixed trend: price $355.88, SMA20 $280.76, SMA50 $261.83, RSI 86.8. No clean entry.
  Sentiment (+1): Momentum proxy strong: +10.14% over 5 days.
  Skeptic (-1): VETO: RSI 86.8 is overbought, chasing highs.
  Chief -> SKIP: Skeptic veto overrides the floor. Decision: SKIP.

MSFT (data: demo) last $198.06  RSI 51.2  volume 1.11x  5d +14.06%
  News (+0): No verified headlines supplied for this run, so no news signal. A price move without a news catalyst is weaker, not stronger.
  Scout (+0): Volume is 1.11x average, normal, no unusual-activity signal.
  Charts (+1): Uptrend: $198.06 above SMA20 $193.76 above SMA50 $172.1, RSI 51.2 (not overbought). Entry zone near $198.06.
  Sentiment (+1): Momentum proxy strong: +14.06% over 5 days.
  Skeptic (+0): No veto trigger fired (RSI, loss limit, concentration all OK), but that is not an endorsement; the other agents still have to make the case.
  Chief -> BUY (paper): Weighted floor score 3 >= 3, no veto, trend not bearish. Paper BUY 10 shares.
    paper stop $188.16, target $217.87, shares 10

Paper portfolio: $10,000.00 (+0.00, +0.00%)
PAPER ONLY - nothing was bought with real money.
Paper scoreboard | positions 1 (MSFT x10) | cash $8,019.40 | realised P/L $0.00
```

Note the AAPL case: two bullish signals, still SKIP, because the
Skeptic vetoed an overbought RSI. That veto path is the point of the
design.

## The six agents

| Agent | Job | Signal source |
| --- | --- | --- |
| Chief | Decides BUY (paper) / WAIT / SKIP; sizes the position | Weighted floor score (BUY needs ≥ 3), veto, trend check |
| News | Scores only headlines the user supplies; neutral otherwise | Supplied headline text; never invents a catalyst |
| Scout | Flags unusual activity | Volume vs 20-day average |
| Charts | Trend and entry/exit levels | SMA20/SMA50 ordering and RSI14 |
| Skeptic | Argues against every trade; can veto outright | RSI ≥ 75, day-loss limit, concentration limit |
| Sentiment | Labelled momentum proxy, not social-media scraping | 5-day return |

Signals are `+1` bullish, `0` neutral, `-1` bearish/veto, and every
signal carries a human-readable reason so a decision can be audited
after the fact.

## Risk rules

- Risk 1% of capital per trade; 5% stop; 10% target
- Maximum 25% of capital in one name; maximum 3 open positions
- 2% paper day-loss halt; Skeptic veto forces SKIP
- Every run writes a risk report (in `decisions.json`, `desk_log.md`,
  and the dashboard): exposure and cash share, each position's weight
  and distance to its stop/target, the paper loss if every stop is hit
  from current marks, and any breach of the 25% / 3-position / stop
  limits
- `HALT` file stops the desk before a run starts
- No live orders, ever: `place_live_order()` always raises

## Honest scoreboard

Backtest run on 2026-11-04, evaluated window 2026-07-16 to
2026-11-04, with the same Chief rules as the paper desk (daily closes,
no fees/slippage/taxes/dividends, News neutral, exits on daily closes
only, full method in the `backtest.py` header). Each of AAPL, MSFT,
and NVDA started with $10,000 paper:

| Strategy | Final value | Return | Trades |
| --- | ---: | ---: | ---: |
| Grok Desk | $30,042.55 | **+0.14%** | 8 (4 wins) |
| Buy-and-hold | $34,200.15 | **+14.00%** |, |

The desk did not beat buy-and-hold in that window; it sat out most of
the move. Paper positions since then have also stopped out, and the
book has spent long stretches in cash with no BUY signal. That is the
record, do not read this repo as evidence of a profitable system.
Backtests and paper runs are not profits.

Paper book update, 2026-12-20: the tracked paper book stands at
$9,829.23, all cash, no open positions, -1.71% since the $10,000
start on 2026-11-04. Both paper positions taken since then stopped
out (MSFT on 2026-11-11, AAPL on 2026-12-15), and the desk has issued
no BUY since. A re-run on 2026-12-20 against the latest available
closes (2026-12-18, Yahoo Finance; 2026-12-19/20 are a weekend)
reproduced the same decisions: AAPL SKIP ($337.76), MSFT SKIP
($452.15), NVDA WAIT ($141.22). Sitting in cash while the benchmark
rises is the desk's documented failure mode, and the scoreboard above
is not improved by it.

## Reproduce it

```bash
python3 tests/test_desk.py        # 24 tests, offline, incl. live-order guard
python3 examples/demo.py          # deterministic offline demo above
python3 run.py --tickers AAPL,MSFT --capital 10000 --demo
python3 backtest.py               # needs live daily prices; window moves with the data
```

`backtest.py` fetches the most recent six months, so re-running it
today covers a different window than the 2026-11-04 scoreboard above
and will not reproduce those exact numbers. The demo and tests are
fully deterministic offline.

## Limitations

- **It has not beaten buy-and-hold.** See the scoreboard. Treat any
  future "improvement" tuned on the reported window as overfitting.
- Daily closes only: no intraday data, so stops/targets fill at the
  next close in backtests, not at the stop price.
- No fees, slippage, taxes, or dividends are modelled.
- News is neutral unless headlines are supplied by hand; Sentiment is
  a momentum proxy, not real sentiment.
- Indicators are simple (SMA, RSI, volume ratio, 5-day return) and
  the rules are hand-written thresholds, not learned parameters.
- Demo prices are synthetic and unrealistic by design; they exist to
  exercise the logic offline, not to simulate a market.
- Free data sources can be unreachable or change shape; runs fall
  back to labelled demo data rather than failing silently.

## Roadmap

- Walk-forward evaluation across multiple windows and tickers, with
  results published win or lose
- Fees/slippage modelling in the backtest, still on daily closes
- Optional user-supplied headlines file for the News agent
- Equity-curve chart in the run dashboard

Live trading is not on the roadmap.

## Contributing

See [CONTRIBUTING.md](CONTRIBUTING.md) before opening a PR, and
[CODE_OF_CONDUCT.md](CODE_OF_CONDUCT.md) for community expectations.
The paper-only boundary and the honest-scoreboard rule are not
negotiable. Good first issues are labelled in the issue tracker.

## Citation

If you use this software, please cite it:

```bibtex
@software{grokdesk2026,
  author = {Kumbar, Prateek Kumar},
  title = {Grok Desk: paper-only multi-agent trading desk},
  version = {0.1.0},
  year = {2026},
  url = {https://github.com/prateekkumbar4546/grok-desk}
}
```

## License

MIT, see [LICENSE](LICENSE).

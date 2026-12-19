## What changed

<!-- One or two sentences. Link the issue this addresses, if any. -->

## Why

<!-- What improves for users, contributors, or auditability? -->

## Verification

<!-- Paste the commands you ran and what you observed, e.g.:
     python3 tests/test_desk.py  -> 8 PASS
     python3 examples/demo.py    -> decisions unchanged / changed as follows -->

- [ ] `python3 tests/test_desk.py` passes (8 tests)
- [ ] Demo run checked if behaviour changed: `python3 examples/demo.py`

## Ground rules check

- [ ] Paper only: no broker connection, no live-order path, no real money
- [ ] No invented data: demo data stays labelled, News stays neutral
      without supplied headlines, data source is recorded
- [ ] Honest scoreboard: any results claim states window, data source,
      and method, and is compared with buy-and-hold
- [ ] No secrets, `runs/`, or `data/cache/` committed
- [ ] Risk-rule changes (if any) include a test and a rationale above

Not financial advice; backtests and paper runs are not profits.

"""Offline demo: deterministic demo data, no network, no files written.

Run from the repository root:

    python3 examples/demo.py

The same tickers always produce the same demo price series, indicators,
agent signals, and Chief decisions. Only the calendar dates attached to
the demo series move with the current date. Paper only: nothing here can
place a real order.
"""
from __future__ import annotations

import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))

from run import format_scoreboard, run_floor


def main() -> None:
    data = run_floor(["AAPL", "MSFT"], capital=10000, use_demo=True)
    print(data["mode"])
    print(f"Starting paper capital: ${data['capital']:,.2f}")
    for result in data["results"]:
        ind = result["indicators"]
        print(
            f"\n{result['ticker']} (data: {result['source']}) "
            f"last ${ind['last']}  RSI {ind['rsi14']}  "
            f"volume {ind['vol_ratio']}x  5d {ind['ret5_pct']:+.2f}%"
        )
        for message in result["floor"]:
            print(f"  {message['agent']} ({message['signal']:+d}): {message['reasoning']}")
        chief = result["chief"]
        print(f"  Chief -> {chief['decision']}: {chief['reasoning']}")
        if chief.get("stop"):
            print(
                f"    paper stop ${chief['stop']}, target ${chief['target']}, "
                f"shares {chief['shares']}"
            )
    portfolio = data["portfolio"]
    print(
        f"\nPaper portfolio: ${portfolio['total_value']:,.2f} "
        f"({portfolio['pnl']:+,.2f}, {portfolio['pnl_pct']:+.2f}%)"
    )
    print("PAPER ONLY - nothing was bought with real money.")
    print(format_scoreboard(portfolio))


if __name__ == "__main__":
    main()

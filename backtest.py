"""Historical backtest for Grok Desk — same rules as the live desk, no lookahead.

Method (read before trusting any number):
- Data: Yahoo daily closes/volumes, 6 months, per ticker.
- Each day from day 50 onward (so SMA50 exists), indicators are computed
  ONLY from data up to that day. The Chief decides on that day's close.
- A BUY enters at that day's close, sized exactly as Chief sizes it
  (1% risk, 5% stop, 10% target, 25% capital cap).
- Exits are checked on subsequent DAILY CLOSES only (no intraday data):
  close <= stop -> exit at that close (labelled 'stop-close'),
  close >= target -> exit at that close ('target-close'),
  20 trading days held -> exit at that close ('time'),
  data ends -> exit at last close ('end').
- No fees, slippage, taxes, dividends, or intraday stop fills. News is
  neutral throughout (same as live runs: no headlines supplied).
- One position at a time per ticker; each ticker starts with $10,000
  paper, reported separately AND combined. Buy-and-hold benchmark:
  $10,000 invested at the first evaluated close, held to the last close.

This is a history check, not a profit promise. Past closes do not predict
future closes.
"""
from __future__ import annotations

import json
import os
import sys
from datetime import datetime

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from desk import agents
from desk.market import fetch_daily, indicators


def backtest_ticker(ticker, capital=10000.0):
    rows, source = fetch_daily(ticker)
    cash = capital
    position = None
    trades, decisions = [], {"BUY (paper)": 0, "WAIT": 0, "SKIP": 0}
    start_idx = 50
    bh_entry = rows[start_idx]["close"]
    for i in range(start_idx, len(rows)):
        ind = indicators(rows[: i + 1])
        if position is not None:
            close = ind["last"]
            reason = None
            if close <= position["stop"]:
                reason = "stop-close"
            elif close >= position["target"]:
                reason = "target-close"
            elif i - position["entry_idx"] >= 20:
                reason = "time (20d)"
            if reason or i == len(rows) - 1:
                exit_price = close
                pnl = position["shares"] * (exit_price - position["entry"])
                cash += position["shares"] * exit_price
                trades.append({**position, "exit_date": ind["last_date"],
                               "exit_price": exit_price, "exit_reason": reason or "end",
                               "pnl": round(pnl, 2)})
                position = None
            continue
        pf = {"positions": 0, "day_loss_pct": 0.0}
        msgs = [agents.news_agent(ticker, ind, None), agents.scout_agent(ticker, ind),
                agents.charts_agent(ticker, ind), agents.sentiment_agent(ticker, ind),
                agents.skeptic_agent(ticker, ind, pf)]
        chief = agents.chief_agent(ticker, ind, msgs, cash)
        decisions[chief["decision"]] = decisions.get(chief["decision"], 0) + 1
        if chief["decision"] == "BUY (paper)" and chief["shares"] > 0:
            cost = chief["shares"] * chief["entry"]
            if cost <= cash:
                cash -= cost
                position = {"ticker": ticker, "shares": chief["shares"],
                            "entry": chief["entry"], "stop": chief["stop"],
                            "target": chief["target"], "entry_date": ind["last_date"],
                            "entry_idx": i}
    if position is not None:  # safety: should have closed on last day loop
        cash += position["shares"] * rows[-1]["close"]
    wins = sum(1 for t in trades if t["pnl"] > 0)
    bh_ret = (rows[-1]["close"] / bh_entry - 1) * 100
    return {"ticker": ticker, "source": source,
            "window": f"{rows[start_idx]['date']} to {rows[-1]['date']}",
            "days_evaluated": len(rows) - start_idx,
            "decisions": decisions, "trades": trades,
            "trade_count": len(trades), "wins": wins,
            "final_cash": round(cash, 2), "return_pct": round((cash / capital - 1) * 100, 2),
            "buy_hold_return_pct": round(bh_ret, 2),
            "buy_hold_final": round(capital * rows[-1]["close"] / bh_entry, 2)}


def main():
    tickers = ["AAPL", "MSFT", "NVDA"]
    results = [backtest_ticker(t) for t in tickers]
    combined_final = sum(r["final_cash"] for r in results)
    combined_bh = sum(r["buy_hold_final"] for r in results)
    data = {"run_at": datetime.now().isoformat(timespec="seconds"),
            "method": "Daily-close backtest, same Chief rules as live desk, no fees/slippage/taxes, News neutral. See backtest.py header.",
            "capital_per_ticker": 10000, "results": results,
            "combined": {"desk_final": round(combined_final, 2),
                         "desk_return_pct": round((combined_final / 30000 - 1) * 100, 2),
                         "buy_hold_final": round(combined_bh, 2),
                         "buy_hold_return_pct": round((combined_bh / 30000 - 1) * 100, 2),
                         "total_trades": sum(r["trade_count"] for r in results),
                         "total_wins": sum(r["wins"] for r in results)}}
    stamp = datetime.now().strftime("%Y%m%d-%H%M%S")
    out = os.path.join(os.path.dirname(os.path.abspath(__file__)), "runs", f"backtest-{stamp}")
    os.makedirs(out, exist_ok=True)
    with open(os.path.join(out, "backtest.json"), "w") as f:
        json.dump(data, f, indent=2)
    lines = [f"# Grok Desk backtest ({data['run_at']})", "",
             data["method"], "",
             f"Combined desk: ${data['combined']['desk_final']:,.2f} "
             f"({data['combined']['desk_return_pct']:+.2f}%) on $30,000 paper "
             f"({data['combined']['total_trades']} trades, {data['combined']['total_wins']} wins)",
             f"Combined buy-and-hold: ${data['combined']['buy_hold_final']:,.2f} "
             f"({data['combined']['buy_hold_return_pct']:+.2f}%)", ""]
    for r in results:
        lines.append(f"## {r['ticker']} ({r['window']}, {r['source']})")
        lines.append(f"Desk: ${r['final_cash']:,.2f} ({r['return_pct']:+.2f}%), "
                     f"{r['trade_count']} trades, {r['wins']} wins, decisions {r['decisions']}")
        lines.append(f"Buy-and-hold: ${r['buy_hold_final']:,.2f} ({r['buy_hold_return_pct']:+.2f}%)")
        for t in r["trades"]:
            lines.append(f"- {t['entry_date']} ${t['entry']} x{t['shares']} -> "
                         f"{t['exit_date']} ${t['exit_price']} ({t['exit_reason']}) = ${t['pnl']:+,.2f}")
        lines.append("")
    with open(os.path.join(out, "backtest.md"), "w") as f:
        f.write("\n".join(lines))
    print("\n".join(lines))
    print(f"Saved: {out}")


if __name__ == "__main__":
    main()

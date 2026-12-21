"""Run the desk: python3 run.py --tickers AAPL,MSFT,NVDA --capital 10000 [--demo]

Outputs (under runs/<timestamp>/):
  decisions.json, full auditable record
  desk_log.md   , the 6-bot chat transcript + decisions
  dashboard.html, openable floor view

Safety: if a file named HALT exists in the project root, the run refuses.
Live trading is impossible in this build (see market.place_live_order).
"""
from __future__ import annotations

import argparse
import html
import json
import os
import sys
from datetime import datetime

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from desk import agents
from desk.market import fetch_daily, indicators
from desk.portfolio import PaperPortfolio


def run_floor(tickers, capital, use_demo=False, headlines=None):
    if os.path.exists(os.path.join(os.path.dirname(os.path.abspath(__file__)), "HALT")):
        raise SystemExit("HALT file present, desk stopped. Remove HALT to resume.")
    portfolio = PaperPortfolio(capital)
    results, prices = [], {}
    for ticker in tickers:
        rows, source = fetch_daily(ticker, use_demo=use_demo)
        ind = indicators(rows)
        prices[ticker] = ind["last"]
        pf_state = {"positions": len(portfolio.positions),
                    "day_loss_pct": portfolio.day_loss_pct(prices)}
        messages = [
            agents.news_agent(ticker, ind, headlines),
            agents.scout_agent(ticker, ind),
            agents.charts_agent(ticker, ind),
            agents.sentiment_agent(ticker, ind),
            agents.skeptic_agent(ticker, ind, pf_state),
        ]
        chief = agents.chief_agent(ticker, ind, messages, portfolio.cash + sum(
            p["shares"] * prices.get(t, p["entry"]) for t, p in portfolio.positions.items()))
        filled = False
        if chief["decision"] == "BUY (paper)":
            filled = portfolio.buy(ticker, chief["shares"], chief["entry"], chief["stop"], chief["target"])
            if not filled:
                chief = dict(chief, decision="WAIT",
                             reasoning=chief["reasoning"] + " Paper fill failed (insufficient cash).")
        results.append({"ticker": ticker, "source": source, "indicators": ind,
                        "floor": messages, "chief": chief, "filled": filled})
    mtm = portfolio.mark_to_market(prices)
    return {"run_at": datetime.now().isoformat(timespec="seconds"),
            "mode": "PAPER ONLY, no real money, no broker orders",
            "capital": capital, "results": results,
            "portfolio": mtm, "risk": portfolio.risk_report(prices),
            "trades": portfolio.trades}


def write_outputs(out_dir, data):
    os.makedirs(out_dir, exist_ok=True)
    with open(os.path.join(out_dir, "decisions.json"), "w") as f:
        json.dump(data, f, indent=2)
    lines = [f"# Grok Desk, floor log ({data['run_at']})", "",
             f"Mode: {data['mode']}", f"Starting paper capital: ${data['capital']:.2f}",
             f"Paper portfolio now: ${data['portfolio']['total_value']:.2f} "
             f"({data['portfolio']['pnl']:+.2f}, {data['portfolio']['pnl_pct']:+.2f}%)", ""]
    risk = data.get("risk") or {}
    if risk:
        lines += ["## Risk report (paper book)", "",
                  f"- Exposure: ${risk['invested']:.2f} invested "
                  f"({risk['exposure_pct']:.1f}% of book), "
                  f"cash {risk['cash_pct']:.1f}%, "
                  f"{risk['open_positions']} open position(s), "
                  f"largest {risk['largest_weight_pct']:.1f}% of book",
                  f"- Paper loss if every stop is hit from current marks: "
                  f"${risk['risk_to_stops']:.2f} "
                  f"({risk['risk_to_stops_pct']:.2f}% of book)"]
        for t, d in sorted(risk["positions"].items()):
            lines.append(f"- {t}: {d['shares']} sh, weight "
                         f"{d['weight_pct']:.1f}%, stop ${d['stop']} "
                         f"({d['stop_distance_pct']}% away), target "
                         f"${d['target']} ({d['target_distance_pct']}% away), "
                         f"risk to stop ${d['risk_to_stop']:.2f}")
        for b in risk["breaches"]:
            lines.append(f"- LIMIT BREACH: {b}")
        if not risk["breaches"]:
            lines.append("- No limit breaches (25% single-name cap, "
                         "3 positions, stops).")
        lines.append("")
    for r in data["results"]:
        lines.append(f"## {r['ticker']}, data: {r['source']}, last {r['indicators']['last_date']} @ ${r['indicators']['last']}")
        for m in r["floor"]:
            lines.append(f"- **{m['agent']}** ({m['signal']:+d}): {m['reasoning']}")
        c = r["chief"]
        lines.append(f"- **Chief → {c['decision']}**: {c['reasoning']}")
        if c.get("stop"):
            lines.append(f"  - Paper stop ${c['stop']}, target ${c['target']}, shares {c['shares']}")
        lines.append("")
    with open(os.path.join(out_dir, "desk_log.md"), "w") as f:
        f.write("\n".join(lines))
    # Dashboard
    cards = ""
    for r in data["results"]:
        chat = "".join(
            f"<p><b>{html.escape(m['agent'])}:</b> {html.escape(m['reasoning'])}</p>"
            for m in r["floor"])
        c = r["chief"]
        cards += (f"<section><h2>{html.escape(r['ticker'])}, {html.escape(c['decision'])}</h2>"
                  f"<p>Last ${r['indicators']['last']} ({r['indicators']['last_date']}, data: {r['source']}) · "
                  f"RSI {r['indicators']['rsi14']} · Vol {r['indicators']['vol_ratio']}x · 5d {r['indicators']['ret5_pct']}%</p>"
                  f"{chat}<p><b>Chief:</b> {html.escape(c['reasoning'])}</p></section>")
    dash = (f"<!doctype html><html><head><meta charset='utf-8'><title>Grok Desk, paper floor</title>"
            f"<style>body{{font-family:system-ui;max-width:900px;margin:2em auto;padding:0 1em}}"
            f"section{{border:1px solid #ccc;border-radius:12px;padding:1em;margin:1em 0}}</style></head>"
            f"<body><h1>6 bots · 1 chat · 1 floor, PAPER ONLY</h1>"
            f"<p>No real money. No broker orders. Run: {html.escape(data['run_at'])}</p>"
            f"<p>Paper portfolio: ${data['portfolio']['total_value']:.2f} "
            f"({data['portfolio']['pnl']:+.2f})</p>"
            f"<p>Risk: {risk.get('exposure_pct', 0):.1f}% invested, "
            f"cash {risk.get('cash_pct', 0):.1f}%, paper loss if every "
            f"stop is hit ${risk.get('risk_to_stops', 0):.2f} "
            f"({risk.get('risk_to_stops_pct', 0):.2f}% of book), "
            f"{len(risk.get('breaches', []))} limit breach(es).</p>"
            f"{cards}</body></html>")
    with open(os.path.join(out_dir, "dashboard.html"), "w") as f:
        f.write(dash)
    return out_dir


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--tickers", default="AAPL,MSFT,NVDA")
    ap.add_argument("--capital", type=float, default=10000)
    ap.add_argument("--demo", action="store_true", help="Force labelled demo data")
    args = ap.parse_args()
    tickers = [t.strip().upper() for t in args.tickers.split(",") if t.strip()]
    data = run_floor(tickers, args.capital, use_demo=args.demo)
    stamp = datetime.now().strftime("%Y%m%d-%H%M%S")
    out = write_outputs(os.path.join(os.path.dirname(os.path.abspath(__file__)), "runs", stamp), data)
    print(f"Floor done. Paper value: ${data['portfolio']['total_value']:.2f} "
          f"({data['portfolio']['pnl']:+.2f}). Output: {out}")
    for r in data["results"]:
        print(f"  {r['ticker']}: {r['chief']['decision']} (data: {r['source']})")
    print("PAPER ONLY, nothing was bought with real money.")


if __name__ == "__main__":
    main()

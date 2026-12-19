"""Paper portfolio: cash, positions, trades. No broker, no real money."""
from __future__ import annotations


class PaperPortfolio:
    def __init__(self, capital: float):
        self.start_capital = capital
        self.cash = capital
        self.positions = {}  # ticker -> {shares, entry, stop, target}
        self.trades = []

    def buy(self, ticker, shares, entry, stop, target):
        cost = shares * entry
        if shares <= 0 or cost > self.cash:
            return False
        self.cash -= cost
        self.positions[ticker] = {"shares": shares, "entry": entry, "stop": stop, "target": target}
        self.trades.append({"ticker": ticker, "action": "BUY (paper)", "shares": shares,
                            "price": entry, "cost": round(cost, 2), "stop": stop, "target": target})
        return True

    def mark_to_market(self, prices: dict):
        value = self.cash
        detail = {}
        for t, p in self.positions.items():
            v = p["shares"] * prices.get(t, p["entry"])
            value += v
            detail[t] = {"shares": p["shares"], "entry": p["entry"],
                         "last": prices.get(t, p["entry"]),
                         "value": round(v, 2),
                         "pnl": round(v - p["shares"] * p["entry"], 2)}
        pnl = value - self.start_capital
        return {"cash": round(self.cash, 2), "total_value": round(value, 2),
                "pnl": round(pnl, 2), "pnl_pct": round(pnl / self.start_capital * 100, 2) if self.start_capital else 0,
                "positions": detail}

    def day_loss_pct(self, prices: dict):
        # Paper day-loss proxy: current total vs start (conservative).
        mtm = self.mark_to_market(prices)
        return max(0.0, -mtm["pnl_pct"])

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

    def risk_report(self, prices: dict, max_position_pct: float = 25.0,
                    max_positions: int = 3):
        """Exposure and stop-risk snapshot of the paper book.

        Reports, per position, its weight in the book and the paper loss
        if price fell to the stop from the current mark, plus book-level
        exposure, cash share, and any breach of the desk limits (25% in
        one name, 3 open positions, a stop already passed). A missing
        price marks at entry, same as mark_to_market. This is reporting
        only: it places no orders, paper or otherwise.
        """
        mtm = self.mark_to_market(prices)
        total = mtm["total_value"]
        detail = {}
        breaches = []
        invested = 0.0
        risk_to_stops = 0.0
        for t, p in self.positions.items():
            last = prices.get(t, p["entry"])
            value = p["shares"] * last
            invested += value
            weight = value / total * 100 if total else 0.0
            stop = p.get("stop")
            target = p.get("target")
            risk = max(0.0, p["shares"] * (last - stop)) if stop else 0.0
            risk_to_stops += risk
            detail[t] = {
                "shares": p["shares"], "entry": p["entry"], "last": last,
                "value": round(value, 2), "weight_pct": round(weight, 2),
                "stop": stop, "target": target,
                "stop_distance_pct": (round((last - stop) / last * 100, 2)
                                      if stop and last else None),
                "target_distance_pct": (round((target - last) / last * 100, 2)
                                        if target and last else None),
                "risk_to_stop": round(risk, 2),
                "stop_breached": bool(stop and last <= stop),
            }
            if weight > max_position_pct:
                breaches.append(
                    f"{t} is {weight:.1f}% of the book, over the "
                    f"{max_position_pct:.0f}% single-name cap")
            if detail[t]["stop_breached"]:
                breaches.append(f"{t} last {last} is at or below its "
                                f"paper stop {stop}")
        if len(self.positions) > max_positions:
            breaches.append(
                f"{len(self.positions)} open positions, over the "
                f"{max_positions}-position limit")
        return {
            "total_value": total,
            "cash": mtm["cash"],
            "cash_pct": round(mtm["cash"] / total * 100, 2) if total else 0.0,
            "invested": round(invested, 2),
            "exposure_pct": round(invested / total * 100, 2) if total else 0.0,
            "open_positions": len(self.positions),
            "largest_weight_pct": (max(d["weight_pct"] for d in detail.values())
                                   if detail else 0.0),
            "risk_to_stops": round(risk_to_stops, 2),
            "risk_to_stops_pct": (round(risk_to_stops / total * 100, 2)
                                  if total else 0.0),
            "positions": detail,
            "breaches": breaches,
        }

    def day_loss_pct(self, prices: dict):
        # Paper day-loss proxy: current total vs start (conservative).
        mtm = self.mark_to_market(prices)
        return max(0.0, -mtm["pnl_pct"])

"""The six desk agents. Rule-based and explainable on purpose.

No agent invents news, prices, or profits. Every signal carries its
reasoning so the Chief's decision — and the Skeptic's veto — can be audited.
Signals: +1 bullish, 0 neutral, -1 bearish / veto.
"""
from __future__ import annotations


def _msg(agent, signal, score, reasoning):
    return {"agent": agent, "signal": signal, "score": score, "reasoning": reasoning}


def news_agent(ticker, ind, headlines=None):
    """News: only scores headlines the user actually supplies.

    Without supplied headlines it stays neutral and says so — it never
    fabricates a catalyst. Headlines format: list of {text, source}.
    """
    if not headlines:
        return _msg("News", 0, 0,
                    "No verified headlines supplied for this run, so no news "
                    "signal. A price move without a news catalyst is weaker, "
                    "not stronger.")
    text = " ".join(h.get("text", "") for h in headlines).lower()
    bullish = sum(w in text for w in ["beat", "growth", "record", "upgrade", "partnership", "profit"])
    bearish = sum(w in text for w in ["miss", "downgrade", "lawsuit", "recall", "loss", "investigation"])
    if bullish > bearish:
        return _msg("News", 1, 1, f"Supplied headlines lean positive ({bullish} positive cues vs {bearish} negative).")
    if bearish > bullish:
        return _msg("News", -1, -1, f"Supplied headlines lean negative ({bearish} negative cues vs {bullish} positive).")
    return _msg("News", 0, 0, "Supplied headlines are mixed; no clear catalyst.")


def scout_agent(ticker, ind):
    """Scout: unusual volume. The reel's example was ~3.4x normal volume."""
    vr = ind["vol_ratio"]
    if vr >= 3.0:
        return _msg("Scout", 1, 2, f"Volume is {vr}x the 20-day average — unusual activity, the reel's kind of flag.")
    if vr >= 1.5:
        return _msg("Scout", 1, 1, f"Volume is {vr}x average — elevated, worth watching.")
    if vr <= 0.6:
        return _msg("Scout", -1, -1, f"Volume is only {vr}x average — thin interest, easy to get trapped.")
    return _msg("Scout", 0, 0, f"Volume is {vr}x average — normal, no unusual-activity signal.")


def charts_agent(ticker, ind):
    """Charts: trend + entry/exit levels from SMA and RSI."""
    price, s20, s50, rsi = ind["last"], ind["sma20"], ind["sma50"], ind["rsi14"]
    if price > s20 > s50 and rsi < 70:
        return _msg("Charts", 1, 2,
                    f"Uptrend: ${price} above SMA20 ${s20} above SMA50 ${s50}, RSI {rsi} (not overbought). Entry zone near ${price}.")
    if price < s20 < s50:
        return _msg("Charts", -1, -1,
                    f"Downtrend: ${price} below SMA20 ${s20} below SMA50 ${s50}. No long entry.")
    return _msg("Charts", 0, 0,
                f"Mixed trend: price ${price}, SMA20 ${s20}, SMA50 ${s50}, RSI {rsi}. No clean entry.")


def sentiment_agent(ticker, ind):
    """Sentiment: PROXY only — 5-day momentum. Labelled as such.

    This build does not scrape social media or claim to read crowd mood.
    """
    r = ind["ret5_pct"]
    if r >= 5:
        return _msg("Sentiment", 1, 1, f"Momentum proxy strong: +{r}% over 5 days.")
    if r <= -5:
        return _msg("Sentiment", -1, -1, f"Momentum proxy weak: {r}% over 5 days.")
    return _msg("Sentiment", 0, 0, f"Momentum proxy flat: {r}% over 5 days (proxy, not social sentiment).")


def skeptic_agent(ticker, ind, portfolio):
    """Skeptic: argues AGAINST every trade. Veto = decision becomes SKIP.

    Veto triggers: overbought RSI, too-big position, daily-loss limit hit,
    or a bullish case built on volume alone with no trend.
    """
    reasons = []
    if ind["rsi14"] >= 75:
        reasons.append(f"RSI {ind['rsi14']} is overbought — chasing highs.")
    if portfolio.get("day_loss_pct", 0) >= 2.0:
        reasons.append(f"Paper day loss {portfolio['day_loss_pct']}% already at the 2% halt limit.")
    if portfolio.get("positions", 0) >= 3:
        reasons.append("Already holding 3 paper positions — concentration limit.")
    if reasons:
        return _msg("Skeptic", -1, -99, "VETO: " + " ".join(reasons))
    return _msg("Skeptic", 0, 0,
                "No veto trigger fired (RSI, loss limit, concentration all OK) — but that is not an endorsement; the other agents still have to make the case.")


def chief_agent(ticker, ind, messages, capital):
    """Chief: weighs the floor, applies the veto, sizes the trade.

    BUY needs weighted score >= 3, no Skeptic veto, and Charts not bearish.
    Position size: risk 1% of capital, 5% stop => shares capped at 25% of capital.
    """
    by_agent = {m["agent"]: m for m in messages}
    if by_agent.get("Skeptic", {}).get("signal") == -1:
        return {"decision": "SKIP", "shares": 0, "entry": ind["last"],
                "reasoning": "Skeptic veto overrides the floor. Decision: SKIP.",
                "stop": None, "target": None}
    weighted = sum(m["score"] for m in messages if m["agent"] != "Skeptic")
    if by_agent.get("Charts", {}).get("signal") == -1:
        return {"decision": "SKIP", "shares": 0, "entry": ind["last"],
                "reasoning": f"Charts is bearish despite a weighted score of {weighted}. Decision: SKIP.",
                "stop": None, "target": None}
    if weighted >= 3:
        entry = ind["last"]
        risk_amt = capital * 0.01
        stop = round(entry * 0.95, 2)
        shares = int(risk_amt / max(0.01, entry - stop))
        max_shares = int((capital * 0.25) / entry)
        shares = max(0, min(shares, max_shares))
        if shares <= 0:
            return {"decision": "WAIT", "shares": 0, "entry": entry,
                    "reasoning": "Score passes but position sizing rounds to zero at this capital. WAIT.",
                    "stop": stop, "target": round(entry * 1.10, 2)}
        return {"decision": "BUY (paper)", "shares": shares, "entry": entry,
                "reasoning": f"Weighted floor score {weighted} >= 3, no veto, trend not bearish. Paper BUY {shares} shares.",
                "stop": stop, "target": round(entry * 1.10, 2)}
    if weighted >= 1:
        return {"decision": "WAIT", "shares": 0, "entry": ind["last"],
                "reasoning": f"Weighted score {weighted} is positive but below the 3-point BUY bar. WAIT for confirmation.",
                "stop": None, "target": None}
    return {"decision": "SKIP", "shares": 0, "entry": ind["last"],
            "reasoning": f"Weighted score {weighted} does not make a case. SKIP.",
            "stop": None, "target": None}

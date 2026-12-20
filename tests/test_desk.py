"""Tests for Grok Desk. Run: python3 -m pytest tests/  (or python3 tests/test_desk.py)"""
import os
import sys
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

import run
from desk import agents
from desk.market import fetch_daily, indicators, place_live_order
from desk.portfolio import PaperPortfolio
from run import run_floor

IND = {"last": 150.0, "prev": 148.0, "sma20": 140.0, "sma50": 130.0,
       "rsi14": 55.0, "vol_ratio": 3.4, "ret5_pct": 6.0, "last_date": "2026-11-03"}


def test_scout_flags_3_4x_volume():
    assert agents.scout_agent("X", IND)["signal"] == 1


def test_charts_uptrend_is_bullish():
    assert agents.charts_agent("X", IND)["signal"] == 1


def test_news_without_headlines_never_invents_a_catalyst():
    m = agents.news_agent("X", IND, None)
    assert m["signal"] == 0 and "No verified headlines" in m["reasoning"]


def test_skeptic_veto_forces_skip():
    ind = dict(IND, rsi14=82.0)
    veto = agents.skeptic_agent("X", ind, {"positions": 0, "day_loss_pct": 0})
    assert veto["signal"] == -1
    chief = agents.chief_agent("X", ind, [veto], 10000)
    assert chief["decision"] == "SKIP"


def test_chief_skips_when_charts_is_bearish_despite_bullish_scout():
    ind = dict(IND, last=120.0, sma20=140.0, sma50=150.0)
    scout = agents.scout_agent("X", ind)
    charts = agents.charts_agent("X", ind)
    assert scout["signal"] == 1
    assert charts["signal"] == -1
    msgs = [
        agents.news_agent("X", ind, None),
        scout,
        charts,
        agents.sentiment_agent("X", ind),
        agents.skeptic_agent("X", ind, {"positions": 0, "day_loss_pct": 0}),
    ]
    chief = agents.chief_agent("X", ind, msgs, 10000)
    assert chief["decision"] == "SKIP"
    assert "Charts is bearish" in chief["reasoning"]

    neutral_charts = agents.charts_agent("X", dict(ind, last=135.0, sma20=140.0, sma50=130.0))
    assert neutral_charts["signal"] == 0
    control = agents.chief_agent(
        "X", ind,
        [neutral_charts if m["agent"] == "Charts" else m for m in msgs],
        10000,
    )
    assert control["decision"] == "BUY (paper)"
    assert control["shares"] > 0


def test_chief_sizes_position_by_1pct_risk_and_25pct_cap():
    msgs = [agents.news_agent("X", IND, None), agents.scout_agent("X", IND),
            agents.charts_agent("X", IND), agents.sentiment_agent("X", IND),
            agents.skeptic_agent("X", IND, {"positions": 0, "day_loss_pct": 0})]
    chief = agents.chief_agent("X", IND, msgs, 10000)
    assert chief["decision"] == "BUY (paper)"
    assert chief["shares"] * chief["entry"] <= 2500.01  # 25% cap


def test_live_order_is_impossible():
    try:
        place_live_order("AAPL", 10)
    except RuntimeError as e:
        assert "disabled" in str(e)
    else:
        raise AssertionError("live order should always raise")


def test_demo_floor_runs_and_stays_paper():
    data = run_floor(["AAPL", "MSFT"], 10000, use_demo=True)
    assert data["mode"].startswith("PAPER ONLY")
    assert data["portfolio"]["total_value"] > 0
    assert all(r["source"] == "demo" for r in data["results"])


def test_floor_refuses_to_start_when_halt_file_exists():
    with TemporaryDirectory() as root:
        script = Path(root) / "run.py"
        (script.parent / "HALT").touch()
        with patch.object(run, "__file__", str(script)):
            try:
                run_floor(["AAPL"], 10000, use_demo=True)
            except SystemExit as exc:
                assert "HALT file present, desk stopped" in str(exc)
            else:
                raise AssertionError("the paper desk started despite the HALT file")


def test_fetch_demo_is_deterministic():
    a, _ = fetch_daily("AAPL", use_demo=True)
    b, _ = fetch_daily("AAPL", use_demo=True)
    assert a == b and len(a) == 120


if __name__ == "__main__":
    import traceback
    fns = [v for k, v in sorted(globals().items()) if k.startswith("test_")]
    failed = 0
    for fn in fns:
        try:
            fn()
            print(f"PASS {fn.__name__}")
        except Exception:
            failed += 1
            print(f"FAIL {fn.__name__}")
            traceback.print_exc()
    raise SystemExit(1 if failed else 0)

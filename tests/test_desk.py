"""Tests for Grok Desk. Run: python3 -m pytest tests/  (or python3 tests/test_desk.py)"""
import io
import json
import os
import sys
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

import run
from desk import agents
from desk.market import fetch_daily, indicators, place_live_order
from desk.portfolio import PaperPortfolio
from examples import demo
from run import ConfigError, load_config, parse_args, run_floor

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


def test_demo_ends_with_paper_scoreboard():
    stdout = io.StringIO()
    with redirect_stdout(stdout):
        demo.main()
    assert stdout.getvalue().splitlines()[-1] == (
        "Paper scoreboard | positions 1 (MSFT x10) | cash $8,019.40 | realised P/L $0.00"
    )


def test_cli_ends_with_scoreboard_even_when_all_cash():
    stdout = io.StringIO()
    with patch.object(run, "write_outputs", return_value="out"), redirect_stdout(stdout):
        assert run.main(["--tickers", "AAPL", "--capital", "1500", "--demo"]) == 0
    assert stdout.getvalue().splitlines()[-1] == (
        "Paper scoreboard | positions 0 | cash $1,500.00 | realised P/L $0.00"
    )


def test_scoreboard_excludes_open_position_gains_and_losses():
    portfolio = {"cash": 7000, "pnl": 35, "positions": {
        "AAA": {"shares": 10, "pnl": 50},
        "BBB": {"shares": 5, "pnl": -10},
    }}
    assert run.format_scoreboard(portfolio) == (
        "Paper scoreboard | positions 2 (AAA x10, BBB x5) | cash $7,000.00 | realised P/L -$5.00"
    )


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


def test_portfolio_accounting_rejects_unaffordable_buy():
    pf = PaperPortfolio(1000)
    assert pf.buy("X", 20, 100.0, 95.0, 110.0) is False  # 2000 > cash
    assert pf.buy("X", 0, 100.0, 95.0, 110.0) is False
    assert pf.cash == 1000 and pf.positions == {} and pf.trades == []
    assert pf.buy("X", 5, 100.0, 95.0, 110.0) is True
    assert pf.cash == 500
    mtm = pf.mark_to_market({"X": 120.0})
    assert mtm["total_value"] == 1100.0 and mtm["pnl"] == 100.0
    assert mtm["positions"]["X"]["pnl"] == 100.0
    # A missing price marks at entry, it does not invent a move.
    assert pf.mark_to_market({})["total_value"] == 1000.0


def test_risk_report_math_and_limits():
    pf = PaperPortfolio(10000)
    assert pf.buy("AAA", 10, 200.0, 190.0, 220.0) is True   # 2000 in
    assert pf.buy("BBB", 10, 100.0, 95.0, 110.0) is True    # 1000 in
    risk = pf.risk_report({"AAA": 210.0, "BBB": 100.0})
    # Book: 7000 cash + 2100 + 1000 = 10100.
    assert risk["total_value"] == 10100.0
    assert risk["invested"] == 3100.0 and risk["open_positions"] == 2
    assert risk["exposure_pct"] == round(3100 / 10100 * 100, 2)
    assert risk["cash_pct"] == round(7000 / 10100 * 100, 2)
    aaa = risk["positions"]["AAA"]
    assert aaa["weight_pct"] == round(2100 / 10100 * 100, 2)
    assert aaa["risk_to_stop"] == 200.0  # 10 sh x (210 - 190)
    assert aaa["stop_distance_pct"] == round(20 / 210 * 100, 2)
    assert aaa["target_distance_pct"] == round(10 / 210 * 100, 2)
    assert risk["risk_to_stops"] == 250.0  # 200 + 10 x (100 - 95)
    assert risk["largest_weight_pct"] == aaa["weight_pct"]
    assert risk["breaches"] == []


def test_risk_report_flags_breaches_and_empty_book():
    empty = PaperPortfolio(10000).risk_report({})
    assert empty["exposure_pct"] == 0.0 and empty["cash_pct"] == 100.0
    assert empty["risk_to_stops"] == 0.0 and empty["breaches"] == []

    pf = PaperPortfolio(10000)
    assert pf.buy("BIG", 40, 100.0, 95.0, 110.0) is True  # 40% of book
    risk = pf.risk_report({"BIG": 90.0})  # below the 95 stop
    assert risk["positions"]["BIG"]["stop_breached"] is True
    assert risk["positions"]["BIG"]["risk_to_stop"] == 0.0  # already past it
    text = " ".join(risk["breaches"])
    assert "single-name cap" in text and "paper stop" in text


def test_demo_floor_includes_risk_report():
    data = run_floor(["AAPL", "MSFT"], 10000, use_demo=True)
    risk = data["risk"]
    assert risk["total_value"] == data["portfolio"]["total_value"]
    assert 0.0 <= risk["exposure_pct"] <= 100.0
    assert abs(risk["exposure_pct"] + risk["cash_pct"] - 100.0) < 0.05


def test_fetch_demo_is_deterministic():
    a, _ = fetch_daily("AAPL", use_demo=True)
    b, _ = fetch_daily("AAPL", use_demo=True)
    assert a == b and len(a) == 120


def _write_config(root, content):
    path = Path(root) / "config.json"
    path.write_text(content if isinstance(content, str) else json.dumps(content))
    return str(path)


def test_config_file_provides_tickers_and_capital():
    with TemporaryDirectory() as root:
        path = _write_config(root, {"tickers": ["aapl", " msft "], "capital": 5000})
        assert load_config(path) == {"tickers": ["AAPL", "MSFT"], "capital": 5000.0}
        args = parse_args(["--config", path, "--demo"])
        assert args.tickers == ["AAPL", "MSFT"]
        assert args.capital == 5000.0
        assert args.demo is True


def test_cli_flags_override_config_file():
    with TemporaryDirectory() as root:
        path = _write_config(root, {"tickers": ["AAPL", "MSFT"], "capital": 5000})
        both = parse_args(["--config", path, "--tickers", "nvda,tsla",
                           "--capital", "2500"])
        assert both.tickers == ["NVDA", "TSLA"]
        assert both.capital == 2500.0
        # A flag that is not given leaves the config value in place.
        partial = parse_args(["--config", path, "--capital", "2500"])
        assert partial.tickers == ["AAPL", "MSFT"]
        assert partial.capital == 2500.0
        partial = parse_args(["--config", path, "--tickers", "NVDA"])
        assert partial.tickers == ["NVDA"]
        assert partial.capital == 5000.0


def test_defaults_apply_without_config_or_flags():
    args = parse_args([])
    assert args.tickers == ["AAPL", "MSFT", "NVDA"]
    assert args.capital == 10000.0
    assert args.demo is False
    with TemporaryDirectory() as root:
        # A config may set only one key; the other falls back to default.
        path = _write_config(root, {"capital": 7500})
        args = parse_args(["--config", path])
        assert args.tickers == ["AAPL", "MSFT", "NVDA"]
        assert args.capital == 7500.0


def test_example_config_is_valid():
    path = os.path.join(os.path.dirname(__file__), "..", "examples", "config.json")
    assert load_config(path) == {"tickers": ["AAPL", "MSFT", "NVDA"],
                                 "capital": 10000.0}
    args = parse_args(["--config", path, "--demo"])
    assert args.tickers == ["AAPL", "MSFT", "NVDA"] and args.demo is True


def test_invalid_config_fails_with_clear_error():
    bad_configs = [
        ("{not json", "invalid JSON"),
        (["AAPL"], "top level must be a JSON object"),
        ({"tickers": "AAPL,MSFT"}, "tickers must be a list"),
        ({"tickers": []}, "at least one ticker"),
        ({"tickers": ["AAPL", ""]}, "non-empty string"),
        ({"tickers": [42]}, "non-empty string"),
        ({"capital": "10000"}, "capital must be a number"),
        ({"capital": True}, "capital must be a number"),
        ({"capital": 0}, "capital must be a positive number"),
        ({"capital": -500}, "capital must be a positive number"),
        ({"ticker": ["AAPL"]}, "unknown key"),
    ]
    with TemporaryDirectory() as root:
        for content, expected in bad_configs:
            path = _write_config(root, content)
            try:
                load_config(path)
            except ConfigError as exc:
                assert expected in str(exc), (content, exc)
            else:
                raise AssertionError(f"invalid config accepted: {content!r}")
        try:
            load_config(str(Path(root) / "missing.json"))
        except ConfigError as exc:
            assert "config file not found" in str(exc)
        else:
            raise AssertionError("missing config file accepted")


def test_invalid_config_main_reports_error_without_traceback():
    with TemporaryDirectory() as root:
        path = _write_config(root, "{not json")
        stderr = io.StringIO()
        with redirect_stderr(stderr):
            code = run.main(["--config", path, "--demo"])
        assert code == 2
        assert stderr.getvalue().startswith("Error: invalid JSON")
        assert "Traceback" not in stderr.getvalue()


def test_invalid_cli_values_fail_without_traceback():
    for argv in (["--capital", "0"], ["--capital", "-5"], ["--tickers", " ,"]):
        stderr = io.StringIO()
        with redirect_stderr(stderr):
            try:
                parse_args(argv)
            except SystemExit as exc:
                assert exc.code == 2
            else:
                raise AssertionError(f"invalid CLI values accepted: {argv}")
        assert "Traceback" not in stderr.getvalue()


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

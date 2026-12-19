"""Command-line bridge so Ultron can backtest a strategy with VectorBT.

Prints one JSON object on stdout.

    uv run python quant_bridge.py backtest RELIANCE.NS sma --years 5
    uv run python quant_bridge.py backtest AAPL rsi

Strategies: sma (20/50-day crossover), rsi (buy under 30, sell over 70),
macd (signal-line crossover). Fees 0.1% per trade. Always compared with
plain buy-and-hold over the same period. Research only, never trades.
"""

from __future__ import annotations

import argparse
import json
import re
import sys

STRATEGIES = ("sma", "rsi", "macd")
FEES = 0.001  # shortcut: flat 0.1% a side; use StoMar's backtester for full Indian costs (STT, GST...)


def signals(close, strategy: str):
    import vectorbt as vbt

    if strategy == "sma":
        fast, slow = vbt.MA.run(close, 20), vbt.MA.run(close, 50)
        return fast.ma_crossed_above(slow), fast.ma_crossed_below(slow)
    if strategy == "rsi":
        rsi = vbt.RSI.run(close, 14)
        return rsi.rsi_crossed_below(30), rsi.rsi_crossed_above(70)
    if strategy == "macd":
        m = vbt.MACD.run(close)
        return m.macd_crossed_above(m.signal), m.macd_crossed_below(m.signal)
    raise ValueError(f"strategy must be one of {', '.join(STRATEGIES)}")


def backtest(close, strategy: str) -> dict:
    import vectorbt as vbt

    vbt.settings.returns["year_freq"] = "252 days"  # trading days, so Sharpe isn't overstated
    entries, exits = signals(close, strategy)
    pf = vbt.Portfolio.from_signals(close, entries, exits, fees=FEES, init_cash=100_000, freq="1D")
    hold = vbt.Portfolio.from_holding(close, fees=FEES, init_cash=100_000, freq="1D")
    r = lambda x: round(float(x) * 100, 1)  # noqa: E731
    return {
        "strategy": strategy,
        "from": str(close.index[0].date()),
        "to": str(close.index[-1].date()),
        "total_return_pct": r(pf.total_return()),
        "buy_and_hold_return_pct": r(hold.total_return()),
        "max_drawdown_pct": r(pf.max_drawdown()),
        "sharpe": round(float(pf.sharpe_ratio()), 2),
        "trades": int(pf.trades.count()),
        "win_rate_pct": r(pf.trades.win_rate()) if pf.trades.count() else None,
        "note": "Past results don't predict the future. Research only, not advice.",
    }


def load(ticker: str, years: int):
    import yfinance as yf

    df = yf.download(ticker, period=f"{years}y", interval="1d", auto_adjust=True, progress=False)
    if df is None or df.empty:
        raise ValueError(f"no price data for {ticker} (NSE stocks end in .NS, e.g. TCS.NS)")
    close = df["Close"]
    return close.iloc[:, 0] if close.ndim == 2 else close  # newer yfinance returns one column per ticker


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    b = sub.add_parser("backtest")
    b.add_argument("ticker")
    b.add_argument("strategy", choices=STRATEGIES)
    b.add_argument("--years", type=int, default=5)
    a = ap.parse_args(argv)
    try:
        ticker = a.ticker.strip().upper()
        if not re.fullmatch(r"[A-Z0-9&^.=-]{1,24}", ticker):
            raise ValueError(f"not a ticker: {a.ticker!r}")
        if not 1 <= a.years <= 30:
            raise ValueError("years must be 1 to 30")
        out = {"ticker": ticker, **backtest(load(ticker, a.years), a.strategy)}
    except Exception as exc:  # report every failure as JSON so Ultron can say it
        out = {"error": f"{type(exc).__name__}: {exc}"}
    print(json.dumps(out))
    return 1 if "error" in out else 0


if __name__ == "__main__":
    sys.exit(main())

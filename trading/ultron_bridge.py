"""Command-line bridge so Ultron can use StoMar without StoMar's web server.

StoMar's API and dashboard use ports 8000/5173, the same as Ultron, so Ultron
calls this instead. Prints one JSON object on stdout.

Paper trading is the default. --live goes through StoMar's own live gate
(src/core/trading_mode: four explicit settings) and ExecutionManager, which
re-checks the gate, the daily order budget, quote freshness and the risk
limits on every order. Ultron only calls --live after the user said yes.

    uv run python ultron_bridge.py signal RELIANCE.NS
    uv run python ultron_bridge.py portfolio [--live]
    uv run python ultron_bridge.py order RELIANCE.NS BUY 1 [--live]
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

_TICKER = re.compile(r"^[A-Z0-9&-]{1,20}\.NS$")
MAX_LIVE_QTY = 1000  # shortcut: fixed cap per voice order, make it a setting if you trade bigger


def ticker_of(raw: str) -> str:
    t = raw.strip().upper().replace(" ", "")
    if not t.endswith(".NS"):
        t += ".NS"
    if not _TICKER.match(t):
        raise ValueError(f"not an NSE ticker: {raw!r} (e.g. RELIANCE or RELIANCE.NS)")
    return t


def signal(ticker: str) -> dict:
    from api.routers.scanner import _scan_one

    return _scan_one(ticker) or {
        "error": f"no trained model or price data for {ticker}. "
        "Train it first: uv run src/automation/run_pipeline.py --train-all"
    }


def _live_broker():
    from src.brokers import get_broker

    return get_broker(force_live=True)  # raises unless the full live gate passes


def portfolio(live: bool) -> dict:
    if not live:
        from api.routers.paper_trading import paper_state

        return {"mode": "paper", **paper_state()}
    b = _live_broker()
    return {
        "mode": "live",
        "margin": b.get_margin(),
        "positions": [p.to_dict() for p in b.get_positions()],
    }


def order(ticker: str, side: str, qty: int, live: bool) -> dict:
    side = side.upper()
    if side not in ("BUY", "SELL"):
        raise ValueError("side must be BUY or SELL")
    if qty <= 0:
        raise ValueError("quantity must be at least 1")
    if not live:
        from api.routers.paper_trading import place_order

        return {"mode": "paper", **place_order({"ticker": ticker, "side": side, "quantity": qty})}

    if qty > MAX_LIVE_QTY:
        raise ValueError(f"live voice orders are capped at {MAX_LIVE_QTY} shares")
    from src.data.live import get_live_engine
    from src.trading.execution_manager import ExecutionManager, PortfolioSnapshot
    from src.trading.risk_controls import RiskController, RiskLimits

    broker = _live_broker()
    held = {p.ticker: (p.quantity, p.average_price) for p in broker.get_positions()}
    cash = float(broker.get_margin()["available_cash"])
    equity = cash + sum(abs(q) * px for q, px in held.values())
    snap = PortfolioSnapshot(holdings=held, equity=equity)

    quote = get_live_engine().get_quote(ticker, force=True)
    if not quote.price or quote.is_stale:
        raise ValueError(f"no fresh price for {ticker}; not trading")
    q = {**quote.to_dict(), "close": quote.price}

    em = ExecutionManager(
        broker=broker,
        risk=RiskController(RiskLimits(), initial_capital=equity, persist_state=True),
        max_stale_quote_seconds=15.0,
        max_daily_orders=10,
        portfolio_provider=lambda: snap,
    )
    is_closing = side == "SELL" and held.get(ticker, (0, 0))[0] > 0
    o = em.execute(
        ticker, side, qty,
        quotes={ticker: q},
        order_value=quote.price * qty,
        is_closing=is_closing,
    )
    return {"mode": "live", "price": quote.price, **o.to_dict()}


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("signal")
    s.add_argument("ticker")
    p = sub.add_parser("portfolio")
    p.add_argument("--live", action="store_true")
    o = sub.add_parser("order")
    o.add_argument("ticker")
    o.add_argument("side")
    o.add_argument("quantity", type=int)
    o.add_argument("--live", action="store_true")
    a = ap.parse_args(argv)
    try:
        if a.cmd == "signal":
            out = signal(ticker_of(a.ticker))
        elif a.cmd == "portfolio":
            out = portfolio(a.live)
        else:
            out = order(ticker_of(a.ticker), a.side, a.quantity, a.live)
    except Exception as exc:  # report every failure as JSON so Ultron can say it
        out = {"error": f"{type(exc).__name__}: {exc}"}
    print(json.dumps(out, default=str))
    return 1 if "error" in out else 0


if __name__ == "__main__":
    sys.exit(main())

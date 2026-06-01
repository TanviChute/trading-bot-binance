#!/usr/bin/env python3
"""
CLI entry point for the Binance Futures Testnet Trading Bot.

Usage examples:
    # Market BUY
    python cli.py place --symbol BTCUSDT --side BUY --type MARKET --quantity 0.01

    # Limit SELL
    python cli.py place --symbol BTCUSDT --side SELL --type LIMIT --quantity 0.01 --price 95000

    # Stop-Market BUY (bonus)
    python cli.py place --symbol BTCUSDT --side BUY --type STOP_MARKET --quantity 0.01 --stop-price 90000

    # List open orders
    python cli.py orders --symbol BTCUSDT

    # Account balance
    python cli.py account

Set credentials via environment variables or a .env file:
    BINANCE_API_KEY=your_key
    BINANCE_API_SECRET=your_secret
"""

import os
import sys
import textwrap
from typing import Optional

import click
from dotenv import load_dotenv

# Load .env before anything else
load_dotenv()

from bot.client import BinanceClientError, BinanceFuturesClient
from bot.logging_config import setup_logging
from bot.orders import OrderManager
from bot.validators import (
    validate_order_type,
    validate_price,
    validate_quantity,
    validate_side,
    validate_symbol,
)

# ── Styling helpers ────────────────────────────────────────────────────────────

SEPARATOR = "─" * 60


def _header(text: str) -> None:
    click.echo(f"\n{SEPARATOR}")
    click.echo(f"  {text}")
    click.echo(SEPARATOR)


def _success(text: str) -> None:
    click.echo(click.style(f"\n  ✅  {text}", fg="green", bold=True))


def _error(text: str) -> None:
    click.echo(click.style(f"\n  ❌  {text}", fg="red", bold=True), err=True)


def _info(label: str, value: str) -> None:
    click.echo(f"  {label:<18}: {value}")


# ── Credentials helper ─────────────────────────────────────────────────────────

def _get_client() -> BinanceFuturesClient:
    """Build a client from environment variables."""
    api_key = os.getenv("BINANCE_API_KEY", "").strip()
    api_secret = os.getenv("BINANCE_API_SECRET", "").strip()

    if not api_key or not api_secret:
        _error(
            "BINANCE_API_KEY and BINANCE_API_SECRET must be set.\n"
            "  Export them as environment variables or add them to a .env file."
        )
        sys.exit(1)

    return BinanceFuturesClient(api_key=api_key, api_secret=api_secret)


# ── CLI root ───────────────────────────────────────────────────────────────────

@click.group()
@click.option(
    "--log-level",
    default="INFO",
    type=click.Choice(["DEBUG", "INFO", "WARNING", "ERROR"], case_sensitive=False),
    help="Logging verbosity (default: INFO).",
    show_default=True,
)
def cli(log_level: str) -> None:
    """
    \b
    ╔══════════════════════════════════════════╗
    ║   Binance Futures Testnet Trading Bot    ║
    ╚══════════════════════════════════════════╝

    Place MARKET, LIMIT, and STOP_MARKET orders on the
    Binance USDT-M Futures testnet.

    Credentials are read from BINANCE_API_KEY and
    BINANCE_API_SECRET environment variables (or .env file).
    """
    setup_logging(log_level)


# ── place ──────────────────────────────────────────────────────────────────────

@cli.command("place")
@click.option("--symbol",     required=True,  help="Trading pair, e.g. BTCUSDT.")
@click.option("--side",       required=True,  type=click.Choice(["BUY", "SELL"], case_sensitive=False), help="Order side.")
@click.option("--type",       "order_type",   required=True,
              type=click.Choice(["MARKET", "LIMIT", "STOP_MARKET"], case_sensitive=False),
              help="Order type.")
@click.option("--quantity",   required=True,  help="Order quantity (base asset).")
@click.option("--price",      default=None,   help="Limit price (required for LIMIT orders).")
@click.option("--stop-price", default=None,   help="Stop trigger price (required for STOP_MARKET orders).")
@click.option("--tif",        default="GTC",
              type=click.Choice(["GTC", "IOC", "FOK"], case_sensitive=False),
              help="Time-in-force for LIMIT orders (default: GTC).",
              show_default=True)
def place_order(
    symbol: str,
    side: str,
    order_type: str,
    quantity: str,
    price: Optional[str],
    stop_price: Optional[str],
    tif: str,
) -> None:
    """Place a new futures order on the testnet."""

    # ── Validate inputs up front (before hitting the API) ────────────────────
    try:
        symbol     = validate_symbol(symbol)
        side       = validate_side(side)
        order_type = validate_order_type(order_type)
        qty        = validate_quantity(quantity)
        p          = validate_price(price, order_type)
    except ValueError as exc:
        _error(f"Validation error: {exc}")
        sys.exit(2)

    # ── Print request summary ─────────────────────────────────────────────────
    _header("ORDER REQUEST SUMMARY")
    _info("Symbol",     symbol)
    _info("Side",       side)
    _info("Order Type", order_type)
    _info("Quantity",   str(qty))
    if p is not None:
        _info("Price",  str(p))
    if stop_price:
        _info("Stop Price", stop_price)
    if order_type == "LIMIT":
        _info("Time-in-Force", tif)

    # ── Submit ────────────────────────────────────────────────────────────────
    click.echo(f"\n  Submitting order…")

    try:
        client  = _get_client()
        manager = OrderManager(client)
        result  = manager.place_order(
            symbol=symbol,
            side=side,
            order_type=order_type,
            quantity=str(qty),
            price=str(p) if p else None,
            stop_price=stop_price,
            time_in_force=tif,
        )
    except ValueError as exc:
        _error(f"Validation error: {exc}")
        sys.exit(2)
    except BinanceClientError as exc:
        _error(f"API error [{exc.code}]: {exc.message}")
        sys.exit(1)
    except Exception as exc:
        _error(f"Unexpected error: {exc}")
        sys.exit(1)

    # ── Print response details ────────────────────────────────────────────────
    _header("ORDER RESPONSE DETAILS")
    for line in result.summary_lines():
        click.echo(line)

    if result.is_filled():
        _success(f"Order FILLED — orderId={result.order_id}")
    else:
        _success(f"Order accepted — orderId={result.order_id}  status={result.status}")


# ── orders ─────────────────────────────────────────────────────────────────────

@cli.command("orders")
@click.option("--symbol", default=None, help="Filter by symbol (optional).")
def list_orders(symbol: Optional[str]) -> None:
    """List all open orders on the testnet account."""
    try:
        client = _get_client()
        orders = client.get_open_orders(symbol=symbol.upper() if symbol else None)
    except BinanceClientError as exc:
        _error(f"API error [{exc.code}]: {exc.message}")
        sys.exit(1)
    except Exception as exc:
        _error(f"Unexpected error: {exc}")
        sys.exit(1)

    _header(f"OPEN ORDERS{' — ' + symbol.upper() if symbol else ''}")
    if not orders:
        click.echo("  No open orders found.")
        return

    for o in orders:
        click.echo(
            f"  [{o.get('orderId')}] {o.get('symbol')} {o.get('side')} "
            f"{o.get('type')} qty={o.get('origQty')} price={o.get('price')} "
            f"status={o.get('status')}"
        )
    click.echo(f"\n  Total: {len(orders)} open order(s).")


# ── account ────────────────────────────────────────────────────────────────────

@cli.command("account")
def account_info() -> None:
    """Display futures account balances."""
    try:
        client = _get_client()
        info   = client.get_account_info()
    except BinanceClientError as exc:
        _error(f"API error [{exc.code}]: {exc.message}")
        sys.exit(1)
    except Exception as exc:
        _error(f"Unexpected error: {exc}")
        sys.exit(1)

    _header("ACCOUNT BALANCES (non-zero)")
    assets = [a for a in info.get("assets", []) if float(a.get("walletBalance", 0)) > 0]
    if not assets:
        click.echo("  No funded assets found.")
    for a in assets:
        click.echo(
            f"  {a['asset']:<8} wallet={a['walletBalance']:>16}  "
            f"available={a['availableBalance']:>16}"
        )

    click.echo(f"\n  Total Wallet Balance (USDT): {info.get('totalWalletBalance', 'N/A')}")
    click.echo(f"  Total Unrealised PnL (USDT): {info.get('totalUnrealizedProfit', 'N/A')}")


# ── entry ──────────────────────────────────────────────────────────────────────

if __name__ == "__main__":
    cli()

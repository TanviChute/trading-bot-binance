"""
Order placement logic for the Binance Futures Trading Bot.
"""

from decimal import Decimal
from typing import Any, Dict, Optional

from .client import BinanceFuturesClient
from .logging_config import get_logger
from .validators import (
    validate_order_type, validate_price, validate_quantity,
    validate_side, validate_stop_price, validate_symbol,
)

logger = get_logger("orders")


class OrderResult:
    def __init__(self, raw: Dict[str, Any]):
        self.raw = raw
        self.order_id: int = raw.get("orderId", 0)
        self.client_order_id: str = raw.get("clientOrderId", "")
        self.symbol: str = raw.get("symbol", "")
        self.side: str = raw.get("side", "")
        self.order_type: str = raw.get("type", "")
        self.status: str = raw.get("status", "")
        self.price: str = raw.get("price", "0")
        self.avg_price: str = raw.get("avgPrice", "0")
        self.orig_qty: str = raw.get("origQty", "0")
        self.executed_qty: str = raw.get("executedQty", "0")
        self.time_in_force: str = raw.get("timeInForce", "")
        self.update_time: int = raw.get("updateTime", 0)

    def is_filled(self) -> bool:
        return self.status == "FILLED"

    def summary_lines(self) -> list[str]:
        lines = [
            f"  Order ID      : {self.order_id}",
            f"  Client OID    : {self.client_order_id}",
            f"  Symbol        : {self.symbol}",
            f"  Side          : {self.side}",
            f"  Type          : {self.order_type}",
            f"  Status        : {self.status}",
            f"  Orig Qty      : {self.orig_qty}",
            f"  Executed Qty  : {self.executed_qty}",
        ]
        if self.order_type not in ("MARKET",) and self.price and self.price not in ("0", "0.00000000"):
            lines.append(f"  Limit Price   : {self.price}")
        if self.avg_price and self.avg_price not in ("0", "0.00000", "0.00000000"):
            lines.append(f"  Avg Fill Price: {self.avg_price}")
        if self.time_in_force:
            lines.append(f"  Time-in-Force : {self.time_in_force}")
        return lines


class OrderManager:
    def __init__(self, client: BinanceFuturesClient):
        self._client = client

    def place_market_order(self, symbol, side, quantity):
        symbol = validate_symbol(symbol)
        side = validate_side(side)
        qty = validate_quantity(quantity)
        params = {"symbol": symbol, "side": side, "type": "MARKET", "quantity": str(qty)}
        logger.info("Submitting MARKET order — %s %s qty=%s", side, symbol, qty)
        return OrderResult(self._client.place_order(**params))

    def place_limit_order(self, symbol, side, quantity, price, time_in_force="GTC"):
        symbol = validate_symbol(symbol)
        side = validate_side(side)
        qty = validate_quantity(quantity)
        p = validate_price(price, "LIMIT")
        params = {"symbol": symbol, "side": side, "type": "LIMIT",
                  "quantity": str(qty), "price": str(p), "timeInForce": time_in_force}
        logger.info("Submitting LIMIT order — %s %s qty=%s price=%s TIF=%s", side, symbol, qty, p, time_in_force)
        return OrderResult(self._client.place_order(**params))

    def place_stop_limit_order(self, symbol, side, quantity, stop_price):
        symbol = validate_symbol(symbol)
        side = validate_side(side)
        qty = validate_quantity(quantity)
        sp = validate_stop_price(stop_price, "STOP_MARKET")
        slippage = Decimal("1.005") if side == "BUY" else Decimal("0.995")
        limit_price = (sp * slippage).quantize(Decimal("0.10"))
        params = {"symbol": symbol, "side": side, "type": "STOP",
                  "quantity": str(qty), "stopPrice": str(sp),
                  "price": str(limit_price), "timeInForce": "GTC"}
        logger.info("Submitting STOP order — %s %s qty=%s stopPrice=%s limitPrice=%s",
                    side, symbol, qty, sp, limit_price)
        return OrderResult(self._client.place_order(**params))

    def place_order(self, symbol, side, order_type, quantity,
                    price=None, stop_price=None, time_in_force="GTC"):
        order_type = validate_order_type(order_type)
        if order_type == "MARKET":
            return self.place_market_order(symbol, side, quantity)
        elif order_type == "LIMIT":
            return self.place_limit_order(symbol, side, quantity, price, time_in_force)
        elif order_type == "STOP_MARKET":
            return self.place_stop_limit_order(symbol, side, quantity, stop_price)
        else:
            raise ValueError(f"Unsupported order type: {order_type}")

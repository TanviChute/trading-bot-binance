"""
Binance Futures Testnet REST API client.

Handles HMAC-SHA256 request signing, timestamp management,
and low-level HTTP communication via the `requests` library.
All raw API interactions are centralised here.
"""

import hashlib
import hmac
import time
from typing import Any, Dict, Optional
from urllib.parse import urlencode

import requests

from .logging_config import get_logger

logger = get_logger("client")

BASE_URL = "https://testnet.binancefuture.com"
DEFAULT_TIMEOUT = 10  # seconds


class BinanceClientError(Exception):
    """Raised when the Binance API returns an error response."""

    def __init__(self, code: int, message: str):
        self.code = code
        self.message = message
        super().__init__(f"Binance API error {code}: {message}")


class BinanceFuturesClient:
    """
    Thin wrapper around the Binance USDT-M Futures REST API (testnet).

    Usage:
        client = BinanceFuturesClient(api_key="...", api_secret="...")
        response = client.new_order(symbol="BTCUSDT", side="BUY", ...)
    """

    def __init__(self, api_key: str, api_secret: str, base_url: str = BASE_URL):
        if not api_key or not api_secret:
            raise ValueError("api_key and api_secret must not be empty.")
        self._api_key = api_key
        self._api_secret = api_secret.encode()
        self._base_url = base_url.rstrip("/")
        self._session = requests.Session()
        self._session.headers.update(
            {
                "X-MBX-APIKEY": self._api_key,
                "Content-Type": "application/x-www-form-urlencoded",
            }
        )
        logger.info("BinanceFuturesClient initialised — base_url=%s", self._base_url)

    # ------------------------------------------------------------------
    # Internal helpers
    # ------------------------------------------------------------------

    @staticmethod
    def _timestamp() -> int:
        """Current UTC timestamp in milliseconds."""
        return int(time.time() * 1000)

    def _sign(self, params: Dict[str, Any]) -> str:
        """Return HMAC-SHA256 signature for the given parameter dict."""
        query = urlencode(params)
        signature = hmac.new(self._api_secret, query.encode(), hashlib.sha256).hexdigest()
        return signature

    def _request(
        self,
        method: str,
        path: str,
        params: Optional[Dict[str, Any]] = None,
        signed: bool = False,
    ) -> Dict[str, Any]:
        """
        Execute an HTTP request.

        Args:
            method:  HTTP verb (GET, POST, DELETE …).
            path:    API endpoint path (e.g. '/fapi/v1/order').
            params:  Query / body parameters.
            signed:  Whether to add timestamp + HMAC signature.

        Returns:
            Parsed JSON response as a dict.

        Raises:
            BinanceClientError: For non-200 API responses.
            requests.RequestException: For network-level failures.
        """
        params = params or {}

        if signed:
            params["timestamp"] = self._timestamp()
            params["signature"] = self._sign(params)

        url = f"{self._base_url}{path}"

        logger.debug(
            "HTTP %s %s | params=%s",
            method.upper(),
            url,
            {k: v for k, v in params.items() if k != "signature"},
        )

        try:
            if method.upper() in ("GET", "DELETE"):
                resp = self._session.request(
                    method, url, params=params, timeout=DEFAULT_TIMEOUT
                )
            else:
                resp = self._session.request(
                    method, url, data=params, timeout=DEFAULT_TIMEOUT
                )
        except requests.ConnectionError as exc:
            logger.error("Network connection error: %s", exc)
            raise
        except requests.Timeout:
            logger.error("Request timed out after %ds — %s %s", DEFAULT_TIMEOUT, method, url)
            raise

        logger.debug("Response %d: %s", resp.status_code, resp.text[:500])

        data = resp.json()

        if isinstance(data, dict) and "code" in data and data["code"] != 200:
            err = BinanceClientError(data["code"], data.get("msg", "Unknown error"))
            logger.error("API error — code=%d msg=%s", err.code, err.message)
            raise err

        if resp.status_code >= 400:
            err = BinanceClientError(resp.status_code, resp.text[:200])
            logger.error("HTTP error %d — %s", resp.status_code, resp.text[:200])
            raise err

        return data

    # ------------------------------------------------------------------
    # Public API methods
    # ------------------------------------------------------------------

    def get_exchange_info(self) -> Dict[str, Any]:
        """Retrieve exchange trading rules and symbol information."""
        logger.info("Fetching exchange info")
        return self._request("GET", "/fapi/v1/exchangeInfo")

    def get_account_info(self) -> Dict[str, Any]:
        """Retrieve futures account balances and positions (signed)."""
        logger.info("Fetching account info")
        return self._request("GET", "/fapi/v2/account", signed=True)

    def place_order(self, **order_params: Any) -> Dict[str, Any]:
        """
        Place a new futures order.

        Keyword args are passed directly as API parameters:
            symbol, side, type, quantity, price, timeInForce, stopPrice, etc.

        Returns:
            Order response dict from Binance.
        """
        logger.info(
            "Placing order — symbol=%s side=%s type=%s qty=%s price=%s",
            order_params.get("symbol"),
            order_params.get("side"),
            order_params.get("type"),
            order_params.get("quantity"),
            order_params.get("price", "N/A"),
        )
        response = self._request("POST", "/fapi/v1/order", params=order_params, signed=True)
        logger.info(
            "Order placed — orderId=%s status=%s",
            response.get("orderId"),
            response.get("status"),
        )
        return response

    def cancel_order(self, symbol: str, order_id: int) -> Dict[str, Any]:
        """Cancel an open order by orderId."""
        logger.info("Cancelling order — symbol=%s orderId=%d", symbol, order_id)
        params = {"symbol": symbol, "orderId": order_id}
        return self._request("DELETE", "/fapi/v1/order", params=params, signed=True)

    def get_open_orders(self, symbol: Optional[str] = None) -> list:
        """List open orders, optionally filtered by symbol."""
        params = {}
        if symbol:
            params["symbol"] = symbol
        logger.info("Fetching open orders — symbol=%s", symbol or "ALL")
        return self._request("GET", "/fapi/v1/openOrders", params=params, signed=True)

# Binance Futures Testnet Trading Bot

A clean, well-structured Python CLI application that places **MARKET**, **LIMIT**, and **STOP_MARKET** orders on the Binance USDT-M Futures Testnet.

---

## Project Structure

```
trading_bot/
├── bot/
│   ├── __init__.py          # Package marker
│   ├── client.py            # Binance REST API client (signing, HTTP, error handling)
│   ├── orders.py            # Order placement logic & OrderResult model
│   ├── validators.py        # Input validation (raises ValueError on bad input)
│   └── logging_config.py   # Rotating file + console log setup
├── logs/
│   └── trading_bot.log      # Auto-created; sample log included
├── cli.py                   # Click-based CLI entry point
├── .env.example             # Credential template
├── requirements.txt
└── README.md
```

---

## Setup

### 1. Get Testnet Credentials

1. Visit [https://testnet.binancefuture.com](https://testnet.binancefuture.com)
2. Log in (GitHub login is supported)
3. Go to **API Key** in the top-right menu
4. Generate a new API key/secret pair — save both immediately

### 2. Clone / unzip the project

```bash
cd trading_bot
```

### 3. Create a virtual environment

```bash
python3 -m venv .venv
source .venv/bin/activate        # macOS / Linux
# .venv\Scripts\activate         # Windows
```

### 4. Install dependencies

```bash
pip install -r requirements.txt
```

### 5. Configure credentials

```bash
cp .env.example .env
# Edit .env and fill in your API key and secret:
#   BINANCE_API_KEY=your_key_here
#   BINANCE_API_SECRET=your_secret_here
```

Alternatively, export them as environment variables:

```bash
export BINANCE_API_KEY=your_key_here
export BINANCE_API_SECRET=your_secret_here
```

---

## How to Run

### Place a MARKET order

```bash
# BUY 0.01 BTC at market price
python cli.py place --symbol BTCUSDT --side BUY --type MARKET --quantity 0.01

# SELL 0.05 ETH at market price
python cli.py place --symbol ETHUSDT --side SELL --type MARKET --quantity 0.05
```

### Place a LIMIT order

```bash
# BUY 0.01 BTC with a limit at $65,000
python cli.py place --symbol BTCUSDT --side BUY --type LIMIT --quantity 0.01 --price 65000

# SELL 0.01 BTC with a limit at $70,000, Fill-or-Kill
python cli.py place --symbol BTCUSDT --side SELL --type LIMIT --quantity 0.01 --price 70000 --tif FOK
```

### Place a STOP_MARKET order (bonus)

```bash
# BUY stop trigger at $68,000 (enter long when price breaks up through $68k)
python cli.py place --symbol BTCUSDT --side BUY --type STOP_MARKET --quantity 0.01 --stop-price 68000

# SELL stop trigger at $60,000 (close/short if price drops below $60k)
python cli.py place --symbol BTCUSDT --side SELL --type STOP_MARKET --quantity 0.01 --stop-price 60000
```

### List open orders

```bash
python cli.py orders                    # All symbols
python cli.py orders --symbol BTCUSDT   # Filtered by symbol
```

### View account balances

```bash
python cli.py account
```

### Enable debug logging

```bash
python cli.py --log-level DEBUG place --symbol BTCUSDT --side BUY --type MARKET --quantity 0.01
```

### Get help

```bash
python cli.py --help
python cli.py place --help
```

---

## Example Output

```
────────────────────────────────────────────────────────────
  ORDER REQUEST SUMMARY
────────────────────────────────────────────────────────────
  Symbol            : BTCUSDT
  Side              : BUY
  Order Type        : MARKET
  Quantity          : 0.01

  Submitting order…

────────────────────────────────────────────────────────────
  ORDER RESPONSE DETAILS
────────────────────────────────────────────────────────────
  Order ID          : 4611686018427387903
  Client OID        : x-abc123def456
  Symbol            : BTCUSDT
  Side              : BUY
  Type              : MARKET
  Status            : FILLED
  Orig Qty          : 0.01
  Executed Qty      : 0.01
  Avg Fill Price    : 67543.20

  ✅  Order FILLED — orderId=4611686018427387903
```

---

## Validation Rules

| Field        | Rules                                              |
|--------------|----------------------------------------------------|
| `symbol`     | Non-empty, alphanumeric, 5–12 characters           |
| `side`       | Must be `BUY` or `SELL` (case-insensitive)         |
| `order_type` | Must be `MARKET`, `LIMIT`, or `STOP_MARKET`        |
| `quantity`   | Positive decimal between 0.001 and 100,000         |
| `price`      | Required for LIMIT; must be positive; omit/null for MARKET |
| `stop_price` | Required for STOP_MARKET; must be positive         |

---

## Logging

Logs are written to `logs/trading_bot.log` with automatic rotation (5 MB max, 3 backups kept).

Each log entry includes:
- Timestamp
- Log level
- Module name
- Message (API request params, response status, errors)

Signatures are **never** logged. Raw responses are logged only at `DEBUG` level.

---

## Assumptions

1. **Testnet only** — The base URL is hardcoded to `https://testnet.binancefuture.com`. Swap `BASE_URL` in `bot/client.py` for production (with extreme caution).
2. **USDT-M Futures** — Only cross-margined perpetual futures are targeted. Coin-M (delivery) contracts are not tested.
3. **No exchange-info pre-flight** — Lot size / price filter validation is left to the exchange. The bot surfaces Binance API errors clearly without a redundant local check.
4. **`positionSide=BOTH`** — The bot targets one-way (non-hedge) mode, which is the testnet default.
5. **Direct REST calls** — Uses `requests` directly (no third-party Binance SDK) for transparency and minimal dependencies.

---

## Dependencies

| Package         | Purpose                          |
|-----------------|----------------------------------|
| `requests`      | HTTP client for Binance REST API |
| `click`         | CLI argument parsing & UX        |
| `python-dotenv` | Load `.env` credentials file     |

---

## Error Handling

| Scenario                       | Behaviour                                    |
|--------------------------------|----------------------------------------------|
| Missing / empty credentials    | Prints clear error, exits with code 1        |
| Invalid CLI input              | Validation error printed before API call     |
| Binance API error (e.g. -1121) | Error code + message printed, exits code 1   |
| Network timeout / DNS failure  | Exception caught, logged, printed            |
| Unexpected exceptions          | Caught at CLI boundary, printed cleanly      |

# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Project Overview

Real-time orderflow and market microstructure analytics engine for **crypto perpetual futures scalping** (1-5 minute timeframe). Ingests raw exchange data (trades & orderbook) and transforms it into actionable orderflow metrics like delta, aggression, volume clusters, and absorption detection.

**This is NOT a trading bot** - it's a research, execution analysis, and strategy development tool.

**Designed for USDT-margined perpetual futures markets only. Spot markets are not supported.**

## Market Scope (Futures Only)

- **Market Type**: USDT-margined perpetual futures (cash-settled)
- **Supported Exchanges**: Binance Futures, Bybit Futures
- **Not Supported**: Spot markets, delivery/dated futures
- **Data**: Public WebSocket streams (no API key required)

## Development Commands

```bash
# Run the application
uv run python main.py

# Install dependencies (when added to pyproject.toml)
uv sync
```

## Architecture

The system follows a layered pipeline architecture:

```
Futures Exchange WebSocket → Ingestion → Normalization → Metrics Engine → State Engine → Signal Engine → Outputs
```

### Components

| Directory | Purpose |
|-----------|---------|
| `ingestion/` | Async WebSocket clients for futures trades and orderbook streams |
| `normalization/` | Pydantic event models (TradeEvent, OrderBookLevel) |
| `metrics/` | Stateless orderflow calculations (delta, volume, aggression ratio) |
| `state/` | Rolling window engine (1s, 5s, 30s, 60s windows using deque) |
| `signals/` | Pattern detection (absorption, delta exhaustion) |
| `replay/` | Historical event replay at configurable speeds |
| `storage/` | Raw event recording in JSONL format |

### Key Design Principles

- **Futures-native**: Designed specifically for perpetual futures market behavior
- **Execution-level data**: Focus on raw trades/orderbook, not derived candle indicators
- **Async-first**: All ingestion uses `asyncio` with non-blocking WebSocket architecture
- **Deterministic processing**: Live and replay modes use identical logic for validation
- **Hot path optimization**: Avoid Pandas in hot path; use it only for offline analysis
- **Stateless metrics**: Metrics engine computes without state; State engine handles windowing

### Core Data Models

```python
class TradeEvent(BaseModel):
    timestamp: float
    price: float
    quantity: float
    side: Literal["buy", "sell"]  # Aggressor side
```

### Delta Definition

```
Delta = Aggressive Buy Volume − Aggressive Sell Volume

- Aggressive Buy = trade executed at the ask (buyer lifts offer)
- Aggressive Sell = trade executed at the bid (seller hits bid)
```

Positive delta = net buying pressure. Negative delta = net selling pressure.

### Signal Detection Logic (Absorption)

```
IF delta > delta_threshold
   AND price_range < range_threshold
   AND liquidity_stable == true
THEN emit ABSORPTION signal
```

Absorption occurs when large aggressive order flow fails to move price, indicating strong resting liquidity (common footprint of institutional participation).

## Configuration

System behavior is configured via `config.yaml`:

```yaml
symbol: BTCUSDT
orderbook_depth: 20
windows: [1, 5, 30, 60]
delta_threshold: 250000
volume_spike_multiplier: 3
```

### Binance Futures WebSocket Endpoints

```
Trade stream:    wss://fstream.binance.com/ws/btcusdt@aggTrade
Orderbook:       wss://fstream.binance.com/ws/btcusdt@depth20@100ms
```

## Tech Stack

- Python 3.14+
- asyncio/websockets for real-time data
- pydantic for data models
- NumPy for calculations
- Pandas for non-hot path analysis (offline/replay only)
- matplotlib/plotly for optional visualization

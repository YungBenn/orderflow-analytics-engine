# 📊 Orderflow Analytics Engine

A real-time **orderflow & market microstructure analytics engine** for **crypto perpetual futures scalping** (1–5 minute timeframe), built for **research, execution analysis, and strategy development**.

This project ingests raw exchange data (**trades & orderbook**) and transforms it into **actionable orderflow metrics** such as delta, aggression, volume clusters, and absorption — without relying on lagging candle-based indicators.

> ⚠️ Research-focused system.
> Not an automated trading bot.
> Not financial advice.

---

## 🚀 Motivation

Most retail trading tools are built around indicators derived from candles (RSI, MACD, EMA).
In low-timeframe scalping environments, these indicators are often **lagging and misleading**.

Professional traders instead focus on:

* Aggressive vs passive order flow
* Liquidity behavior and absorption
* Exhaustion and momentum ignition
* Market participant intent at execution level

This project aims to make **institutional-style orderflow analysis transparent, extensible, and engineer-friendly** — with deterministic logic and replayable results.

---

## 🧠 What This Is (and Isn’t)

### ✅ This is:

* A real-time orderflow analytics backend
* A research & execution-support system
* A market microstructure learning project
* A portfolio-grade engineering project
* Designed specifically for **USDT-margined perpetual futures markets**

### ❌ This is NOT:

* An automated trading bot
* A signal-selling platform
* A black-box ML prediction system
* Financial advice

---

## 🧩 Core Features

### 📡 Real-Time Data Ingestion

* Trade stream (Time & Sales)
* Level 2 orderbook (configurable depth)
* Async, non-blocking WebSocket architecture

Orderbook data is used to:

* Track liquidity stability at key price levels
* Validate absorption conditions
* Provide depth context for trade-based metrics

Orderbook data is **not** used for price prediction in v1.

---

### 📐 Orderflow Metrics

* Bid / Ask volume aggregation
* Delta (per window & cumulative)
* Aggression ratio
* Volume cluster detection

#### Delta Definition

```
Delta = Aggressive Buy Volume − Aggressive Sell Volume
```

* Aggressive Buy → trade executed at the ask
* Aggressive Sell → trade executed at the bid

---

### 🧱 Rolling Window State Engine

* 1s, 5s, 30s, 1m rolling windows
* Context-aware aggregation
* Deterministic state updates (live & replay parity)

---

### 🧲 Absorption Detection

Detects scenarios where:

* Aggressive market orders hit the book
* Price fails to move meaningfully
* Resting liquidity absorbs pressure

A common footprint of **institutional participation** in futures markets.

---

### 🔁 Replay Mode (Deterministic)

* Record raw market events
* Replay historical sessions at configurable speeds
* Debug, validate, and iterate **without hindsight bias**

Live mode and replay mode share the **same processing pipeline**.

---

### 📊 Outputs

* Console-based signals
* Metric snapshots
* Optional visualizations (delta, aggression, price)

---

## 📡 Market Data Scope (Futures Only)

This project consumes **public market data from crypto perpetual futures markets**, including:

* Perpetual futures trades (Time & Sales)
* Level 2 futures orderbook data
* Optional futures-specific context (future versions):

  * Open Interest
  * Liquidation events

### Supported Markets

* Binance USDT-M Perpetual Futures
* Bybit USDT Perpetual Futures

> ✅ No API key required
> ✅ Public WebSocket + REST endpoints only

---

## 🏗️ Architecture Overview

```
Exchange WebSocket
        ↓
Data Ingestion (async)
        ↓
Normalization Layer
        ↓
Orderflow Metrics Engine
        ↓
Rolling Window State
        ↓
Signal Detection
        ↓
Logs / Charts / Replay
```

---

## 📁 Project Structure

```
orderflow-analytics-engine/
├── ingestion/        # WebSocket clients
├── normalization/    # Event models & schema
├── metrics/          # Delta, volume, aggression
├── state/            # Rolling window engine
├── signals/          # Absorption & pattern detection
├── replay/           # Market replay engine
├── storage/          # Raw event recording
├── utils/            # Shared utilities
├── docs/             # Documentation
│   ├── PRD.md        # Product Requirements Document
│   └── TDD.md        # Technical Design Document
├── config.yaml       # System configuration
├── main.py           # Entry point
└── README.md
```

---

## ⚙️ Configuration

All system behavior is controlled via `config.yaml`:

```yaml
symbol: BTCUSDT
orderbook_depth: 20

windows:
  - 1
  - 5
  - 30
  - 60

delta_threshold: 250000
volume_spike_multiplier: 3
```

---

## ▶️ Getting Started (Early Stage)

```bash
pip install -r requirements.txt
python main.py --config config.yaml
```

> 🚧 Early-stage research project
> APIs and interfaces may evolve

---

## 🛠️ Tech Stack

* **Language**: Python 3.10+
* **Async**: asyncio, websockets
* **Data**: NumPy, Pandas (offline / replay only)
* **Models**: pydantic
* **Visualization**: matplotlib / plotly (optional)

---

## 🧪 Testing & Validation

* Unit tests for metric calculations
* Replay-based validation for signal logic
* Deterministic processing guarantees

Given the same input data, live and replay modes produce **identical outputs**.

---

## 📈 Example Signal Output

```text
[INFO] ABSORPTION DETECTED
Symbol: BTCUSDT
Price: 67,420
Delta: +3.2M
Window: 5s
```

---

## 🤔 Why Not Traditional Charting Tools?

This project complements traditional platforms by focusing on:

* Raw execution data instead of candle-derived indicators
* Deterministic replay instead of visual-only analysis
* Inspectable, customizable signal logic

It is designed for **understanding market behavior**, not replacing charting software.

---

## 🔮 Roadmap

### v1 (Current)

* Real-time orderflow metrics
* Absorption detection
* Replay infrastructure

### v2

* Liquidity heatmap modeling
* Strategy research layer
* Alert integrations (Telegram / Discord)

### v3

* Execution simulator
* Distributed ingestion
* Go / Rust performance rewrite

---

## 📚 Learning Outcomes

This project demonstrates:

* Real-time system design
* Market microstructure understanding
* Async data processing
* Deterministic replay systems
* Quant-style analytical thinking

---

## ⚠️ Disclaimer

This software is provided for **educational and research purposes only**.
It does not constitute financial advice or a trading recommendation.

Trading cryptocurrencies involves significant risk.

---

## 👤 Author

Built by a software engineer focused on **orderflow, market microstructure, and execution-level trading systems** — as a learning, research, and portfolio project.

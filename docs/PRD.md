# 📘 Product Requirements Document (PRD)

## Project: Orderflow Analytics Engine

## 1. Overview

### 1.1 Purpose

The **Orderflow Analytics Engine** is a real-time market microstructure analysis system designed to ingest **crypto USDT-margined perpetual futures market data** and transform raw execution-level events into actionable **orderflow metrics and signals** for low-timeframe (1–5 minute) scalping.

The system focuses exclusively on **execution behavior and liquidity dynamics**, enabling traders and researchers to analyze:

* Aggressive buying and selling pressure
* Liquidity absorption and exhaustion
* Momentum ignition
* Short-term imbalance between buyers and sellers

The product is intended for **manual scalping support, research, and strategy development**, not for automated trade execution.

---

### 1.2 Target Users

* Crypto scalpers trading **perpetual futures contracts**
* Quant-curious software engineers
* Market microstructure researchers
* Traders using execution-based, low-timeframe (1–5m) strategies
* Engineers building custom trading research tools

---

### 1.3 Problem Statement

Most retail traders rely on **lagging technical indicators** (RSI, MACD, EMA), which are ineffective in fast, execution-driven scalping environments.

Professional traders instead analyze **orderflow and liquidity behavior**, but existing orderflow tools are often:

* Expensive
* Closed-source
* Difficult to customize or extend
* Opaque in how signals are derived

This project aims to provide a **transparent, extensible, and engineer-friendly** orderflow analytics system that exposes how signals are generated and enables reproducible research.

---

### 1.4 Design Principles

* Execution-level data over derived indicators
* Deterministic and replayable analysis
* Transparent logic over black-box models
* Research-first, execution-later architecture
* Futures-native market assumptions

---

## 2. Goals & Non-Goals

### 2.1 Goals

The system MUST:

* Ingest real-time trade and orderbook data via WebSocket
* Support **USDT-margined perpetual futures markets only**
* Compute core orderflow metrics (delta, aggression, volume clusters)
* Detect liquidity-based events such as absorption and exhaustion
* Support replayable analysis for research and validation
* Expose signals via logs, charts, or alerts

---

### 2.2 Non-Goals

The system will NOT:

* Execute trades automatically
* Manage portfolios or positions
* Provide long-term investment indicators
* Predict price direction using ML (out of scope for v1)
* Predict funding rates
* Perform long-term futures positioning
* Trade liquidation events automatically

---

### 2.3 Explicitly Out of Scope (v1)

* Cross-exchange arbitrage
* Sub-millisecond execution latency optimization
* Automated signal-to-order pipelines
* Orderflow-based ML prediction models

---

## 3. Functional Requirements

---

### 3.1 Data Ingestion

The system consumes **public market data primarily via exchange WebSocket APIs**.
REST APIs MAY be used only for **initial orderbook snapshot bootstrapping**.

#### 3.1.1 Trade Stream

The system MUST:

* Subscribe to perpetual futures trade WebSocket streams
* Capture:

  * Trade price
  * Trade quantity
  * Trade timestamp
  * Aggressor side (buy / sell)

**Definitions:**

* Aggressive Buy: trade executed at the ask
* Aggressive Sell: trade executed at the bid

---

#### 3.1.2 Orderbook Stream

The system MUST:

* Subscribe to Level 2 orderbook diff updates
* Maintain an in-memory snapshot of:

  * Top N bid levels
  * Top N ask levels
* Support configurable depth (default: 20 levels)

Orderbook data is primarily used for:

* Liquidity stability analysis
* Absorption validation
* Price range and depth context

Orderbook data is not used for predictive modeling in v1.

---

#### 3.1.3 Futures Market Scope

* Market Type: Futures
* Contract Type: Perpetual (USDT-M)
* Settlement: Cash-settled
* Spot markets are explicitly excluded
* Delivery / dated futures are not supported

---

### 3.2 Core Metrics Engine

#### 3.2.1 Bid / Ask Volume

* Aggregate traded volume by aggressor side
* Support rolling aggregation windows:

  * 1s
  * 5s
  * 30s
  * 1m

---

#### 3.2.2 Delta Calculation

* **Delta = Aggressive Buy Volume − Aggressive Sell Volume**
* Support:

  * Per-window delta
  * Cumulative delta
* Delta MUST be:

  * Time-windowed
  * Replayable
  * Deterministic

---

#### 3.2.3 Aggression Ratio

* Aggression Ratio = Aggressive Buy Volume / Aggressive Sell Volume
* Used to identify directional pressure and imbalance

---

#### 3.2.4 Volume Cluster Detection

* Detect abnormal volume spikes relative to rolling averages
* Sensitivity thresholds MUST be configurable

---

### 3.3 Absorption Detection

#### 3.3.1 Definition

Absorption occurs when **large aggressive order flow fails to move price**, indicating strong resting liquidity.

---

#### 3.3.2 Detection Criteria

The system MUST detect absorption when:

* Delta exceeds a configurable threshold
* Price remains within a tight defined range
* Orderbook liquidity at key levels remains stable

---

### 3.4 State Management

#### 3.4.1 Rolling Windows

The system MUST maintain rolling windows of:

* 1 second
* 5 seconds
* 30 seconds
* 1 minute

Each window MUST store:

* Delta
* Total traded volume
* Price high / low
* Aggression ratio

---

### 3.5 Replay Mode

#### 3.5.1 Data Recording

The system MUST:

* Persist raw trade and orderbook events to disk
* Store data in a strictly time-ordered format

---

#### 3.5.2 Replay Engine

The system SHOULD:

* Replay recorded sessions at configurable speeds
* Use identical processing logic as live mode
* Produce deterministic outputs given the same input data

---

## 4. Outputs

### 4.1 Signals

The system MUST generate signals for:

* Absorption
* Delta exhaustion
* Momentum ignition (optional v1)

Signals SHOULD include:

* Timestamp
* Price level
* Supporting metrics

---

### 4.2 Visualization (Optional)

* Delta histogram
* Cumulative delta vs price
* Aggression ratio over time

---

### 4.3 Alerting (Optional)

* Console logging (v1)
* Telegram / Discord integration (future)

---

## 5. Non-Functional Requirements

### 5.1 Performance

* Event processing latency < 100ms
* Must handle high-frequency trade bursts without data loss

---

### 5.2 Reliability

* Automatic WebSocket reconnect
* Graceful degradation on partial data loss

---

### 5.3 Extensibility

* Modular architecture
* New metrics can be added without modifying ingestion logic

---

### 5.4 Maintainability

* Clear separation of concerns
* Typed data models
* Structured logging for debugging

---

## 6. Technical Stack

### 6.1 Language

* Python 3.10+

---

### 6.2 Libraries

* asyncio / websockets
* pydantic (data models)
* numpy
* pandas (offline analysis & replay only)
* matplotlib / plotly (optional)

---

### 6.3 Storage

* Local filesystem (v1)
* Redis / PostgreSQL (future)

---

## 7. High-Level Architecture

```
Exchange WebSocket
        ↓
Data Ingestion Layer
        ↓
Normalization & Metrics Engine
        ↓
State & Rolling Windows
        ↓
Signals / Visualization / Replay
```

---

## 8. Risks & Mitigations

| Risk                 | Mitigation                         |
| -------------------- | ---------------------------------- |
| High data throughput | Async processing and batching      |
| Exchange downtime    | Reconnect and resubscription logic |
| False signals        | Multi-metric confirmation          |
| Overfitting          | Replay-based validation            |

---

## 9. Success Metrics

* Accurate delta and volume aggregation
* Consistent absorption signal detection
* Replay output matches live processing
* Usable and interpretable for real-time 1–5m scalping analysis

> Success is defined by **analytical usefulness and signal consistency**, not by direct profitability.

---

## 10. Future Enhancements

* Liquidity heatmap modeling
* Strategy backtesting module
* Execution simulator
* Open Interest and liquidation data integration
* Go / Rust rewrite for latency-sensitive use
* ML-based pattern clustering (post-v1)

---

## 11. Appendix

### 11.1 Glossary

* **Delta**: Difference between aggressive buy and sell volume
* **Absorption**: Large aggressive orders absorbed by resting liquidity
* **Aggressor**: Initiator of a market order
* **Liquidity Sweep**: Rapid consumption of resting limit orders

---

### 11.2 Disclaimer

This project is for **research and educational purposes only**.
It does not constitute financial advice or a trading recommendation.

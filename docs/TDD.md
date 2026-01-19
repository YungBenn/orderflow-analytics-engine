# 🛠️ Technical Design Document (TDD)

## Project: Orderflow Analytics Engine (Futures)

## 1. Overview

### 1.1 Purpose

This Technical Design Document (TDD) defines the **architecture, internal components, data flow, and implementation details** of the **Orderflow Analytics Engine**.

The system is designed to process **real-time futures market data** and compute professional-grade **orderflow metrics and signals** for discretionary and systematic trading research.

This document serves as a reference for:

* Implementation guidance
* Codebase consistency
* Performance optimization
* Future extensibility

---

### 1.2 Scope

**Included:**

* Real-time futures data ingestion
* Trade & orderbook normalization
* Orderflow metric computation
* Rolling window aggregation
* Signal detection
* Historical replay & backtesting support

**Explicitly Excluded:**

* Trade execution
* Risk management
* Position tracking
* Exchange account management

---

## 2. Market Specification

The engine is **strictly designed for futures markets**:

* USDT-margined perpetual futures
* Cash-settled contracts
* High-frequency trade & orderbook updates
* Exchanges:

  * Binance Futures
  * Bybit Futures

Spot markets are **not supported**.

---

## 3. System Architecture

### 3.1 High-Level Architecture

```
┌────────────────────────┐
│ Futures Exchange WS    │
│ (Trades / Orderbook)   │
└───────────┬────────────┘
            │
┌───────────▼────────────┐
│ Ingestion Layer        │
│ Async WebSocket        │
└───────────┬────────────┘
            │
┌───────────▼────────────┐
│ Normalization Layer    │
│ Unified Event Models   │
└───────────┬────────────┘
            │
┌───────────▼────────────┐
│ Orderflow Engine       │
│ Metric Computation     │
└───────────┬────────────┘
            │
┌───────────▼────────────┐
│ State Engine           │
│ Rolling Windows        │
└───────────┬────────────┘
            │
┌───────────▼────────────┐
│ Signal Engine          │
│ Pattern Detection     │
└───────────┬────────────┘
            │
┌───────────▼────────────┐
│ Outputs                │
│ Logs / Charts / Files  │
└────────────────────────┘
```

---

## 4. Data Flow

### 4.1 Live Mode

1. WebSocket streams receive futures trades and orderbook updates
2. Raw payloads are normalized into internal event models
3. Orderflow metrics are computed per event
4. Metrics are aggregated into rolling time windows
5. Signal engine evaluates orderflow conditions
6. Signals and metrics are emitted to outputs

---

### 4.2 Replay Mode

1. Historical futures data is loaded from disk
2. Events are replayed in strict chronological order
3. The same processing pipeline as Live Mode is used
4. Outputs are deterministic and reproducible

---

## 5. Component Design

## 5.1 Ingestion Layer

### Responsibilities

* Connect to futures WebSocket APIs
* Subscribe to:

  * Trade streams
  * Orderbook depth streams
* Handle reconnects and heartbeat logic
* Forward raw events downstream

---

### Design Decisions

* Fully asynchronous (`asyncio`)
* One connection per exchange
* Backpressure-safe event queues

---

### Interface

```python
class WebSocketClient:
    async def connect(self) -> None
    async def listen(self) -> AsyncIterator[dict]
```

---

## 5.2 Normalization Layer

### Responsibilities

* Convert exchange-specific payloads into unified internal models
* Enforce schema consistency across exchanges
* Normalize:

  * Timestamps
  * Side semantics (buy/sell)
  * Quantity units

---

### Core Data Models

Using `pydantic` for validation:

```python
class TradeEvent(BaseModel):
    timestamp: float
    price: float
    quantity: float
    side: Literal["buy", "sell"]
```

```python
class OrderBookLevel(BaseModel):
    price: float
    size: float
```

---

## 5.3 Orderflow Metrics Engine

### Responsibilities

* Compute real-time orderflow metrics from trade events
* Remain stateless per event
* Emit metric snapshots to the State Engine

---

### Core Metrics (v1)

* Bid volume
* Ask volume
* Delta (bid − ask)
* Trade count
* Aggressive volume ratio
* Volume imbalance

---

### Interface

```python
class OrderflowMetrics:
    def process_trade(self, trade: TradeEvent) -> None
    def snapshot(self) -> MetricsSnapshot
```

---

## 5.4 State Engine (Rolling Windows)

### Responsibilities

* Maintain rolling time-based windows
* Aggregate metrics over fixed durations
* Provide window-level statistics to Signal Engine

---

### Design

* `collections.deque` for O(1) append/pop
* Time-based eviction
* Supported window sizes:

  * 1s
  * 5s
  * 30s
  * 60s

---

### Interface

```python
class RollingWindow:
    def add(self, metrics: MetricsSnapshot) -> None
    def aggregate(self) -> WindowStats
```

---

## 5.5 Signal Engine

### Responsibilities

* Detect high-level orderflow patterns
* Translate raw metrics into actionable signals
* Remain deterministic and rule-based

---

### Signal Types (Initial)

* Absorption
* Delta exhaustion
* Momentum ignition (optional)

---

### Absorption Detection Logic

```text
IF
  delta > delta_threshold
  AND price_range < range_threshold
  AND volume_high == true
THEN
  emit ABSORPTION signal
```

---

### Interface

```python
class SignalEngine:
    def evaluate(self, stats: WindowStats) -> list[Signal]
```

---

## 5.6 Replay Engine

### Responsibilities

* Load historical futures data
* Replay events with timing control
* Preserve exact event ordering

---

### Design

* Sequential event iterator
* Configurable speed multiplier (1x, 5x, 10x)
* Identical processing pipeline as live mode

---

### Interface

```python
class ReplayEngine:
    def replay(self, events: list[Event], speed: float) -> None
```

---

## 6. Storage Design

### 6.1 Event Storage

* Append-only log format
* JSON Lines (`.jsonl`)
* One file per symbol per day

```json
{"ts": 1700000000.1, "type": "trade", "payload": {...}}
```

---

### 6.2 Directory Layout

```
data/
├── raw/
│   └── BTCUSDT_2024-01-01.jsonl
└── processed/
```

---

## 7. Error Handling & Resilience

### WebSocket Failures

* Automatic reconnect
* Exponential backoff
* Stream resubscription

### Data Integrity

* Timestamp validation
* Out-of-order detection
* Malformed event dropping with logs

---

## 8. Performance Considerations

### Latency Targets

* <100ms per batch
* Minimal allocations
* No blocking I/O in hot path

### Throughput

* Async I/O
* Lightweight objects
* Pandas explicitly avoided in live processing

---

## 9. Logging & Observability

### Log Levels

* INFO: lifecycle events
* DEBUG: metric calculations
* WARN: dropped or late events
* ERROR: connection or parsing failures

Example:

```text
[INFO] ABSORPTION | symbol=BTCUSDT | price=67420 | delta=+3.2M
```

---

## 10. Project Structure

```
orderflow-analytics-engine/
├── ingestion/
├── normalization/
├── metrics/
├── state/
├── signals/
├── replay/
├── storage/
├── utils/
├── docs/
│   ├── PRD.md
│   └── TDD.md
├── config.yaml
├── main.py
└── README.md
```

---

## 11. Configuration

```yaml
symbols:
  - BTCUSDT
windows: [1, 5, 30, 60]
delta_threshold: 250000
replay_speed: 1
```

---

## 12. Security

* No API keys required (public futures data)
* Environment variables reserved for future extensions

---

## 13. Testing Strategy

### Unit Tests

* Delta calculations
* Window aggregation
* Signal logic

### Integration Tests

* WebSocket ingestion
* Replay determinism
* Cross-exchange normalization

---

## 14. Future Extensions

* Kafka-based ingestion
* Distributed processing
* Go/Rust latency-critical rewrite
* Real-time API exposure
* Execution & risk modules (separate service)

---

## 15. Conclusion

This system is designed as a **professional-grade orderflow research engine** for futures markets, prioritizing:

* Determinism
* Performance
* Modular architecture
* Research reproducibility

It serves as a strong foundation for advanced quantitative and discretionary trading workflows.

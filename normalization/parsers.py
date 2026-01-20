from .models import OrderBookLevel, OrderBookSnapshot, TradeEvent


def parse_binance_trade(data: dict) -> TradeEvent:
    """
    Parse Binance Futures aggTrade WebSocket message to TradeEvent.

    Binance Futures @aggTrade message format:
    {
        "e": "aggTrade",  # Event type
        "E": 123456789,   # Event time (ms)
        "s": "BTCUSDT",   # Symbol
        "a": 5933014,     # Aggregate trade ID
        "p": "0.001",     # Price
        "q": "100",       # Quantity
        "f": 100,         # First trade ID
        "l": 105,         # Last trade ID
        "T": 123456785,   # Trade time (ms)
        "m": true         # Is buyer market maker?
    }

    When m=true, buyer is market maker (passive), so seller is aggressor = "sell"
    When m=false, seller is market maker (passive), so buyer is aggressor = "buy"
    """
    return TradeEvent(
        timestamp=data["T"] / 1000.0,  # Convert ms to seconds
        price=float(data["p"]),
        quantity=float(data["q"]),
        side="sell" if data["m"] else "buy",
    )


def parse_binance_orderbook(data: dict) -> OrderBookSnapshot:
    """
    Parse Binance Futures partial book depth WebSocket message to OrderBookSnapshot.

    Binance Futures @depth<levels>@100ms message format:
    {
        "e": "depthUpdate",     # Event type
        "E": 1672515782136,     # Event time (ms)
        "T": 1672515782129,     # Transaction time (ms)
        "s": "BTCUSDT",         # Symbol
        "U": 157,               # First update ID in event
        "u": 160,               # Final update ID in event
        "pu": 156,              # Previous final update ID
        "b": [["0.0024", "10"], ...],  # Bids [price, quantity]
        "a": [["0.0026", "100"], ...]  # Asks [price, quantity]
    }

    Uses transaction time (T) for consistency with trade events.
    Invariant: No system time (time.time()) used in market event parsing.
    """
    if "T" not in data:
        raise ValueError(
            f"Missing 'T' (transaction time) in orderbook message. Keys: {list(data.keys())}"
        )

    return OrderBookSnapshot(
        timestamp=data["T"] / 1000.0,
        bids=[
            OrderBookLevel(price=float(b[0]), size=float(b[1]))
            for b in data.get("b", data.get("bids", []))
        ],
        asks=[
            OrderBookLevel(price=float(a[0]), size=float(a[1]))
            for a in data.get("a", data.get("asks", []))
        ],
    )

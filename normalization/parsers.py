import time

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
    Parse Binance depth WebSocket message to OrderBookSnapshot.

    Binance depth message format:
    {
        "lastUpdateId": 160,
        "bids": [["0.0024", "10"], ...],  # [price, quantity]
        "asks": [["0.0026", "100"], ...]
    }
    """
    return OrderBookSnapshot(
        timestamp=time.time(),
        bids=[
            OrderBookLevel(price=float(b[0]), size=float(b[1]))
            for b in data.get("bids", [])
        ],
        asks=[
            OrderBookLevel(price=float(a[0]), size=float(a[1]))
            for a in data.get("asks", [])
        ],
    )

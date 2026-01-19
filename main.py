"""
Orderflow Analytics Engine - Main Entry Point

Real-time orderflow analytics for cryptocurrency scalping.
Connects to Binance WebSocket streams, processes trades and orderbook data,
computes orderflow metrics, and detects absorption signals.
"""

import asyncio
import logging
import signal
import sys

from ingestion import OrderBookStreamClient, TradeStreamClient
from normalization import parse_binance_orderbook, parse_binance_trade
from signals import SignalEngine
from state import WindowManager
from utils import load_config, setup_logging

logger: logging.Logger | None = None
shutdown_event = asyncio.Event()


def handle_shutdown(signum: int, frame) -> None:
    """Handle graceful shutdown on SIGINT/SIGTERM."""
    if logger:
        logger.info("Shutdown signal received, stopping...")
    shutdown_event.set()


async def process_trades(
    trade_client: TradeStreamClient,
    window_manager: WindowManager,
    signal_engine: SignalEngine,
) -> None:
    """
    Process trade stream and evaluate signals.

    This coroutine:
    1. Connects to the Binance trade WebSocket
    2. Parses incoming trade messages
    3. Adds trades to rolling windows
    4. Periodically evaluates signals across all windows
    """
    await trade_client.connect()

    trade_count = 0
    last_eval_time = 0.0
    eval_interval = 1.0  # Evaluate signals every second

    async for raw_data in trade_client.listen():
        if shutdown_event.is_set():
            break

        try:
            trade = parse_binance_trade(raw_data)
            window_manager.add_trade(trade)
            trade_count += 1

            # Periodic signal evaluation
            if trade.timestamp - last_eval_time >= eval_interval:
                last_eval_time = trade.timestamp
                all_stats = window_manager.get_all_stats()

                for window_size, stats in all_stats.items():
                    if stats:
                        signal_engine.evaluate(stats)

                # Log progress periodically
                if trade_count % 500 == 0 and logger:
                    logger.debug(
                        f"Processed {trade_count} trades | "
                        f"Last price: {trade.price:,.2f}"
                    )

        except KeyError as e:
            if logger:
                logger.warning(f"Missing field in trade data: {e}")
        except Exception as e:
            if logger:
                logger.error(f"Error processing trade: {e}")


async def process_orderbook(
    orderbook_client: OrderBookStreamClient,
    signal_engine: SignalEngine,
) -> None:
    """
    Process orderbook stream for liquidity analysis.

    This coroutine:
    1. Connects to the Binance orderbook WebSocket
    2. Parses depth updates
    3. Updates the signal engine with liquidity state
    """
    await orderbook_client.connect()

    async for raw_data in orderbook_client.listen():
        if shutdown_event.is_set():
            break

        try:
            orderbook = parse_binance_orderbook(raw_data)
            signal_engine.update_orderbook(orderbook)
        except Exception as e:
            if logger:
                logger.error(f"Error processing orderbook: {e}")


async def run() -> None:
    """Main async entry point."""
    global logger

    # Load configuration
    try:
        config = load_config("config.yaml")
    except FileNotFoundError:
        print("Error: config.yaml not found. Please create it first.")
        sys.exit(1)

    logger = setup_logging(config)

    # Print startup banner
    logger.info("=" * 60)
    logger.info("Orderflow Analytics Engine - Starting")
    logger.info(f"Exchange: {config.exchange.upper()}")
    logger.info(f"Symbol: {config.symbol.upper()}")
    logger.info(f"Windows: {config.windows}s")
    logger.info(f"Delta threshold: {config.thresholds.delta_threshold:,.0f}")
    logger.info(f"Price range threshold: {config.thresholds.range_threshold}")
    logger.info("=" * 60)

    # Initialize components
    trade_client = TradeStreamClient(config.websocket.trade_stream)
    orderbook_client = OrderBookStreamClient(config.websocket.orderbook_stream)
    window_manager = WindowManager(config.windows)
    signal_engine = SignalEngine(config.thresholds)

    # Setup signal handlers for graceful shutdown
    signal.signal(signal.SIGINT, handle_shutdown)
    signal.signal(signal.SIGTERM, handle_shutdown)

    # Run both streams concurrently
    try:
        await asyncio.gather(
            process_trades(trade_client, window_manager, signal_engine),
            process_orderbook(orderbook_client, signal_engine),
        )
    except asyncio.CancelledError:
        logger.info("Tasks cancelled")
    finally:
        await trade_client.disconnect()
        await orderbook_client.disconnect()
        logger.info("Orderflow Analytics Engine - Stopped")


def main() -> None:
    """Synchronous entry point."""
    asyncio.run(run())


if __name__ == "__main__":
    main()

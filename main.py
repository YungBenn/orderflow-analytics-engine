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
from tracking import JSONLWriter, OutcomeTracker, SummaryReporter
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
    outcome_tracker: OutcomeTracker | None,
    summary_reporter: SummaryReporter | None,
) -> None:
    """
    Process trade stream and evaluate signals.

    This coroutine:
    1. Connects to the Binance trade WebSocket
    2. Parses incoming trade messages
    3. Adds trades to rolling windows
    4. Periodically evaluates signals across all windows
    5. Tracks signal outcomes and generates random control signals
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

            # Update outcome tracker with every trade for MFE/MAE
            if outcome_tracker:
                outcome_tracker.update_price(trade)

            # Periodic signal evaluation
            if trade.timestamp - last_eval_time >= eval_interval:
                last_eval_time = trade.timestamp
                all_stats = window_manager.get_all_stats()

                for window_size, stats in all_stats.items():
                    if stats:
                        signals = signal_engine.evaluate(stats)

                        # Track emitted signals for outcome measurement
                        if outcome_tracker:
                            for sig in signals:
                                outcome_tracker.track_real_signal(sig)

                # Check for periodic summary reporting
                if summary_reporter:
                    summary_reporter.check_and_report(trade.timestamp)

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

    # Log tracking configuration
    if config.tracking.enabled:
        logger.info("Outcome tracking: ENABLED")
        logger.info(f"  Horizons: {config.tracking.horizons}s")
        logger.info(f"  Output: {config.tracking.output_dir}")
        logger.info(f"  Summary interval: {config.tracking.summary_interval_seconds}s")
    else:
        logger.info("Outcome tracking: DISABLED")

    logger.info("=" * 60)

    # Initialize components
    trade_client = TradeStreamClient(config.websocket.trade_stream)
    orderbook_client = OrderBookStreamClient(config.websocket.orderbook_stream)
    window_manager = WindowManager(config.windows)
    signal_engine = SignalEngine(config.thresholds)

    # Initialize tracking components
    outcome_tracker: OutcomeTracker | None = None
    summary_reporter: SummaryReporter | None = None
    jsonl_writer: JSONLWriter | None = None

    if config.tracking.enabled:
        # Create JSONL writer
        jsonl_writer = JSONLWriter(
            output_dir=config.tracking.output_dir,
            symbol=config.symbol,
        )

        # Create summary reporter
        summary_reporter = SummaryReporter(
            report_interval_seconds=config.tracking.summary_interval_seconds,
        )

        # Create outcome tracker with callbacks
        def on_signal_complete(record):
            """Callback when a signal completes all horizons."""
            jsonl_writer.write_record(record)
            summary_reporter.add_completed_signal(record)

        outcome_tracker = OutcomeTracker(
            symbol=config.symbol,
            on_signal_complete=on_signal_complete,
        )

        # Configure Poisson generator from config
        outcome_tracker.poisson_generator.lambda_estimator.warmup_signals = (
            config.tracking.poisson_warmup_signals
        )
        outcome_tracker.poisson_generator.lambda_estimator.ema_alpha = (
            config.tracking.poisson_ema_alpha
        )
        outcome_tracker.poisson_generator.lambda_estimator.min_lambda = (
            config.tracking.poisson_min_lambda
        )
        outcome_tracker.poisson_generator.lambda_estimator.max_lambda = (
            config.tracking.poisson_max_lambda
        )

    # Setup signal handlers for graceful shutdown
    signal.signal(signal.SIGINT, handle_shutdown)
    signal.signal(signal.SIGTERM, handle_shutdown)

    # Run both streams concurrently
    try:
        await asyncio.gather(
            process_trades(
                trade_client,
                window_manager,
                signal_engine,
                outcome_tracker,
                summary_reporter,
            ),
            process_orderbook(orderbook_client, signal_engine),
        )
    except asyncio.CancelledError:
        logger.info("Tasks cancelled")
    finally:
        await trade_client.disconnect()
        await orderbook_client.disconnect()

        # Cleanup tracking components
        if summary_reporter:
            summary_reporter.force_report()
        if jsonl_writer:
            jsonl_writer.close()

        logger.info("Orderflow Analytics Engine - Stopped")


def main() -> None:
    """Synchronous entry point."""
    asyncio.run(run())


if __name__ == "__main__":
    main()

import logging

from .config import Config


def setup_logging(config: Config) -> logging.Logger:
    """Configure and return the application logger."""
    logging.basicConfig(
        level=getattr(logging, config.logging.level.upper()),
        format=config.logging.format,
    )
    return logging.getLogger("orderflow")

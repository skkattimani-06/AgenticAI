"""
Structured logging configuration using loguru.

Import `logger` anywhere in the app:
    from app.core.logging import logger
"""

import sys

from loguru import logger

from app.core.config import settings

logger.remove()

logger.add(
    sys.stdout,
    level=settings.LOG_LEVEL,
    format=(
        "<green>{time:YYYY-MM-DD HH:mm:ss}</green> | "
        "<level>{level: <8}</level> | "
        "<cyan>{name}</cyan>:<cyan>{function}</cyan>:<cyan>{line}</cyan> - "
        "<level>{message}</level>"
    ),
    backtrace=settings.APP_ENV != "production",
    diagnose=settings.APP_ENV != "production",
)

logger.add(
    "data/logs/app.log",
    rotation="10 MB",
    retention="14 days",
    compression="zip",
    level=settings.LOG_LEVEL,
    enqueue=True,
)

__all__ = ["logger"]

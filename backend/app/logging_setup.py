"""One log file per area (api, agents, database, parser) plus console output."""
import logging
from logging.handlers import RotatingFileHandler
from pathlib import Path

AREAS = ("api", "agents", "database", "parser")


def get_logger(area: str) -> logging.Logger:
    return logging.getLogger(f"assistant.{area}")


def setup_logging(logs_dir: Path) -> None:
    logs_dir.mkdir(parents=True, exist_ok=True)
    formatter = logging.Formatter("%(asctime)s | %(levelname)s | %(name)s | %(message)s")

    root = logging.getLogger("assistant")
    root.setLevel(logging.INFO)
    root.propagate = False
    _reset_handlers(root)
    console = logging.StreamHandler()
    console.setFormatter(formatter)
    root.addHandler(console)

    for area in AREAS:
        logger = get_logger(area)
        _reset_handlers(logger)
        handler = RotatingFileHandler(
            logs_dir / f"{area}.log", maxBytes=1_000_000, backupCount=3, encoding="utf-8"
        )
        handler.setFormatter(formatter)
        logger.addHandler(handler)


def _reset_handlers(logger: logging.Logger) -> None:
    for handler in list(logger.handlers):
        logger.removeHandler(handler)
        handler.close()

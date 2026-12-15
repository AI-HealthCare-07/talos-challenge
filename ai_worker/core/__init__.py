import logging

from ai_worker.core.logger import setup_logger


def get_logger() -> logging.Logger:
    return setup_logger()


default_logger = get_logger()

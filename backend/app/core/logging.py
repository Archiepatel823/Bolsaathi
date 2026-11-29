import logging
from contextvars import ContextVar
from logging.handlers import RotatingFileHandler
from pathlib import Path
from app.core.config import settings

request_id = ContextVar('request_id', default='-')
session_id = ContextVar('session_id', default='-')


class ContextFilter(logging.Filter):
    def __init__(self, low, high):
        super().__init__()
        self.low, self.high = low, high

    def filter(self, record):
        record.request_id = request_id.get()
        record.session_id = session_id.get()
        return self.low <= record.levelno <= self.high


def configure_logging():
    logger = logging.getLogger('bolsaathi')
    logger.setLevel(logging.DEBUG)
    logger.propagate = False
    if logger.handlers:
        return
    Path(settings.log_dir).mkdir(parents=True, exist_ok=True)
    for name, low, high in [('app', 20, 50), ('info', 20, 20), ('debug', 10, 10), ('warn', 30, 50)]:
        handler = RotatingFileHandler(Path(settings.log_dir) / f'{name}.log', maxBytes=settings.log_max_bytes, backupCount=settings.log_backup_count, encoding='utf-8')
        handler.addFilter(ContextFilter(low, high))
        handler.setFormatter(logging.Formatter('%(asctime)s %(levelname)s request=%(request_id)s session=%(session_id)s %(message)s'))
        logger.addHandler(handler)

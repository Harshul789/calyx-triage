import logging
import time


def setup_logging(path):
    path.parent.mkdir(parents=True, exist_ok=True)
    logger = logging.Logger("collections", logging.INFO)
    handler = logging.FileHandler(path, encoding="utf-8", delay=True)
    formatter = logging.Formatter("%(asctime)sZ %(levelname)s %(message)s", "%Y-%m-%dT%H:%M:%S")
    formatter.converter = time.gmtime
    handler.setFormatter(formatter)
    logger.addHandler(handler)
    return logger


def elapsed_ms(start):
    return round((time.perf_counter() - start) * 1000)

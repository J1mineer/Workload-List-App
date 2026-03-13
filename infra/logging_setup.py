
import logging
from logging.handlers import RotatingFileHandler
from . import config as cfg

def init_logging() -> logging.Logger:
    log_dir = cfg.APP_FOLDER / 'logs'
    log_dir.mkdir(parents=True, exist_ok=True)
    log_file = log_dir / 'app.log'

    logger = logging.getLogger('workload_list_app')
    logger.setLevel(logging.INFO)

    fh = RotatingFileHandler(log_file, maxBytes=1_000_000, backupCount=5, encoding='utf-8')
    fmt = logging.Formatter('%(asctime)s [%(levelname)s] %(name)s: %(message)s')
    fh.setFormatter(fmt)
    logger.addHandler(fh)

    sh = logging.StreamHandler()
    sh.setFormatter(fmt)
    logger.addHandler(sh)

    return logger

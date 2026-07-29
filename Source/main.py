import logging
logger = logging.getLogger(__name__)

def _dbg(*args, **kwargs):
    try:
        logger.info(" ".join(str(a) for a in args))
    except Exception:
        pass
    print(*args, **kwargs)

_dbg("Merhaba")

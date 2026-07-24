from dataclasses import dataclass
import logging

logger = logging.getLogger(__name__)

def _dbg(*args, **kwargs):
    try:
        logger.info(" ".join(str(a) for a in args))
    except Exception:
        pass
    print(*args, **kwargs)


@dataclass
class Command:

    action: str

    target: str

    effect: str = ""



class Executor:

    def execute(self, command: Command):

        _dbg("=" * 60)
        _dbg("EXECUTOR")
        _dbg("=" * 60)

        _dbg(command)

        _dbg("=" * 60)

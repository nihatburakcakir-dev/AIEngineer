from Source.Planner.models import Task
import logging

logger = logging.getLogger(__name__)

def _dbg(*args, **kwargs):
    try:
        logger.info(" ".join(str(a) for a in args))
    except Exception:
        pass
    print(*args, **kwargs)


class Planner:

    def plan(self, tasks):

        _dbg("=" * 60)
        _dbg("PLANNER")
        _dbg("=" * 60)

        if tasks is None:

            raise Exception(
                "Workflow is null."
            )

        if len(tasks) == 0:

            raise Exception(
                "Workflow contains no task."
            )

        _dbg(
            "Task Count :",
            len(tasks)
        )

        return tasks

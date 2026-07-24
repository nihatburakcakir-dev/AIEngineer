import logging

logger = logging.getLogger(__name__)

def _dbg(*args, **kwargs):
    try:
        logger.info(" ".join(str(a) for a in args))
    except Exception:
        pass
    print(*args, **kwargs)


class Executor:

    def __init__(

        self,

        registry

    ):

        self.registry = registry

    def execute(

        self,

        plan

    ):

        _dbg()

        _dbg("Executing Plan")

        _dbg("----------------")

        for step in plan:

            tool = self.registry.get(

                step.tool

            )

            if tool is None:

                raise Exception(

                    f"Tool not found : {step.tool}"

                )

            ok = tool.execute(step)

            if not ok:

                _dbg()

                _dbg(

                    "Execution stopped."

                )

                return False

        return True

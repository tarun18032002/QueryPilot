
import logging
import time

from functools import wraps


logging.basicConfig(

    level=logging.INFO,

    format=(
        "%(asctime)s | "
        "%(levelname)s | "
        "%(name)s | "
        "%(message)s"
    )
)


# Reduce unnecessary HTTP request logs
logging.getLogger("httpx").setLevel(
    logging.WARNING
)

logging.getLogger("httpx2").setLevel(
    logging.WARNING
)

logging.getLogger("httpcore").setLevel(
    logging.WARNING
)


def timed_node(function):

    @wraps(function)
    def wrapper(self, state):

        start_time = time.perf_counter()

        logger = logging.getLogger(
            function.__name__
        )

        logger.info("Node started")

        try:

            updates = function(
                self,
                state
            )

        except Exception as error:

            # Display complete traceback
            logger.exception(
                "Node failed: %s",
                function.__name__
            )

            updates = {

                "status": "error",

                "error": (
                    f"{function.__name__} failed: "
                    f"{type(error).__name__}: {error}"
                )
            }

        elapsed = (
            time.perf_counter() - start_time
        )

        timings = dict(
            state.get("timings", {})
        )

        timings[function.__name__] = (

            timings.get(
                function.__name__,
                0.0
            )

            + elapsed
        )

        updates["timings"] = timings

        logger.info(
            "Completed in %.3f seconds",
            elapsed
        )

        return updates

    return wrapper

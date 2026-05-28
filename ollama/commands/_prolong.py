# commands/_prolong.py
import billmgr.misc as misc
import billmgr.logger as logging

LOGGER = logging.get_logger("pmollama")


def prolong(item: int) -> None:
    LOGGER.info("prolong item=%d — срок продлён, контейнер не изменяется", item)
    misc.postprolong(item)
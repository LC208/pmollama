# commands/_suspend.py
import billmgr.misc as misc
from billmgr.exception import XmlException
from ollama.ssh import get_ssh
from ollama.consts import container_name
import billmgr.logger as logging

LOGGER = logging.get_logger("pmollama")


def suspend(item: int) -> None:
    LOGGER.info("suspend item=%d", item)

    ssh  = get_ssh(item)
    name = container_name(item)

    try:
        ssh.run(f"docker pause {name}")
    except Exception as e:
        LOGGER.error("docker pause failed item=%d: %s", item, e)
        raise XmlException("suspend_error") from e

    misc.postsuspend(item)
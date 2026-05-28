# commands/_resume.py
import billmgr.misc as misc
from billmgr.exception import XmlException
from ollama.ssh import get_ssh
from ollama.consts import container_name
import billmgr.logger as logging

LOGGER = logging.get_logger("pmollama")


def resume(item: int) -> None:
    LOGGER.info("resume item=%d", item)

    ssh  = get_ssh(item)
    name = container_name(item)

    try:
        ssh.run(f"docker unpause {name}")
    except Exception as e:
        LOGGER.error("docker unpause failed item=%d: %s", item, e)
        raise XmlException("resume_error") from e

    misc.postresume(item)
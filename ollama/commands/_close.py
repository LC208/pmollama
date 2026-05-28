# commands/_close.py
import billmgr.misc as misc
from billmgr.exception import XmlException
from ollama.ssh import get_ssh
from ollama.consts import container_name
import billmgr.logger as logging

LOGGER = logging.get_logger("pmollama")


def close(item: int) -> None:
    LOGGER.info("close started item=%d", item)

    ssh  = get_ssh(item)
    name = container_name(item)

    # Останавливаем и удаляем контейнер
    # || true — не падаем если контейнер уже удалён (идемпотентность)
    try:
        ssh.run(f"docker stop {name} || true && docker rm {name} || true")
    except Exception as e:
        LOGGER.error("docker remove failed item=%d: %s", item, e)
        raise XmlException("close_error") from e

    # Удаляем volume с моделями
    try:
        ssh.run(f"docker volume rm ollama_{item} || true", raise_on_error=False)
    except Exception as e:
        LOGGER.warning("volume remove failed item=%d: %s", item, e)

    LOGGER.info("close done item=%d", item)
    misc.postclose(item)
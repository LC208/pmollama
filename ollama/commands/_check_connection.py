# commands/_check_connection.py
import billmgr.session as session
from billmgr.exception import XmlException
from ollama.ssh import SSHClient
from ollama.gpu import mps_available
from ollama.consts import GPU_MODE_GPU, GPU_MODE_DEFAULT, GPU_MODE_CPU, MPS_PIPE_DIR
import billmgr.logger as logging

LOGGER = logging.get_logger("pmollama")


def check_connection() -> None:
    xml = session.get_input_xml()
    session.debug_session(xml)

    def get(name: str) -> str:
        node = xml.find(f"./processingmodule/{name}")
        return node.text.strip() if node is not None and node.text else ""

    ssh_host     = get("ssh_host")
    ssh_user     = get("ssh_user")
    ssh_password = get("ssh_password")
    mode         = (get("gpu_mode") or GPU_MODE_DEFAULT).lower()
    if mode not in (GPU_MODE_CPU, GPU_MODE_GPU):
        mode = GPU_MODE_DEFAULT

    LOGGER.info("check_connection host=%s user=%s mode=%s", ssh_host, ssh_user, mode)

    ssh = SSHClient(ssh_host, ssh_user, ssh_password)
    if not ssh.check_conn():
        raise XmlException("ssh_connect_error")

    try:
        out, _, _ = ssh.run("docker info --format '{{.ServerVersion}}'")
        LOGGER.info("docker version: %s", out)
    except Exception as e:
        LOGGER.error("docker not found: %s", e)
        raise XmlException("docker_not_found")

    if mode == GPU_MODE_GPU:
        # В gpu-режиме GPU обязателен — без него запуск CUDA-контейнера не имеет смысла.
        try:
            out, _, _ = ssh.run(
                "nvidia-smi --query-gpu=name,memory.total --format=csv,noheader"
            )
            LOGGER.info("GPU(s) found: %s", out)
        except Exception as e:
            LOGGER.error("gpu-режим, но GPU/nvidia-smi недоступны: %s", e)
            raise XmlException("gpu_not_found")

        # MPS не фатален: без него GPU работает, но без ограничения доли (gpu_pct).
        if mps_available(ssh):
            LOGGER.info("MPS активен на хосте (%s/control)", MPS_PIPE_DIR)
        else:
            LOGGER.warning(
                "MPS не запущен на хосте — gpu_pct работать не будет. "
                "Запустите 'nvidia-cuda-mps-control -d' на сервере."
            )
    else:
        # cpu-режим — GPU не требуется, проверки GPU пропускаем.
        LOGGER.info("cpu-режим: GPU-проверки пропущены")

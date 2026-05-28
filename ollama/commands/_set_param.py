# commands/_set_param.py
import billmgr.misc as misc
from billmgr.exception import XmlException
from ollama.ssh import get_ssh
from ollama.misc import get_addons, get_gpu_mode, get_ollama_tuning, get_vram_limit_gb
from ollama.consts import container_name, GPU_MODE_GPU
import billmgr.logger as logging

LOGGER = logging.get_logger("pmollama")


def set_param(item: int, runningoperation: int) -> None:
    LOGGER.info("set_param item=%d", item)

    ssh  = get_ssh(item)
    name = container_name(item)
    res  = get_addons(item)
    mode = get_gpu_mode(item)

    info = misc.iteminfo(item)
    LOGGER.info(
        "pricelist change: %s -> %s mode=%s cpu=%d ram=%dGB storage=%dGB gpu_pct=%d",
        info.get("lastpricelist"), info["pricelist"], mode,
        res["cpu_count"], res["ram_gb"], res["storage_gb"], res["gpu_pct"],
    )

    # CPU и RAM обновляются на лету в обоих режимах через docker update.
    try:
        ssh.run(
            f"docker update "
            f"--cpus {res['cpu_count']} "
            f"--memory {res['ram_gb']}g "
            f"--memory-swap {res['ram_gb'] * 2}g "
            f"{name}"
        )
        LOGGER.info("docker update done item=%d", item)
    except Exception as e:
        LOGGER.error("docker update failed item=%d: %s", item, e)
        raise XmlException("set_param_error") from e

    # Доля GPU (MPS) задаётся переменной окружения при создании контейнера.
    # docker update её не меняет — изменение применится только после пересоздания
    # (close → open). Здесь только фиксируем новое значение и предупреждаем.
    if mode == GPU_MODE_GPU:
        vram = get_vram_limit_gb(item)
        LOGGER.warning(
            "item=%d gpu_pct=%d vram=%s вступят в силу после пересоздания контейнера "
            "(MPS-лимиты задаются при docker run, не через docker update)",
            item, res["gpu_pct"], f"{vram}GB" if vram else "—",
        )
    # Tuning Ollama (max_loaded/num_parallel/context_length) — это переменные
    # окружения `ollama serve`, задаются при docker run. docker update их не меняет:
    # новые значения применятся только после пересоздания контейнера (close → open).
    tuning_set = {k: v for k, v in get_ollama_tuning(item).items() if v is not None}
    if tuning_set:
        LOGGER.warning(
            "item=%d tuning Ollama %s вступит в силу после пересоздания контейнера",
            item, tuning_set,
        )

    misc.postsetparam(item)
    LOGGER.info("set_param done item=%d", item)

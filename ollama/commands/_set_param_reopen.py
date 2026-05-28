# commands/_set_param_reopen.py
#
# Вариант с ПОЛНЫМ ПЕРЕСОЗДАНИЕМ контейнера.
# В отличие от docker-update-варианта, здесь контейнер удаляется и поднимается
# заново с актуальными флагами — поэтому применяются ВСЕ параметры, включая те,
# что задаются только при docker run: gpu_pct и vram_gb (MPS), tuning-переменные
# Ollama (OLLAMA_MAX_LOADED_MODELS/NUM_PARALLEL/CONTEXT_LENGTH), смена образа cpu↔gpu.
#
# Важно:
#   * Том ollama_{item} НЕ удаляется → модели, .initialized и .api_key сохраняются,
#     повторной загрузки моделей не происходит.
#   * Токен берётся из сохранённого container_token и переиспользуется → у клиента
#     не меняется ключ авторизации. Если токена нет (нештатно) — генерируется новый.
#   * Кратковременный простой услуги на время пересоздания (несколько секунд).
import billmgr.misc as misc
from billmgr.exception import XmlException
from ollama.ssh import get_ssh
from ollama.misc import (
    get_addons, get_gpu_mode, get_ollama_tuning, get_vram_limit_gb,
    get_container_port, get_public_url, get_default_models,
)
from ollama.consts import container_name, image_for_mode
from ollama.gpu import build_run_flags
import billmgr.logger as logging

LOGGER = logging.get_logger("pmollama")


def set_param_reopen(item: int, runningoperation: int) -> None:
    LOGGER.info("set_param (recreate) item=%d", item)

    ssh    = get_ssh(item)
    name   = container_name(item)
    port   = get_container_port(item)
    res    = get_addons(item)
    mode   = get_gpu_mode(item)
    image  = image_for_mode(mode)
    tuning = get_ollama_tuning(item)
    models = get_default_models(item)
    vram   = get_vram_limit_gb(item)

    info = misc.iteminfo(item)
    LOGGER.info(
        "pricelist change: %s -> %s mode=%s image=%s cpu=%d ram=%dGB storage=%dGB gpu_pct=%d vram=%s",
        info.get("lastpricelist"), info["pricelist"], mode, image,
        res["cpu_count"], res["ram_gb"], res["storage_gb"], res["gpu_pct"],
        f"{vram}GB" if vram else "—",
    )
    params = misc.itemparams(item)
    # Переиспользуем существующий токен, чтобы не ломать авторизацию клиента.
    token = params.get("container_token") or misc.random_string(32)
    if not params.get("container_token"):
        LOGGER.warning("item=%d: container_token не найден, сгенерирован новый", item)

    # cpu-режим → gpu_flags == "" ; gpu-режим → --gpus device=N (+ MPS, доля SM, лимит VRAM).
    gpu_flags = build_run_flags(ssh, item, mode, gpu_pct=res["gpu_pct"], vram_gb=vram)

    # Окружение Ollama (как в open): свой ключ, модели (тянутся только при первом
    # старте — том сохранён, повторно не качаются), tuning-аддоны при наличии.
    env_flags = [f"-e OLLAMA_API_KEY={token}"]
    if models:
        env_flags.append(f'-e OLLAMA_MODELS="{models}"')
    for env_name, value in tuning.items():
        if value is not None:
            env_flags.append(f"-e {env_name}={value}")
    env_str = " ".join(env_flags)

    docker_cmd = (
        f"docker run -d "
        f"--name {name} "
        + (f"{gpu_flags} " if gpu_flags else "")
        + f"--cpus {res['cpu_count']} "
        f"--memory {res['ram_gb']}g "
        f"--storage-opt size={res['storage_gb']}g "
        f"-p {port}:11434 "
        f"{env_str} "
        f"-v ollama_{item}:/var/lib/ollama "
        f"--restart unless-stopped "
        f"{image}"
    )

    try:
        # Удаляем старый контейнер, НЕ трогая том (модели сохраняются).
        # docker rm -f останавливает и удаляет; || true — идемпотентность.
        ssh.run(f"docker rm -f {name} || true")
        # Поднимаем заново с актуальными флагами.
        out, _, _ = ssh.run(docker_cmd)
        LOGGER.info("container recreated item=%d: %s", item, out)
    except Exception as e:
        LOGGER.error("recreate failed item=%d: %s", item, e)
        raise XmlException("set_param_error") from e

    # Фиксируем актуальные значения в параметрах услуги.
    container_url = get_public_url(item)
    misc.save_param(item, param="container_name",  value=name)
    misc.save_param(item, param="container_url",   value=container_url)
    misc.save_param(item, param="container_token", value=token, crypted=True)

    misc.postsetparam(item)
    LOGGER.info("set_param (recreate) done item=%d url=%s", item, container_url)
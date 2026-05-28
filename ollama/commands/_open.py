# commands/_open.py
import billmgr.misc as misc
from billmgr.exception import XmlException
from ollama.ssh import get_ssh
from ollama.misc import (
    get_addons, get_container_port, get_public_url, get_gpu_mode,
    get_ollama_tuning, get_default_models, get_vram_limit_gb,
)
from ollama.consts import container_name, image_for_mode
from ollama.gpu import build_run_flags
import billmgr.logger as logging

LOGGER = logging.get_logger("pmollama")


def open(item: int) -> None:
    LOGGER.info("open started item=%d", item)

    ssh    = get_ssh(item)
    name   = container_name(item)
    port   = get_container_port(item)
    res    = get_addons(item)
    mode   = get_gpu_mode(item)
    image  = image_for_mode(mode)
    tuning = get_ollama_tuning(item)
    models = get_default_models(item)
    vram   = get_vram_limit_gb(item)

    LOGGER.info(
        "item=%d mode=%s image=%s cpu=%d ram=%dGB storage=%dGB gpu_pct=%d vram=%s port=%d tuning=%s models=%r",
        item, mode, image,
        res["cpu_count"], res["ram_gb"], res["storage_gb"], res["gpu_pct"],
        f"{vram}GB" if vram else "—", port,
        {k: v for k, v in tuning.items() if v is not None}, models,
    )

    # cpu-режим → gpu_flags == "" ; gpu-режим → --gpus device=N (+ MPS, доля SM, лимит VRAM).
    gpu_flags = build_run_flags(ssh, item, mode, gpu_pct=res["gpu_pct"], vram_gb=vram)

    token = misc.random_string(32)

    # Переменные окружения Ollama.
    # OLLAMA_API_KEY  — свой ключ (иначе образ сгенерирует случайный)
    # OLLAMA_MODELS   — модели для автозагрузки при ПЕРВОМ старте (параметр тарифа)
    # три tuning-аддона — передаём ТОЛЬКО если заданы в тарифе, иначе дефолт Ollama
    env_flags = [f"-e OLLAMA_API_KEY={token}"]
    if models:
        env_flags.append(f'-e OLLAMA_MODELS="{models}"')
    for env_name, value in tuning.items():
        if value is not None:
            env_flags.append(f"-e {env_name}={value}")
    env_str = " ".join(env_flags)

    # Volume          — /var/lib/ollama (см. Dockerfile образа)
    # -p {port}:11434 — Caddy внутри слушает OLLAMA_PORT (дефолт 11434) и проксирует с auth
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
        out, _, _ = ssh.run(docker_cmd)
        LOGGER.info("container started: %s", out)
    except Exception as e:
        LOGGER.error("docker run failed item=%d: %s", item, e)
        raise XmlException("open_error") from e

    container_url = get_public_url(item)
    misc.save_param(item, param="container_name",  value=name)
    misc.save_param(item, param="container_url",   value=container_url)
    misc.save_param(item, param="container_token", value=token, crypted=True)

    misc.postopen(item)
    LOGGER.info("open done item=%d url=%s", item, container_url)

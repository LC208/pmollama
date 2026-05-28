"""
Построение docker-флагов для GPU/CPU режимов.

Два режима обработчика:

  cpu  →  образ hwdsl2/ollama-server (без CUDA).
          GPU не пробрасывается, никаких --gpus / MPS. Контейнер считает на CPU.

  gpu  →  образ hwdsl2/ollama-server:cuda (CUDA 12.9 + compute caps).
          GPU пробрасывается через --gpus device=N.
          Ограничение доли GPU реализуется через NVIDIA MPS:
            * на ХОСТЕ должен быть запущен nvidia-cuda-mps-control -d;
            * каталоги MPS (/tmp/nvidia-mps, /tmp/nvidia-log) пробрасываются в контейнер;
            * --ipc=host нужен, чтобы клиент MPS в контейнере видел демона;
            * CUDA_MPS_ACTIVE_THREAD_PERCENTAGE=N режет долю SM для этого контейнера.
          run.sh образа запускает `ollama serve` с унаследованным окружением и НЕ
          вычищает env, поэтому CUDA_MPS_* доходят до CUDA-runtime Ollama.

Почему НЕ работает иначе:
  - OLLAMA_GPU_OVERHEAD          — run.sh не экспортирует эту переменную в ollama serve;
  - cgroups GPU limits           — Docker без MIG/MPS их не поддерживает;
  - CUDA_MPS_* на не-CUDA образе — в debian-образе нет CUDA-runtime, переменные игнорятся.
"""

from ollama.ssh import SSHClient
from ollama.consts import (
    GPU_MODE_GPU,
    MPS_PIPE_DIR,
    GPU_PCT_DEFAULT,
)
import billmgr.logger as logging

logger = logging.get_logger("pmollama")


def build_run_flags(ssh: SSHClient, item: int, mode: str,
                    gpu_pct: int = GPU_PCT_DEFAULT, vram_gb: int = None) -> str:
    """
    Возвращает строку docker-флагов, зависящих от режима.

    cpu  →  "" (пусто — никаких GPU-флагов).
    gpu  →  '--gpus device=N --ipc=host -v ...mps... -e CUDA_MPS_ACTIVE_THREAD_PERCENTAGE=...
             [-e CUDA_MPS_PINNED_DEVICE_MEM_LIMIT="0=<vram_gb>G"]'
    """
    if mode != GPU_MODE_GPU:
        return ""

    parts = [_gpu_device_flag(ssh, item)]

    # MPS: клиенту нужен ТОЛЬКО pipe-каталог (named pipes/sockets для связи с демоном).
    # CUDA_MPS_LOG_DIRECTORY — забота демона на хосте (дефолт /var/log/nvidia-mps),
    # клиент в него ничего не пишет, поэтому не монтируем и не задаём (см. доки NVIDIA).
    if mps_available(ssh):
        parts += [
            "--ipc=host",
            f"-v {MPS_PIPE_DIR}:{MPS_PIPE_DIR}",
            f"-e CUDA_MPS_PIPE_DIRECTORY={MPS_PIPE_DIR}",
        ]
        pct = _clamp_pct(gpu_pct)
        if pct < 100:
            # Лимит на уровне клиент-процесса: только сужает дефолт демона (доки NVIDIA).
            parts.append(f"-e CUDA_MPS_ACTIVE_THREAD_PERCENTAGE={pct}")
            logger.info("item=%d MPS thread limit=%d%%", item, pct)
        else:
            logger.info("item=%d MPS подключён без ограничения SM (gpu_pct=100)", item)

        # Лимит VRAM на клиента (Volta+ MPS). Ordinal 0 = единственное устройство,
        # видимое контейнеру после --gpus device=N. Формат значения: "<dev>=<N>G".
        if vram_gb and vram_gb > 0:
            parts.append(f'-e CUDA_MPS_PINNED_DEVICE_MEM_LIMIT="0={int(vram_gb)}G"')
            logger.info("item=%d MPS VRAM limit=%dGB (device 0)", item, int(vram_gb))
    else:
        logger.warning(
            "item=%d gpu-режим, но MPS на хосте не найден (%s) — GPU без ограничения "
            "доли SM и без лимита VRAM",
            item, MPS_PIPE_DIR,
        )

    return " ".join(p for p in parts if p)


def _gpu_device_flag(ssh: SSHClient, item: int) -> str:
    """'--gpus device=N' либо '--gpus all' если индекс не определить."""
    gpu_idx = _pick_gpu(ssh, item)
    if gpu_idx is not None:
        return f"--gpus device={gpu_idx}"
    return "--gpus all"


def _pick_gpu(ssh: SSHClient, item: int):
    """Индекс GPU для данного item (round-robin) или None (= все GPU)."""
    try:
        out, _, code = ssh.run(
            "nvidia-smi --query-gpu=index --format=csv,noheader",
            raise_on_error=False,
        )
        if code != 0 or not out.strip():
            return None
        indices = [int(x.strip()) for x in out.strip().splitlines() if x.strip().isdigit()]
        if not indices:
            return None
        return indices[item % len(indices)]
    except Exception as e:
        logger.warning("_pick_gpu failed: %s", e)
        return None


def mps_available(ssh: SSHClient) -> bool:
    """
    Проверяет, что на хосте поднят MPS. Сигналы (любой достаточен):
      * существует control-эндпоинт MPS в каталоге pipe (это FIFO, не сокет);
      * запущен процесс nvidia-cuda-mps-control.
    """
    try:
        out, _, code = ssh.run(
            f"( test -e {MPS_PIPE_DIR}/control "
            f"|| pgrep -x nvidia-cuda-mps-control >/dev/null 2>&1 ) "
            f"&& echo ok || echo no",
            raise_on_error=False,
        )
        return code == 0 and out.strip() == "ok"
    except Exception as e:
        logger.warning("mps_available check failed: %s", e)
        return False


def _clamp_pct(pct: int) -> int:
    try:
        pct = int(pct)
    except (TypeError, ValueError):
        return GPU_PCT_DEFAULT
    return max(1, min(100, pct))

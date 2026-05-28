ITEMTYPE = ["localai"]

# ---------------------------------------------------------------------------
# Режимы работы обработчика (выбираются в настройках обработчика)
#   cpu  — образ без CUDA, контейнер на CPU, GPU не используется
#   gpu  — образ с CUDA + MPS, контейнер получает физический GPU
# ---------------------------------------------------------------------------
GPU_MODE_CPU = "cpu"
GPU_MODE_GPU = "gpu"
GPU_MODE_DEFAULT = GPU_MODE_CPU

# Docker-образы hwdsl2/docker-ollama под каждый режим
IMAGE_CPU = "hwdsl2/ollama-server"        # debian:trixie-slim, без CUDA
IMAGE_GPU = "hwdsl2/ollama-server:cuda"   # nvidia/cuda:12.9.1-base, CUDA + compute caps


def image_for_mode(mode: str) -> str:
    return IMAGE_GPU if mode == GPU_MODE_GPU else IMAGE_CPU


# ---------------------------------------------------------------------------
# MPS (NVIDIA Multi-Process Service)
# Демон nvidia-cuda-mps-control должен быть ЗАПУЩЕН НА ХОСТЕ.
# Клиенту (контейнеру) нужен только PIPE-каталог — через него идут named pipes
# и unix-сокеты связи клиент↔демон; значение должно совпадать у демона и клиента.
# LOG-каталог — забота демона на хосте (дефолт NVIDIA /var/log/nvidia-mps),
# клиент в него ничего не пишет и его не монтирует.
# ---------------------------------------------------------------------------
MPS_PIPE_DIR = "/tmp/nvidia-mps"          # дефолт NVIDIA для pipe-каталога
MPS_LOG_DIR  = "/var/log/nvidia-mps"      # дефолт NVIDIA для логов демона (на хосте)

# Имена аддонов (внутренние имена из типа продукта)
CPU_COUNT   = "cpu_count"
RAM_GB      = "ram_gb"
STORAGE_GB  = "storage_gb"
GPU_PCT     = "gpu_pct"     # доля SM GPU в процентах; работает только в gpu-режиме через MPS
VRAM_GB     = "vram_gb"     # лимит VRAM в ГБ на контейнер; gpu-режим + MPS (Volta+),
                            # реализуется через CUDA_MPS_PINNED_DEVICE_MEM_LIMIT

# Дефолты если аддон не задан в тарифе
CPU_COUNT_DEFAULT   = 2
RAM_GB_DEFAULT      = 4
STORAGE_GB_DEFAULT  = 20
GPU_PCT_DEFAULT     = 100   # 100 = без ограничения SM (MPS подключён, но не режет)

# ---------------------------------------------------------------------------
# Опциональные аддоны тонкой настройки Ollama (числовые, на уровне ТАРИФА).
# Если аддон в тарифе не задан — соответствующая переменная окружения НЕ
# передаётся в контейнер, и Ollama использует своё значение по умолчанию.
# run.sh образа экспортирует эти три переменные в `ollama serve`.
# ---------------------------------------------------------------------------
OLLAMA_MAX_LOADED_MODELS = "ollama_max_loaded_models"
OLLAMA_NUM_PARALLEL      = "ollama_num_parallel"
OLLAMA_CONTEXT_LENGTH    = "ollama_context_length"

# Список моделей для автозагрузки при первом старте (env OLLAMA_MODELS).
# Это строка с запятыми, а не число — числовым аддоном тарифа быть не может,
# поэтому задаётся параметром ТАРИФА.
OLLAMA_MODELS_PARAM = "ollama_models"

PICKLE_PATH = "/usr/local/mgr5/var/pmollama"


def container_name(item: int) -> str:
    return f"ollama_{item}"


def container_port(base_port: int, item: int) -> int:
    return base_port + item

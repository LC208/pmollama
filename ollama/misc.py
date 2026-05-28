import billmgr.misc as misc
import billmgr.db as db
import billmgr.logger as logging
from ollama.consts import (
    CPU_COUNT, RAM_GB, STORAGE_GB, GPU_PCT, VRAM_GB,
    CPU_COUNT_DEFAULT, RAM_GB_DEFAULT, STORAGE_GB_DEFAULT, GPU_PCT_DEFAULT,
    GPU_MODE_DEFAULT, GPU_MODE_CPU, GPU_MODE_GPU,
    OLLAMA_MAX_LOADED_MODELS, OLLAMA_NUM_PARALLEL, OLLAMA_CONTEXT_LENGTH,
    OLLAMA_MODELS_PARAM,
)

logger = logging.get_logger("pmollama")


def get_module_params(item: int) -> dict:
    module_id = misc.get_item_processingmodule(item)
    return misc.get_module_params(module_id)


def get_addons(item: int) -> dict:
    """
    Читает аддоны тарифа для услуги.
    misc.itemaddons() → Dict[str, Addon(value, measure, bill_type)]
    Addon — NamedTuple; value берём через [0], measure через [1].
    value всегда str, приводим к нужному типу здесь.
    """
    addons = misc.itemaddons(item)
    logger.info("itemaddons item=%d: %s", item, addons)

    def i(key, default):
        return int(addons[key][0]) if key in addons else default

    return {
        "cpu_count":  i(CPU_COUNT,  CPU_COUNT_DEFAULT),
        "ram_gb":     i(RAM_GB,     RAM_GB_DEFAULT),
        "storage_gb": i(STORAGE_GB, STORAGE_GB_DEFAULT),
        # gpu_pct — опциональный аддон, применяется только в gpu-режиме через MPS.
        # Если в тарифе его нет — 100 (без ограничения доли SM).
        "gpu_pct":    i(GPU_PCT,    GPU_PCT_DEFAULT),
    }


def _normalize_mode(value: str) -> str:
    """Приводит значение параметра обработчика к cpu/gpu, по умолчанию cpu."""
    value = (value or "").strip().lower()
    return value if value in (GPU_MODE_CPU, GPU_MODE_GPU) else GPU_MODE_DEFAULT


def get_gpu_mode(item: int) -> str:
    """Режим обработчика (cpu/gpu) для услуги."""
    params = get_module_params(item)
    return _normalize_mode(params.get("gpu_mode"))


def get_gpu_mode_from_module(module: int) -> str:
    """Режим обработчика (cpu/gpu) по ID обработчика."""
    params = misc.get_module_params(module)
    return _normalize_mode(params.get("gpu_mode"))


def get_ollama_tuning(item: int) -> dict:
    """
    Опциональные числовые аддоны тонкой настройки Ollama.
    Возвращает {ENV_NAME: int | None}. None = «аддон не задан» → переменную
    окружения не передаём, Ollama использует своё значение по умолчанию.
    Значения <= 0 трактуются как «не задано».
    """
    addons = misc.itemaddons(item)

    def opt(key):
        if key not in addons:
            return None
        try:
            v = int(addons[key][0])
        except (TypeError, ValueError):
            return None
        return v if v > 0 else None

    return {
        "OLLAMA_MAX_LOADED_MODELS": opt(OLLAMA_MAX_LOADED_MODELS),
        "OLLAMA_NUM_PARALLEL":      opt(OLLAMA_NUM_PARALLEL),
        "OLLAMA_CONTEXT_LENGTH":    opt(OLLAMA_CONTEXT_LENGTH),
    }


def get_vram_limit_gb(item: int):
    """
    Опциональный аддон лимита VRAM (ГБ) на контейнер.
    Возвращает int (>0) или None = «не задан» → лимит памяти не применяем.
    Работает только в gpu-режиме при поднятом MPS (Volta+).
    """
    addons = misc.itemaddons(item)
    if VRAM_GB not in addons:
        return None
    try:
        v = int(addons[VRAM_GB][0])
    except (TypeError, ValueError):
        return None
    return v if v > 0 else None


def get_default_models(item: int) -> str:
    """
    Список моделей для автозагрузки при первом старте (env OLLAMA_MODELS).
    Задаётся параметром ТАРИФА. Пустая строка = ничего не тянуть.
    """
    params = misc.get_pricelist_params(misc.iteminfo(item)["pricelist"])
    return (params.get(OLLAMA_MODELS_PARAM) or "").strip()


def get_container_port(item: int) -> int:
    params    = get_module_params(item)
    base_port = int(params.get("base_port", "11434"))
    return base_port + item


def get_public_url(item: int) -> str:
    params = get_module_params(item)
    port   = get_container_port(item)
    base   = params["public_url"].rstrip("/")
    return f"{base}:{port}"


def get_account_email(item: int) -> str:
    info   = misc.iteminfo(item)
    acc_id = info["account_id"]
    rows   = db.db_query(
        "SELECT email FROM user WHERE account=%s ORDER BY id ASC", acc_id
    )
    return rows[0]["email"] if rows else f"user_{item}@example.com"

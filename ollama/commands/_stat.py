# commands/_stat.py
from datetime import datetime, date

import billmgr.misc as misc
from ollama.ssh import get_ssh_from_module
from ollama.consts import container_name, CPU_COUNT, RAM_GB, STORAGE_GB
import billmgr.logger as logging

LOGGER = logging.get_logger("pmollama")

# Единица по умолчанию для записи памяти в статистику
STAT_MEASURE_DEFAULT = "gib"


def stat(module: int) -> None:
    LOGGER.info("stat module=%d", module)

    ssh   = get_ssh_from_module(module)
    items = misc.get_items_for_sync(module)
    LOGGER.info("items to stat: %s", list(items))

    for item in items:
        try:
            name = container_name(item)

            out, _, code = ssh.run(
                f"docker stats {name} --no-stream "
                "--format '{{.CPUPerc}} {{.MemUsage}} {{.BlockIO}}' 2>/dev/null",
                raise_on_error=False,
            )

            if code != 0 or not out:
                LOGGER.warning("no stats for item=%d container=%s", item, name)
                continue

            parts   = out.split()
            cpu_pct = float(parts[0].rstrip("%"))
            mem_used, mem_source_measure = _parse_mem(parts[1])
            storage_bytes, storage_source_measure = _get_volume_size_gb(ssh, item)

            # Мера для записи — берём из аддона тарифа (Addon[1] == measure)
            addons = misc.itemaddons(item)
            stat_measure_mem = addons[RAM_GB][1] if RAM_GB in addons else STAT_MEASURE_DEFAULT
            stat_measure_storage = addons.get(STORAGE_GB, (None, STAT_MEASURE_DEFAULT))[1]

            try:
                mem_to_stat = mem_used * misc.get_relation(mem_source_measure, stat_measure_mem)
            except Exception as e:
                LOGGER.warning("item=%d: get_relation(%s→%s) failed: %s",
                               item, mem_source_measure, stat_measure_mem, e)
                mem_to_stat  = mem_used
                stat_measure_mem = mem_source_measure


            try:
                storage_to_stat = storage_bytes * misc.get_relation("byte", stat_measure_storage)
            except Exception as e:
                LOGGER.warning("item=%d: get_relation(byte→%s) failed: %s",
                                item, stat_measure_storage, e)
                storage_to_stat = storage_bytes / (1024**3)  # fallback в GiB
                stat_measure_storage = "gib"

            # summarize_duplication=False — оба параметра мгновенные (текущий момент),
            # суммировать при повторной записи за тот же день нельзя:
            # cpu_pct — процент загрузки прямо сейчас, не накопительный
            # mem_to_stat — занятая память прямо сейчас, не накопительный
            misc.insert_stat(item, datetime.now(), CPU_COUNT, cpu_pct,     "percent", summarize_duplication=False)
            misc.insert_stat(item, datetime.now(), RAM_GB,    mem_to_stat, stat_measure_mem, summarize_duplication=False)
            misc.insert_stat(item, datetime.now(), STORAGE_GB, storage_to_stat,  stat_measure_storage, summarize_duplication=False)
            
            LOGGER.info("stat item=%d cpu=%.1f%% mem=%.3f %s storage=%.3f %s",
                        item, cpu_pct, mem_to_stat, stat_measure_mem,
                        storage_to_stat, stat_measure_storage)

        except Exception as e:
            LOGGER.error("stat failed item=%d: %s", item, e)

    misc.poststat(module, date.today())


def _parse_mem(mem_str: str) -> tuple:
    """
    Разбирает строку docker stats вида '3.2GiB' в (value: float, measure: str).
    Меры в нижнем регистре совпадают с intname в таблице measure BILLmanager.
    """
    mem_str = mem_str.strip()
    for suffix, measure in [("GiB", "gib"), ("MiB", "mib"), ("KiB", "kib"), ("B", "byte")]:
        if mem_str.endswith(suffix):
            return float(mem_str[:-len(suffix)]), measure
    return 0.0, "byte"


def _get_volume_size_gb(ssh, item: int) -> tuple:
    """
    Возвращает (size_bytes: float, measure: str) для тома контейнера.
    measure всегда 'byte'.
    Если том не найден или ошибка — возвращает (0.0, 'byte').
    """
    vol_name = f"ollama_{item}"
    # Получаем Mountpoint
    inspect_cmd = f"docker volume inspect {vol_name} --format '{{{{.Mountpoint}}}}' 2>/dev/null"
    mountpoint, _, code = ssh.run(inspect_cmd, raise_on_error=False)
    if code != 0 or not mountpoint or mountpoint.strip() == '':
        LOGGER.warning("volume %s not found or empty mountpoint", vol_name)
        return 0.0, "byte"
    mountpoint = mountpoint.strip()
    # Вычисляем размер директории в байтах
    du_cmd = f"du -sb {mountpoint} 2>/dev/null | cut -f1"
    size_str, _, code = ssh.run(du_cmd, raise_on_error=False)
    if code != 0 or not size_str:
        LOGGER.warning("failed to get size for %s", mountpoint)
        return 0.0, "byte"
    try:
        size_bytes = float(size_str.strip())
    except ValueError:
        size_bytes = 0.0
    return size_bytes, "byte"
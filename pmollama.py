#!/usr/bin/env python3
"""
Точка входа модуля pmollama.
Развёртывание Ollama в Docker на выделенном GPU-сервере.
"""
import sys
import os
from enum import Enum

sys.path.insert(0, "/usr/local/mgr5/lib/python")

from billmgr.modules.processing import ProcessingModule, Feature
from billmgr.exception import XmlException
import billmgr.logger as logging
import ollama.commands as cmd

logging.init_logging("pmollama")
LOGGER = logging.get_logger("pmollama")

class ExFeature(Enum):
    """
        Заглушка для добавление фич не находящихся в billmgr.modules.processing.Feature
    """
    DATACENTER = 'datacenter'

class OllamaModule(ProcessingModule):

    def __init__(self) -> None:
        super().__init__(itemtypes={"localai"})
        self.set_description("Ollama Docker на выделенном GPU-сервере")
        self._add_callable_feature(Feature.OPEN,                 cmd.import_func("open"))
        self._add_callable_feature(Feature.CLOSE,                cmd.import_func("close"))
        self._add_callable_feature(Feature.SUSPEND,              cmd.import_func("suspend"))
        self._add_callable_feature(Feature.RESUME,               cmd.import_func("resume"))
        self._add_callable_feature(Feature.SET_PARAM,            cmd.import_func("set_param"))
        self._add_callable_feature(Feature.STAT,                 cmd.import_func("stat"))
        self._add_callable_feature(Feature.CHECK_CONNECTION,     cmd.import_func("check_connection"))
        self._add_callable_feature(Feature.PROLONG,              cmd.import_func("prolong"))
        self._add_callable_feature(Feature.CONNECTION_FORM_TUNE, cmd.import_func("tune_connection"))
        # DATACENTER - обязательная фича для обработчиков кастомных типов продуктов(созданных через интерфейс BILLmanager)
        # Без него тарифный план с данным обработчиком не будет отображаться для клиентов.
        self._add_feature(ExFeature.DATACENTER)
        # Наличие фичи PRICELIST_DYNAMIC_SETTINGS
        #    делает отображение метадаты вида pricelist.{binaryname}.{itemtype}
        #    зависимым от выбранного обработчика в тарифе
        #    без фичи эта метадат отображается при создании тарифа
        #    не зависмо от того выбран обработчик {binaryname} или нет
        # Например, такая метадата будет отображаться 
        #    только если при создании или редактировании тарифа
        #    к тарифу подключен обработчик pmollama
        #<metadata name="pricelist.pmollama.localai" type="form">
        #    <form>
        #        <field name="ollama_models">
        #            <input type="text" name="ollama_models" private="yes"/>
        #        </field>
        #    </form>
        #</metadata>
        self._add_feature(Feature.PRICELIST_DYNAMIC_SETTINGS)


    def get_module_param(self):
        """
        Параметры обработчика.
        Ключи должны совпадать с name полей в <metadata name="processing.edit.pmollama">.
        Только перечисленные здесь параметры BILLmanager сохраняет в БД.
        """
        return {
            "ssh_host":     {},
            "ssh_user":     {},
            "ssh_password": {"crypted": "yes"},
            "base_port":    {},
            "public_url":   {},
            "gpu_mode":     {},
        }

    def _on_raise_exception(self, args, err: XmlException) -> None:
        super()._on_raise_exception(args, err)
        LOGGER.extinfo("exception args=%s err=%s", args, err)
        sys.stdout.write(err.as_xml())


def _is_venv():
    return sys.prefix != sys.base_prefix


if __name__ == "__main__":
    if not _is_venv():
        real_dir = os.path.dirname(os.path.realpath(__file__))
        venv_py  = os.path.abspath(
            os.path.join(real_dir,"..", "src", "pmollama" ,"venv-pmollama", "bin", "python")
        )
        if os.path.isfile(venv_py) and os.access(venv_py, os.X_OK):
            os.execv(venv_py, [venv_py] + sys.argv)
        else:
            print(f"venv not found at {venv_py}", file=sys.stderr)
            sys.exit(1)

    LOGGER.extinfo(sys.argv)
    OllamaModule().run()

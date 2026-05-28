MGR    = billmgr
PLUGIN = pmollama
BASE  ?= /usr/local/mgr5
SRC    = $(shell pwd)
VENV_PATH = $(SRC)/venv-pmollama

.PHONY: dist-prepare copy-lib

dist-prepare: $(DISTDIR)/processing/pmollama copy-lib

$(DISTDIR)/processing/pmollama: $(SRC)/pmollama.py
	@mkdir -p $(DISTDIR)/processing/
	cp -f $(SRC)/pmollama.py $(DISTDIR)/processing/pmollama
	sed -i '1s|^#!.*|#!$(VENV_PATH)/bin/python3|' $(DISTDIR)/processing/pmollama
	chmod 755 $(DISTDIR)/processing/pmollama

# Либу копируем безусловно (phony-цель), с чистой перекладкой:
#  - rm -rf перед копированием — чтобы удалённые из исходников модули исчезали и в dist;
#  - cp -rf $(SRC)/ollama/. — переносит всё содержимое, включая вложенные commands/*;
#  - чистим __pycache__, чтобы не тащить .pyc.
copy-lib:
	@rm -rf $(DISTDIR)/lib/python/ollama
	@mkdir -p $(DISTDIR)/lib/python/ollama
	cp -rf $(SRC)/ollama/. $(DISTDIR)/lib/python/ollama/
	@find $(DISTDIR)/lib/python/ollama -name __pycache__ -type d -prune -exec rm -rf {} +

include $(BASE)/src/isp.mk
#!/usr/bin/env bash
. /usr/local/mgr5/lib/pkgsh/core_pkg_funcs.sh

ExitError() { Error "${@}"; exit 1; }

InstallDeps() {
    Info "Installing dependencies..."
    PKGS="billmanager-plugin-python-libs python3-pip make"
    case ${OSTYPE} in
        REDHAT) PKGS="$PKGS coremanager-devel" ;;
        DEBIAN) PKGS="$PKGS coremanager-dev python3-venv" ;;
        *)      ExitError "Unknown OS type" ;;
    esac

    PkgInstall "${PKGS}"            || ExitError "Failed to install system packages"

    # Создаём изолированное окружение для зависимостей модуля.
    # Это нужно чтобы зависимости pmollama не конфликтовали
    # с системным Python и другими модулями BILLmanager.
    python3 -m venv venv-pmollama   || ExitError "Failed to create venv"

    VENV="./venv-pmollama"
    "$VENV/bin/pip3" install --upgrade pip       || ExitError "pip upgrade failed"
    "$VENV/bin/pip3" install -r requirements.txt || ExitError "Failed to install deps"
}

InstallModule() {
    Info "Installing pmollama..."
    CURRDIR=$(pwd)
    DESTDIR=/usr/local/mgr5/src/pmollama

    # Копируем исходники в целевую директорию
    mkdir -p "${DESTDIR}" && cp -rfa "${CURRDIR}"/* "${DESTDIR}"/

    # make install раскладывает файлы по нужным местам через Makefile:
    # processing/pmollama → /usr/local/mgr5/processing/
    # xml/ → /usr/local/mgr5/etc/xml/
    # dist/skins/ → /usr/local/mgr5/skins/
    cd "${DESTDIR}" && make install || ExitError "make install failed"
    cd "${CURRDIR}"

    Info "Done"
}

InstallDeps
InstallModule
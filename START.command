#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")"
echo 'Activity / Generative Lab — private local prototype'

# Local environment first. Never remove or replace an existing invalid venv.
fail() { printf 'DiGEST: %s\n' "$*" >&2; exit 1; }
compatible_python() {
  [ -x "$1" ] && "$1" -c 'import sys;sys.exit(sys.version_info < (3,11))' >/dev/null 2>&1
}
local_venv() {
  [ -d .venv ] && [ ! -L .venv ] && [ -x .venv/bin/python ] &&
    .venv/bin/python -c 'import os,sys;sys.exit(not (sys.version_info >= (3,11) and sys.prefix != sys.base_prefix and os.path.realpath(sys.prefix) == os.path.realpath(".venv")))' >/dev/null 2>&1
}
if [ -e .venv ] || [ -L .venv ]; then
  local_venv || fail 'Ambiente .venv non valido o incompatibile. Conservarlo e spostarlo manualmente prima di riprovare.'
else
  BASE_PY=''
  # Finder may have a restricted PATH; inspect standard installation locations
  # without changing PATH or assuming any particular machine/user installation.
  for candidate in /opt/homebrew/bin/python3 /usr/local/bin/python3 /Library/Frameworks/Python.framework/Versions/Current/bin/python3; do
    if compatible_python "$candidate"; then BASE_PY="$candidate"; break; fi
  done
  if [ -z "$BASE_PY" ]; then
    for name in python3 python3.15 python3.14 python3.13 python3.12 python3.11; do
      candidate=$(command -v "$name" || true)
      if [ -n "$candidate" ] && compatible_python "$candidate"; then BASE_PY="$candidate"; break; fi
    done
  fi
  if [ -z "$BASE_PY" ]; then
    echo 'Serve Python 3.11 o successivo. Nessuna installazione automatica.'
    read -r -p 'Percorso assoluto di un interprete Python compatibile (Invio per annullare): ' BASE_PY || fail 'Selezione annullata.'
    case "$BASE_PY" in /*) ;; *) fail 'Nessun percorso assoluto selezionato.' ;; esac
    compatible_python "$BASE_PY" || fail 'Interprete assente o incompatibile (richiesto Python >= 3.11).'
  fi
  printf 'Interprete individuato: %s\n' "$BASE_PY"
  read -r -p 'Creare .venv locale con questo interprete? [s/N] ' agree || exit 0
  case "$agree" in s|S) ;; *) echo 'Creazione annullata.'; exit 0;; esac
  "$BASE_PY" -m venv .venv || fail 'Creazione .venv non riuscita. Eventuali file parziali sono conservati.'
  local_venv || fail 'Ambiente creato non valido. Conservarlo per diagnosi.'
fi
PY=.venv/bin/python
printf 'Ambiente locale: %s\n' "$PY"
# Preserve the baseline runtime import check and approved dependency list.
runtime_ready() { "$PY" -c 'import lxml.etree,shapely,fontTools.ttLib,brotli' >/dev/null 2>&1; }
if ! runtime_ready; then
  echo 'Il setup iniziale installa le dipendenze Python dichiarate. Può richiedere Internet.'
  read -r -p 'Autorizzi pip install nel solo ambiente .venv? [s/N] ' agree || exit 0
  case "$agree" in s|S) "$PY" -m pip install -r requirements.txt || fail 'Installazione dipendenze non riuscita.' ;; *) echo 'Installazione annullata.'; exit 0;; esac
  runtime_ready || fail 'Dipendenze runtime non utilizzabili dopo il setup.'
fi
fonts_ready() { "$PY" -c 'import sys;sys.path.insert(0,"runtime");from integration.study37_export import _legacy_vectorizer;_legacy_vectorizer().checked_inventory()' >/dev/null 2>&1; }
if ! fonts_ready; then
  echo 'Seleziona un archivio ZIP con i font originali verificabili (anche ricostituito da blob storici).'
  archive=$(osascript -e 'POSIX path of (choose file with prompt "Seleziona archivio ZIP dei font verificati")') || fail 'Selezione archivio annullata o non disponibile.'
  [ -n "$archive" ] && [ -f "$archive" ] || fail 'Archivio assente o non valido.'
  "$PY" runtime/restore_local_fonts.py "$archive" || fail 'Ripristino font non riuscito. Nessun aggiramento dei checksum.'
  fonts_ready || fail 'Inventario font non valido dopo il ripristino.'
fi
echo 'Apertura del browser locale. Per fermare: Ctrl+C. Non esporre il server a una rete.'
exec "$PY" -B playground.py --port 0 --open-browser

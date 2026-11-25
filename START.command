#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")"
echo 'Activity / Generative Lab — private local prototype'
if ! command -v python3 >/dev/null || ! python3 -c 'import sys;sys.exit(sys.version_info < (3,11))'; then
  echo 'Serve Python 3.11 o successivo. Nessuna installazione automatica.'
  read -r -p 'Premi Invio per chiudere.'; exit 1
fi
if [ ! -x .venv/bin/python ]; then python3 -m venv .venv; fi
PY=.venv/bin/python
if ! "$PY" -c 'import lxml.etree,shapely,fontTools.ttLib,brotli' >/dev/null 2>&1; then
  echo 'Il setup iniziale installa le dipendenze Python dichiarate. Può richiedere Internet.'
  read -r -p 'Autorizzi pip install nel solo ambiente .venv? [s/N] ' agree
  case "$agree" in s|S) "$PY" -m pip install -r requirements.txt ;; *) exit 0;; esac
fi
if ! "$PY" -c 'import sys;sys.path.insert(0,"runtime");from integration.study37_export import _legacy_vectorizer;_legacy_vectorizer().checked_inventory()' >/dev/null 2>&1; then
  echo 'Seleziona lo ZIP originale PREVIEWS.zip per ripristinare esclusivamente i font con checksum verificato.'
  archive=$(osascript -e 'POSIX path of (choose file with prompt "Seleziona PREVIEWS.zip")') || exit 1
  "$PY" runtime/restore_local_fonts.py "$archive"
fi
echo 'Apertura del browser locale. Per fermare: Ctrl+C. Non esporre il server a una rete.'
exec "$PY" -B playground.py --port 0 --open-browser

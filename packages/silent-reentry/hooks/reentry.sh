#!/bin/bash
# Silent Reentry: the package's service. CoilShift starts it with every start
# of the car and after every update. Bash 3.2 and BusyBox, as on the car.
. "$CSDK_PACKAGE_DIR/lib/reentry.sh"

# ==============================================================================
# >>> HIER DEIN SHELLSKRIPT EINFÜGEN: SILENT_REENTRY_SCRIPT ANFANG >>>
#
# Ersetze die Platzhalterzeile unten durch dein Skript, samt eigener Optionen
# wie `set -eu`. Läuft es in einer Schleife:
#   - pro Durchlauf `csdk_outdated && exit 3`, damit ein Update die neue
#     Version startet;
#   - im Leerlauf mindestens 1 s schlafen;
#   - den Status nur mit `csdk_status ZUSTAND 'Text'` melden, das sendet nur
#     Änderungen;
#   - was das Skript ausgibt, landet im Log des Dienstes auf dem Flash: nur
#     Ereignisse ausgeben, keine Takte.
# Rechte stehen in coilshift.json unter "capabilities", das Aufräumen beim
# Deinstallieren in hooks/remove.sh. Mehr in packages/silent-reentry/README.md
# und AGENTS.md.

csdk_status ok 'No script yet: this first alpha is only the frame.'

# <<< SILENT_REENTRY_SCRIPT ENDE: BIS HIER DEIN SHELLSKRIPT <<<
# ==============================================================================

# Reached only when the script ends by itself: the service then stays off until
# the car starts again. A script that wants a restart exits non-zero.
exit 0

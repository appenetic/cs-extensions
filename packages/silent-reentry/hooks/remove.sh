#!/bin/bash
set -u
# Removal must go through, so every step here is best effort.
. "$CSDK_PACKAGE_DIR/lib/reentry.sh" 2>/dev/null || :

# ==============================================================================
# >>> OPTIONAL: HIER ZURÜCKNEHMEN, WAS DEIN SKRIPT AM AUTO VERÄNDERT HAT:
# >>> SILENT_REENTRY_CLEANUP ANFANG >>>
#
# Jeden Schritt mit `|| :` abschließen, z. B.
#   dbus-send --system … >/dev/null 2>&1 || :

# <<< SILENT_REENTRY_CLEANUP ENDE <<<
# ==============================================================================

audioctl pws-gain 0

exit 0

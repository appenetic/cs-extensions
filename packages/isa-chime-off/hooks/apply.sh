#!/bin/bash
set -u
# The daemon holds the value: it reads it back every 5 s and sets it again when
# the car changed it, as the car does when ISA has to start up again with every
# drive. The hold is in CoilShift's ledger and outlasts a reboot; this hook only
# asserts it at every apply. It ends with 0 whatever happens, so it never holds
# back CoilShift's activation. It reports a status only when the hold failed:
# every status rewrites the daemon's state file on flash.
api() {
    curl -sS --max-time 8 --unix-socket "$CSDK_API_SOCKET" -H "Authorization: Bearer $CSDK_TOKEN" \
        -H 'Content-Type: application/json' -o /dev/null -w '%{http_code}' -X "$1" "http://csdk/v1$2" \
        ${3:+--data-binary "$3"} 2>/dev/null
}
status() { api PUT /status "{\"state\":\"$1\",\"reason\":\"$2\"}" >/dev/null || :; }

code=$(api PUT /dv/GUI_ISASpeedingChimeMuted '{"value":"true","hold":true}')
case "$code" in
2??) ;;
404) status unsupported "This car has no ISA chime setting (GUI_ISASpeedingChimeMuted); nothing changed." ;;
*) status failed "CoilShift did not take the hold on the ISA chime (HTTP ${code:-none}); the chime is as Tesla ships it." ;;
esac
exit 0

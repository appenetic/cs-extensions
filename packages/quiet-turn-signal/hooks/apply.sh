#!/bin/bash
set -eu
api() {
    curl -sS --max-time 5 --unix-socket "$CSDK_API_SOCKET" -H "Authorization: Bearer $CSDK_TOKEN" \
        -H 'Content-Type: application/json' -X "$1" "http://csdk/v1$2" ${3:+--data-binary "$3"}
}

# The service only mutes the tick while it runs and keeps its one setting in
# CSDK_STATE itself. CoilShift starts it, as the service with the id web, with
# nsenter --net=/run/netns/chromium-entertainment. Where /run and /var/run are
# separate tmpfs (firmware 2026.32.7), that namespace exists only under
# /var/run/netns. A ledgered bind gives nsenter that path; every apply asserts
# it again. Nothing is written to the car's flash.
ns=chromium-entertainment
if [ "$(readlink -f /var/run)" != /run ] && [ -e "/var/run/netns/$ns" ]; then
    api PUT "/binds/netns-$ns" "{\"source\":\"/var/run/netns/$ns\",\"target\":\"/run/netns/$ns\"}" >/dev/null 2>&1 || :
fi
exit 0

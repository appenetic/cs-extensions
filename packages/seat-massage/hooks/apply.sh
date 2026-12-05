#!/bin/bash
set -eu
api() {
    curl -sS --max-time 5 --unix-socket "$CSDK_API_SOCKET" -H "Authorization: Bearer $CSDK_TOKEN" \
        -H 'Content-Type: application/json' -X "$1" "http://csdk/v1$2" ${3:+--data-binary "$3"}
}

# CoilShift starts the web service with nsenter --net=/run/netns/<ns>. Where /run
# and /var/run are separate tmpfs (firmware 2026.32.7), the browser namespaces
# exist only under /var/run/netns and the web service cannot start. A ledgered
# bind gives nsenter that path; every apply asserts it again, so an upgrade
# keeps it. Nothing is written to the car's flash.
ns=$(api PUT /web/app '{}' 2>/dev/null | sed -n 's/.*"netns":"\([a-z0-9-]*\)".*/\1/p') || ns=
[ -n "$ns" ] || ns=chromium-entertainment
if [ "$(readlink -f /var/run)" != /run ] && [ -e "/var/run/netns/$ns" ]; then
    api PUT "/binds/netns-$ns" "{\"source\":\"/var/run/netns/$ns\",\"target\":\"/run/netns/$ns\"}" >/dev/null 2>&1 || :
fi
exit 0

#!/bin/bash
# Bash 3.2 and BusyBox. Helpers for the script in hooks/reentry.sh; they use
# only the environment CoilShift gives the service.

# One call to the car API: csdk_api METHOD PATH [JSON]. A ?watch=1 stream
# needs its own curl, without --max-time.
csdk_api() {
    curl --silent --show-error --fail --connect-timeout 2 --max-time 10 \
        --unix-socket "$CSDK_API_SOCKET" \
        -H "Authorization: Bearer $CSDK_TOKEN" -H 'Content-Type: application/json' \
        -X "$1" "http://csdk/v1$2" ${3:+--data-binary "$3"}
}

# The package's status in the CoilShift app: csdk_status STATE REASON. Every
# PUT rewrites the daemon's whole state file, so only a change goes out
# (AGENTS.md rule 1), and one that failed goes out again on the next call.
# REASON is a fixed text without quotes or backslashes.
csdk_status_sent=
csdk_status() {
    [ "$1|$2" = "$csdk_status_sent" ] && return 0
    csdk_api PUT /status "{\"state\":\"$1\",\"reason\":\"$2\"}" >/dev/null 2>&1 || return 0
    csdk_status_sent="$1|$2"
}

# An update installed a new version: CoilShift minted a new token for it while
# this process still runs the old one. A loop calls `csdk_outdated && exit 3`
# once per pass; the failure exit makes CoilShift start the new version.
csdk_outdated() {
    local token=
    read -r token 2>/dev/null < "${CSDK_RUN:-/nonexistent}/token"
    [ -n "$token" ] && [ "$token" != "${CSDK_TOKEN:-}" ]
}

#!/bin/bash
set -eu
# Package storage is noexec. CSDK_RUN is the SDK's executable tmpfs; the rename
# keeps a running copy intact.
case "$(uname -m)" in x86_64) ;; *)
    curl --silent --fail --max-time 3 --unix-socket "$CSDK_API_SOCKET" \
        -H "Authorization: Bearer $CSDK_TOKEN" -H 'Content-Type: application/json' \
        -X PUT http://csdk/v1/status --data-binary \
        '{"state":"unsupported","reason":"This build requires an x86_64 MCU."}' >/dev/null || :
    exit 0 ;;
esac
umask 077
cp "$CSDK_PACKAGE_DIR/bin/quiet-turn-signal-linux-amd64" "$CSDK_RUN/quiet-turn-signal.new"
chmod 700 "$CSDK_RUN/quiet-turn-signal.new"
mv -f "$CSDK_RUN/quiet-turn-signal.new" "$CSDK_RUN/quiet-turn-signal"
export GOMAXPROCS=1 GOMEMLIMIT=16MiB
# The settings page has to be served where the car's browser runs. CoilShift
# enters /run/netns for its own web ports, which fw 2026.32.7 lacks, so the
# hook enters the namespace itself. Without it the tick is still muted; only
# the page is out of the browser's reach.
ns=/var/run/netns/chromium-entertainment
if [ -e "$ns" ] && nsenter=$(command -v nsenter); then
    exec "$nsenter" "--net=$ns" -- "$CSDK_RUN/quiet-turn-signal"
fi
exec "$CSDK_RUN/quiet-turn-signal"

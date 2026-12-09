#!/bin/bash
set -eu
# Even an unexpected error ends the hook well (see finish).
trap 'exit 0' EXIT
. "$CSDK_PACKAGE_DIR/lib/intro.sh"
mkdir -p "$CSDK_RUN"
cp "$R$LIGHTS" "$CSDK_RUN/lights.before" 2>/dev/null || :

# QtCar reads the light animations only when it starts. Whatever went wrong,
# the hook ends well: since CoilShift release 65 a failing hook holds back the
# activation of every patch on the car.
finish() {
    local note=$2
    if [ -f "$CSDK_RUN/lights.before" ] && ! cmp -s "$CSDK_RUN/lights.before" "$R$LIGHTS" && qtcar_running; then
        api POST /restarts '{"target":"ui","parked":true}' >/dev/null || :
        note="$note Das Licht wechselt nach dem nächsten Neustart des Touchscreens."
    fi
    rm -f "$CSDK_RUN/lights.before"
    status "$1" "$note"
    exit 0
}
# Whatever cannot be done leaves the car as it came from the factory.
stock() {
    intro_stock || :
    lights_stock || :
    finish "$@"
}

case "$ANIMATION" in
performance) name='Performance-Animation' ;;
launch) name='Launch-Series-Animation' ;;
*) finish failed 'Unbekanntes Paket.' ;;
esac
set -- $(intro_choice)
intro_foreign && finish failed 'Eine andere Welcome-Animation ist aktiv. Deinstalliere sie zuerst.'
intro_firmware_ok || stock unsupported 'Diese Firmware wählt die Welcome-Animation anders. Nichts geändert.'
[ -f "$R$VIDEOS/$3" ] || stock unsupported 'Diese Firmware hat das Video dafür nicht. Nichts geändert.'
intro_overlay "$1" "$2" || stock unsupported 'CoilShift nimmt das Overlay nicht an; seit Release 65 dürfen Pakete die Intro-Dateien nicht mehr überlagern. Es bleibt bei ab Werk.'
rc=0
lights_overlay "$4" || rc=$?
case "$rc" in
0) finish ok "$name mit Ambientelicht ab dem nächsten Einsteigen." ;;
2)
    lights_stock || :
    finish ok "$name ab dem nächsten Einsteigen. Diese Firmware hat kein passendes Ambientelicht." ;;
*) stock unsupported 'CoilShift nimmt das Overlay nicht an; seit Release 65 dürfen Pakete die Intro-Dateien nicht mehr überlagern. Es bleibt bei ab Werk.' ;;
esac

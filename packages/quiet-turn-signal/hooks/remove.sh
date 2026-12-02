#!/bin/bash
set -eu
# The service unmutes the tick when it stops; this covers one that was killed
# while the tick was muted: the amplifier keeps a mute until told otherwise.
dbus-send --system --type=method_call --dest=com.tesla.AudiodService /AudiodService \
    com.tesla.AudiodService.chime_mute int32:1 int32:0 >/dev/null 2>&1 || :
exit 0

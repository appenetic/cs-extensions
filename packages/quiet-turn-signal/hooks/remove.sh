#!/bin/bash
set -eu
# The service sets the tick back when it stops; this covers one that was
# killed while the tick was quiet: the amplifier keeps a mute and an offset
# until told otherwise.
dbus-send --system --type=method_call --dest=com.tesla.AudiodService /AudiodService \
    com.tesla.AudiodService.chime_mute int32:1 int32:0 >/dev/null 2>&1 || :
dbus-send --system --type=method_call --dest=com.tesla.AudiodService /AudiodService \
    com.tesla.AudiodService.chime_offset int32:1 double:0 >/dev/null 2>&1 || :
exit 0

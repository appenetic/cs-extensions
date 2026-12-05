#!/bin/bash
set -eu
# The ledger takes back the tile, the web port and the namespace bind. A
# service killed inside a stroke left a lumbar request standing, which keeps
# the pump running: release both, as the service does after every stroke.
for name in GUI_frontLeftSeatLumbarSupportRequest GUI_frontLeftSeatLumbarHeightRequest; do
    dbus-send --system --type=method_call --dest=com.tesla.Debug /Debug com.tesla.Debug.set_data_value \
        string:"$name" string:None string: string: >/dev/null 2>&1 || :
done
exit 0

#!/bin/bash
set -u
# Dropping the hold sets back the value the car had before it, so the chime
# sounds again as Tesla ships it. A name the package does not hold answers 204.
curl -sS --max-time 8 --unix-socket "$CSDK_API_SOCKET" -H "Authorization: Bearer $CSDK_TOKEN" \
    -o /dev/null -X DELETE http://csdk/v1/dv/GUI_ISASpeedingChimeMuted >/dev/null 2>&1 || :
exit 0

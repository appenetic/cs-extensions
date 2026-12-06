#!/bin/bash
set -eu
cd "$(dirname "$0")/../services/passenger-vent-off"
export CGO_ENABLED=0 GOOS=linux GOARCH=amd64 GOAMD64=v1
"${GO:-go}" build -trimpath -buildvcs=false -ldflags='-s -w -buildid=' \
    -o ../../packages/passenger-vent-off/bin/passenger-vent-off-linux-amd64 .

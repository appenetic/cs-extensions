#!/bin/bash
set -eu
cd "$(dirname "$0")/../services/wipers-off"
export CGO_ENABLED=0 GOOS=linux GOARCH=amd64 GOAMD64=v1
"${GO:-go}" build -trimpath -buildvcs=false -ldflags='-s -w -buildid=' \
    -o ../../packages/wipers-off/bin/wipers-off-linux-amd64 .

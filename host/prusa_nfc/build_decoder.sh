#!/usr/bin/env bash
set -euo pipefail

cd "$(dirname "$0")/../.."

g++ -std=c++17 -O2 -Wall -Wextra -Wpedantic \
    -fPIC -shared -Isrc \
    src/tag_parser.cpp \
    src/delivery.cpp \
    host/prusa_nfc/tag_parser_bridge.cpp \
    -o host/prusa_nfc/libphoenix_tag_parser.so

echo "OK: Phoenix OpenPrintTag decoder compiled"

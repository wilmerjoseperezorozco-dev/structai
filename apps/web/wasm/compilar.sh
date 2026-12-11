#!/usr/bin/env bash
# Compila wasm/viga.cpp a public/wasm/viga.wasm y guarda el SHA-256 del fuente que lo produjo.
# Requiere clang y wasm-ld (probado con clang 14 de Debian bookworm). En Windows, Control de aplicaciones puede
# bloquear clang.exe; entonces se compila en Docker, desde apps/web:
#   docker run --rm -v "$PWD:/web" -w /web/wasm debian:bookworm-slim bash -c \
#     "apt-get update -qq && apt-get install -y -qq --no-install-recommends clang lld && bash compilar.sh"
set -euo pipefail
cd "$(dirname "$0")"
CLANG="${CLANG:-clang++}"
"$CLANG" --target=wasm32 -O2 -nostdlib -fno-exceptions -fno-rtti -std=c++17 \
  -Wl,--no-entry -Wl,--strip-all -Wl,--export-dynamic \
  -o ../public/wasm/viga.wasm viga.cpp
tr -d "\r" < viga.cpp | sha256sum | cut -d' ' -f1 > ../public/wasm/viga.wasm.fuente.sha256
echo "viga.wasm: $(wc -c < ../public/wasm/viga.wasm) bytes"

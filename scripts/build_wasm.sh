#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REPO_ROOT="$(cd "${SCRIPT_DIR}/.." && pwd)"

WASM_BUILDER_DIR="${REPO_ROOT}/wasm_builder"
OUTPUT_WASM="${REPO_ROOT}/src/atjson_py/atjson.wasm"
TEMP_BUNDLE="${WASM_BUILDER_DIR}/bundle.tmp.js"

echo "==> Ensuring Javy executable is available..."
JAVY_BIN="$(uv run --no-project "${SCRIPT_DIR}/ensure_javy.py" --print-path)"

echo "==> Installing JavaScript dependencies with bun..."
cd "${WASM_BUILDER_DIR}"
bun install

echo "==> Bundling JavaScript entry point with esbuild..."
esbuild "${WASM_BUILDER_DIR}/entry.js" \
    --bundle \
    --format=iife \
    --banner:js="var global = globalThis; var setTimeout = function(fn) { return fn(); }; var clearTimeout = function() {};" \
    --outfile="${TEMP_BUNDLE}"

echo "==> Compiling WebAssembly binary with Javy..."
"${JAVY_BIN}" build "${TEMP_BUNDLE}" -o "${OUTPUT_WASM}"

rm -f "${TEMP_BUNDLE}"

echo "==> Successfully compiled ${OUTPUT_WASM} ($(du -h "${OUTPUT_WASM}" | cut -f1))"

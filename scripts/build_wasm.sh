#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REPO_ROOT="$(cd "${SCRIPT_DIR}/.." && pwd)"

WASM_BUILDER_DIR="${REPO_ROOT}/wasm_builder"
RUST_BRIDGE_DIR="${WASM_BUILDER_DIR}/rust_bridge"
OUTPUT_WASM="${REPO_ROOT}/atjson_py/atjson.wasm"
BUNDLE_JS="${RUST_BRIDGE_DIR}/bundle.js"

# Prepend tools to PATH
if [ -d "${HOME}/.rustup/toolchains/stable-aarch64-apple-darwin/bin" ]; then
    export PATH="${HOME}/.rustup/toolchains/stable-aarch64-apple-darwin/bin:${PATH}"
fi
if [ -d "/opt/homebrew/opt/llvm/bin" ]; then
    export PATH="/opt/homebrew/opt/llvm/bin:${PATH}"
fi
export PATH="${WASM_BUILDER_DIR}/node_modules/.bin:${HOME}/.cargo/bin:${PATH}"

if [ -f "/opt/homebrew/opt/llvm/bin/llvm-ar" ]; then
    export AR_wasm32_unknown_unknown="/opt/homebrew/opt/llvm/bin/llvm-ar"
fi

echo "==> Installing JavaScript dependencies with bun..."
cd "${WASM_BUILDER_DIR}"
bun install

echo "==> Bundling JavaScript entry point with esbuild..."
esbuild "${WASM_BUILDER_DIR}/entry.js" \
    --bundle \
    --format=iife \
    --banner:js="var global = globalThis; var setTimeout = function(fn) { return fn(); }; var clearTimeout = function() {};" \
    --outfile="${BUNDLE_JS}"

echo "==> Compiling WebAssembly module with cargo..."
cd "${RUST_BRIDGE_DIR}"
cargo build --target wasm32-unknown-unknown --release

RAW_WASM="${RUST_BRIDGE_DIR}/target/wasm32-unknown-unknown/release/rust_bridge.wasm"

echo "==> Optimizing WebAssembly binary with wasm-opt..."
if command -v wasm-opt > /dev/null 2>&1; then
    wasm-opt -O3 "${RAW_WASM}" -o "${OUTPUT_WASM}"
elif [ -x "${WASM_BUILDER_DIR}/node_modules/.bin/wasm-opt" ]; then
    "${WASM_BUILDER_DIR}/node_modules/.bin/wasm-opt" -O3 "${RAW_WASM}" -o "${OUTPUT_WASM}"
else
    echo "Warning: wasm-opt not found, copying unoptimized WASM binary."
    cp "${RAW_WASM}" "${OUTPUT_WASM}"
fi

echo "==> Successfully compiled ${OUTPUT_WASM} ($(du -h "${OUTPUT_WASM}" | cut -f1))"

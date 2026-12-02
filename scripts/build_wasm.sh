#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REPO_ROOT="$(cd "${SCRIPT_DIR}/.." && pwd)"
WASM_BUILDER_DIR="${REPO_ROOT}/wasm_builder"
OUTPUT_WASM="${REPO_ROOT}/atjson_py/atjson.wasm"

# shellcheck source=scripts/_docker_builder.sh
source "${SCRIPT_DIR}/_docker_builder.sh"
ensure_builder_image

TMP_OUT="$(mktemp -d)"
trap 'rm -rf "${TMP_OUT}"' EXIT

docker run --rm \
    -v "${REPO_ROOT}:/work:ro" \
    -v "${TMP_OUT}:/out" \
    -v "${CARGO_REGISTRY_VOL}:/usr/local/cargo/registry" \
    -v "${CARGO_GIT_VOL}:/usr/local/cargo/git" \
    -v "${CARGO_TARGET_VOL}:/cargo-target" \
    -e CARGO_TARGET_DIR=/cargo-target \
    -e ATJSON_BUNDLE_JS=/tmp/bundle.js \
    "${BUILDER_IMAGE}" \
    bash -euo pipefail -c '
        echo "==> Bundling JavaScript entry point with esbuild..."
        esbuild /work/wasm_builder/entry.js \
            --bundle \
            --minify \
            --format=iife \
            --banner:js="var global = globalThis; var setTimeout = function(fn) { return fn(); }; var clearTimeout = function() {};" \
            --outfile=/tmp/bundle.js

        echo "==> Compiling WebAssembly module with cargo..."
        cargo build \
            --manifest-path /work/wasm_builder/rust_bridge/Cargo.toml \
            --target wasm32-unknown-unknown \
            --release

        echo "==> Optimizing WebAssembly binary with wasm-opt..."
        bun /opt/wasm_deps/node_modules/.bin/wasm-opt \
            -O3 \
            --enable-bulk-memory \
            --enable-nontrapping-float-to-int \
            /cargo-target/wasm32-unknown-unknown/release/rust_bridge.wasm \
            -o /out/atjson.wasm
        chmod 644 /out/atjson.wasm
    '

cp "${TMP_OUT}/atjson.wasm" "${OUTPUT_WASM}"
echo "==> Successfully compiled ${OUTPUT_WASM} ($(du -h "${OUTPUT_WASM}" | cut -f1))"

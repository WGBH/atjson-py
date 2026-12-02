#!/usr/bin/env bash
set -euo pipefail

if [ "$#" -ne 1 ]; then
    echo "Usage: $0 {fmt|clippy}" >&2
    exit 1
fi

MODE="$1"
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REPO_ROOT="$(cd "${SCRIPT_DIR}/.." && pwd)"
WASM_BUILDER_DIR="${REPO_ROOT}/wasm_builder"

# shellcheck source=scripts/_docker_builder.sh
source "${SCRIPT_DIR}/_docker_builder.sh"

case "${MODE}" in
fmt)
    ensure_builder_image
    docker run --rm \
        -u "$(id -u):$(id -g)" \
        -e HOME=/tmp \
        -v "${REPO_ROOT}:/work" \
        "${BUILDER_IMAGE}" \
        cargo fmt --manifest-path /work/wasm_builder/rust_bridge/Cargo.toml --
    ;;
clippy)
    ensure_builder_image
    docker run --rm \
        -v "${REPO_ROOT}:/work:ro" \
        -v "${CARGO_REGISTRY_VOL}:/usr/local/cargo/registry" \
        -v "${CARGO_GIT_VOL}:/usr/local/cargo/git" \
        -v "${CARGO_TARGET_VOL}:/cargo-target" \
        -e CARGO_TARGET_DIR=/cargo-target \
        -e ATJSON_BUNDLE_JS=/dev/null \
        "${BUILDER_IMAGE}" \
        cargo clippy \
        --manifest-path /work/wasm_builder/rust_bridge/Cargo.toml \
        --target wasm32-unknown-unknown \
        -- -D warnings
    ;;
*)
    echo "Usage: $0 {fmt|clippy}" >&2
    exit 1
    ;;
esac

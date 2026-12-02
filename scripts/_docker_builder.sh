#!/usr/bin/env bash

CARGO_REGISTRY_VOL="atjson-py-cargo-registry"
CARGO_GIT_VOL="atjson-py-cargo-git"
CARGO_TARGET_VOL="atjson-py-cargo-target"

_hash_builder_inputs() {
    local dir="$1"
    if command -v sha256sum > /dev/null 2>&1; then
        cat "${dir}/Dockerfile" "${dir}/package.json" "${dir}/bun.lock" | sha256sum | cut -c1-12
    elif command -v shasum > /dev/null 2>&1; then
        cat "${dir}/Dockerfile" "${dir}/package.json" "${dir}/bun.lock" | shasum -a 256 | cut -c1-12
    else
        echo "Error: neither 'sha256sum' nor 'shasum' was found." >&2
        exit 1
    fi
}

ensure_builder_image() {
    local builder_dir="${WASM_BUILDER_DIR:-$(cd "$(dirname "${BASH_SOURCE[0]}")/../wasm_builder" && pwd)}"

    if ! command -v docker > /dev/null 2>&1; then
        echo "Error: 'docker' is required to build and lint the WASM/Rust components." >&2
        exit 1
    fi

    if ! docker info > /dev/null 2>&1; then
        echo "Error: Docker daemon is not running or not accessible." >&2
        exit 1
    fi

    local image_tag
    image_tag="$(_hash_builder_inputs "${builder_dir}")"
    BUILDER_IMAGE="atjson-py-wasm-builder:${image_tag}"

    if ! docker image inspect "${BUILDER_IMAGE}" > /dev/null 2>&1; then
        echo "==> Building Docker WASM builder image (${BUILDER_IMAGE})..."
        docker build -t "${BUILDER_IMAGE}" "${builder_dir}"
    fi
}

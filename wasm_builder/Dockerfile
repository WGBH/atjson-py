FROM oven/bun:1-slim AS bun

FROM rust:1-slim

RUN apt-get update \
    && apt-get install -y --no-install-recommends clang llvm \
    && rm -rf /var/lib/apt/lists/*

COPY --from=bun /usr/local/bin/bun /usr/local/bin/bun

RUN rustup target add wasm32-unknown-unknown \
    && rustup component add rustfmt clippy

WORKDIR /opt/wasm_deps
COPY package.json bun.lock ./
RUN bun install --frozen-lockfile

ENV CC_wasm32_unknown_unknown=clang
ENV AR_wasm32_unknown_unknown=llvm-ar
ENV NODE_PATH=/opt/wasm_deps/node_modules
ENV PATH="/opt/wasm_deps/node_modules/.bin:${PATH}"

WORKDIR /work

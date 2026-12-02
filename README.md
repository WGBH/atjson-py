# atjson-py

A Python library for converting HTML into [ATJSON](https://atjson.condenast.io/) (an annotated content format) using an embedded WebAssembly runtime.

## Features

- **In-Process Execution**: Runs `@atjson` entirely in-process using `wasmtime`—no Node.js daemon, sidecar, or external process spawning needed in production.
- **Spec Compliant**: Bundles official `@atjson/source-html` and `@atjson/offset-annotations` inside a pure `wasm32-unknown-unknown` Rust + QuickJS (`rquickjs`) module for 100% fidelity (including entity decoding and UTF-16 offset handling).
- **Fast & Bounded**: ~1 ms typical warm conversion latency with lazy module compilation, thread-local WASM instances, and bounded QuickJS (64 MiB) and WASM linear memory (128 MiB) limits.
- **Type-Safe**: Validates inputs (`@validate_call`) and outputs directly with Pydantic (`ATJSON`, `Annotation`, and `OptionalATJSON`), with PEP 561 `py.typed` support.

## Installation

Requires Python 3.12+.

Using `uv`:

```bash
uv add atjson-py
```

Or using `pip`:

```bash
pip install atjson-py
```

## Usage

```python
from pydantic import BaseModel

from atjson_py import ATJSON, OptionalATJSON, html_to_atjson

html = "<p>hello <em>world</em></p>"
doc = html_to_atjson(html)

print(doc.content)
# Output: 'hello world'

print(doc.contentType)
# Output: 'application/vnd.atjson+offset'

print(doc.annotations)
# Output:
# [
#   {"type": "-offset-paragraph", "start": 0, "end": 11, "attributes": {}},
#   {"type": "-offset-italic", "start": 6, "end": 11, "attributes": {}}
# ]


class ArticleResponse(BaseModel):
    body: ATJSON
    summary: OptionalATJSON = None


# Empty/whitespace-only ATJSON is falsy and coerced to None by OptionalATJSON
resp = ArticleResponse(body=doc, summary=html_to_atjson(""))
print(resp.model_dump(exclude_none=True))
# Output omits 'summary'
```

> **Note:**
> - Empty or whitespace-only HTML returns an empty `ATJSON()` (`content=""`, `annotations=[]`) whose `bool(doc)` is `False` (`ATJSON.__bool__` checks whether `content` or `annotations` is non-empty). `OptionalATJSON` (`ATJSON | None`) uses a Pydantic validator to coerce falsy `ATJSON` values to `None`.
> - Per the ATJSON specification, annotation `start` and `end` offsets are measured in **UTF-16 code units** rather than Python Unicode code points. Characters outside the Basic Multilingual Plane (such as emojis) count as 2 units in JavaScript/ATJSON offsets.

## Running Tests

Run the test suite using Python's built-in `unittest` runner:

```bash
uv run python -m unittest discover tests
```

Run with branch coverage:

```bash
uv run coverage run && uv run coverage report
```

Or across all supported Python versions (3.12, 3.13, 3.14, 3.15) with `tox`:

```bash
uv run tox
```

## Development & Rebuilding WASM

`atjson_py/atjson.wasm` is gitignored in source checkouts and pre-bundled in published wheels and source distributions (end users installing from PyPI do not need Docker).

### Prerequisites

- [Docker](https://www.docker.com/) — `wasm_builder/Dockerfile` provides a reproducible cross-platform build and lint environment (Bun, `esbuild`, `wasm-opt`, Rust `wasm32-unknown-unknown`, `rustfmt`, `clippy`, and LLVM), using cached Docker layers and Cargo volumes for fast repeat runs.

### Building

Compile `atjson_py/atjson.wasm` in place inside Docker (bundles `wasm_builder/entry.js`, compiles `wasm_builder/rust_bridge`, and optimizes with `wasm-opt`). Run this on a fresh checkout before running tests, or when iterating on the JS/Rust bridge:

```bash
./scripts/build_wasm.sh
```

Build the Python source distribution and wheel into `dist/` (runs `scripts/build_wasm.sh` automatically via `hatch_build.py`; set `FORCE_BUILD_WASM=1` if you want `uv build --wheel` to force a WASM rebuild when `atjson_py/atjson.wasm` already exists):

```bash
uv build
```

### Linting & Formatting

Run all configured formatting and lint checks (`isort`, `ruff`, `biome`, `shfmt`, `yamlfmt`, `pyproject-fmt`, `cargo-fmt`, `cargo-clippy`) via `prek` (requires Docker for the Rust hooks):

```bash
uv run prek run --all-files
```

## License

MIT License — see the `LICENSE` file for details.

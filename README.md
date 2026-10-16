# atjson-py

A Python library for converting HTML into [ATJSON](https://atjson.condenast.io/) (an annotated content format) using an embedded WebAssembly runtime.

## Features

- **In-Process Execution**: Runs `@atjson` entirely in-process using `wasmtime`—no Node.js daemon, sidecar, or external process spawning needed in production.
- **Spec Compliant**: Uses official `@atjson/source-html` and `@atjson/offset-annotations` compiled with Shopify's [Javy](https://github.com/Shopify/javy) for 100% fidelity (including entity decoding and UTF-16 offset handling).
- **Fast**: Sub-10ms typical conversion latency with bounded memory.
- **Type-Safe**: Validates output directly into Pydantic models.

## Installation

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
from atjson_py import html_to_atjson

html = "<p>hello <em>world</em></p>"
doc = html_to_atjson(html)

if doc:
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
```

## Running Tests

Run the test suite using Python's built-in `unittest` runner:

Using `uv`:

```bash
uv run python -m unittest discover tests
```

Or across all supported Python versions (3.12, 3.13, 3.14, 3.15) with `tox`:

```bash
uv run tox
```


## Development & Rebuilding WASM

The pre-compiled WebAssembly binary is packaged at `src/atjson_py/atjson.wasm`. Rebuilding is only necessary when updating `@atjson` dependencies or modifying the conversion logic.

### Prerequisites

- [Bun](https://bun.sh/)
- [esbuild](https://esbuild.github.io/)
- [Javy](https://github.com/bytecodealliance/javy) (automatically downloaded to `./bin/javy` by the build script if not installed)

### Build Command

```bash
./scripts/build_wasm.sh
```

Or from within `wasm_builder/`:

```bash
cd wasm_builder
bun run build
```

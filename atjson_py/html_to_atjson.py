import json
import threading
from pathlib import Path
from typing import Literal

from pydantic import BaseModel
from wasmtime import (
    Engine,
    Instance,
    Module,
    Store,
)

WASM_PATH = Path(__file__).parent / "atjson.wasm"

# Pre-compile and cache engine and module at import time
_engine = Engine()
_module = Module.from_file(_engine, str(WASM_PATH))
_tls = threading.local()


class ATJSON(BaseModel):
    content: str
    annotations: list[dict] = []
    contentType: Literal["application/vnd.atjson+offset"] = (
        "application/vnd.atjson+offset"
    )


def _get_wasm_context():
    if not hasattr(_tls, "instance"):
        store = Store(_engine)
        instance = Instance(store, _module, [])
        exports = instance.exports(store)
        _tls.store = store
        _tls.instance = instance
        _tls.alloc = exports["alloc"]
        _tls.dealloc = exports["dealloc"]
        _tls.html_to_atjson = exports["html_to_atjson"]
        _tls.memory = exports["memory"]
    return (
        _tls.store,
        _tls.alloc,
        _tls.dealloc,
        _tls.html_to_atjson,
        _tls.memory,
    )


def _reset_wasm_context():
    if hasattr(_tls, "instance"):
        del _tls.instance
        del _tls.store
        del _tls.alloc
        del _tls.dealloc
        del _tls.html_to_atjson
        del _tls.memory


def html_to_atjson(html: str) -> ATJSON | None:
    if not html:
        return None

    store, alloc, dealloc, html_to_atjson_fn, memory = _get_wasm_context()

    html_bytes = html.encode("utf-8")
    in_len = len(html_bytes)
    in_ptr = alloc(store, in_len)
    if not in_ptr:
        raise RuntimeError("Failed to allocate input buffer in WASM memory")

    try:
        memory.write(store, html_bytes, in_ptr)
        res = html_to_atjson_fn(store, in_ptr, in_len)
        res_u64 = res & 0xFFFFFFFFFFFFFFFF
        out_ptr = (res_u64 >> 32) & 0xFFFFFFFF
        out_len = res_u64 & 0xFFFFFFFF

        try:
            out_bytes = bytes(memory.read(store, out_ptr, out_ptr + out_len))
        finally:
            dealloc(store, out_ptr, out_len)

        data = json.loads(out_bytes.decode("utf-8"))
        if "error" in data:
            raise RuntimeError(f"ATJSON conversion failed: {data['error']}")

        return ATJSON.model_validate(data)
    except Exception:
        _reset_wasm_context()
        raise
    finally:
        dealloc(store, in_ptr, in_len)

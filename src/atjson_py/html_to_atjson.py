import json
import os
import tempfile
from pathlib import Path
from typing import Literal

from pydantic import BaseModel
from wasmtime import (
    Engine,
    Linker,
    Module,
    Store,
    WasiConfig,
)

WASM_PATH = Path(__file__).parent / "atjson.wasm"

# Pre-compile and cache engine, linker, and module at import time
_engine = Engine()
_linker = Linker(_engine)
_linker.define_wasi()
_module = Module.from_file(_engine, str(WASM_PATH))


class ATJSON(BaseModel):
    content: str
    annotations: list[dict] = []
    contentType: Literal["application/vnd.atjson+offset"] = (
        "application/vnd.atjson+offset"
    )


def html_to_atjson(html: str) -> ATJSON | None:
    if not html:
        return None

    with tempfile.NamedTemporaryFile("w+", encoding="utf-8", delete=False) as stdin_f:
        stdin_path = stdin_f.name
        stdin_f.write(html)
        stdin_f.flush()

    try:
        store = Store(_engine)
        stdout_chunks: list[bytes] = []
        stderr_chunks: list[bytes] = []

        wasi = WasiConfig()
        wasi.stdin_file = stdin_path
        wasi.stdout_custom = stdout_chunks.append
        wasi.stderr_custom = stderr_chunks.append
        store.set_wasi(wasi)

        instance = _linker.instantiate(store, _module)
        start = instance.exports(store)["_start"]
        start(store)

        output_str = b"".join(stdout_chunks).decode("utf-8")
        if not output_str:
            stderr_str = b"".join(stderr_chunks).decode("utf-8", errors="replace")
            raise RuntimeError(
                f"WASM execution produced no output. Stderr: {stderr_str}"
            )

        data = json.loads(output_str)
        if "error" in data:
            raise RuntimeError(f"ATJSON conversion failed: {data['error']}")

        return ATJSON.model_validate(data)
    finally:
        try:
            os.remove(stdin_path)
        except OSError:
            pass

import json
import threading
from pathlib import Path
from typing import (
    Annotated,
    Any,
    Literal,
    NamedTuple,
    TypedDict,
)

from pydantic import (
    AfterValidator,
    BaseModel,
    Field,
    validate_call,
)
from wasmtime import (
    Engine,
    Instance,
    Memory,
    Module,
    Store,
)

WASM_PATH = Path(__file__).parent / "atjson.wasm"
MAX_WASM_MEMORY_BYTES = 128 * 1024 * 1024

_init_lock = threading.Lock()
_engine: Engine | None = None
_module: Module | None = None
_tls = threading.local()


class Annotation(TypedDict):
    type: str
    start: int
    end: int
    attributes: dict[str, Any]


class ATJSON(BaseModel):
    content: str = ""
    annotations: list[Annotation] = Field(default_factory=list)
    contentType: Literal["application/vnd.atjson+offset"] = (
        "application/vnd.atjson+offset"
    )

    def __bool__(self) -> bool:
        return bool(self.content) or bool(self.annotations)


def _coerce_falsy_atjson(value: ATJSON | None) -> ATJSON | None:
    return value if value else None


OptionalATJSON = Annotated[ATJSON | None, AfterValidator(_coerce_falsy_atjson)]


class _WasmContext(NamedTuple):
    store: Store
    instance: Instance
    alloc: Any
    dealloc: Any
    html_to_atjson: Any
    memory: Memory


def _get_engine_and_module() -> tuple[Engine, Module]:
    global _engine, _module
    if _engine is None or _module is None:
        with _init_lock:
            if _engine is None:
                _engine = Engine()
            if _module is None:
                _module = Module.from_file(_engine, str(WASM_PATH))
    return _engine, _module


def _get_wasm_context() -> _WasmContext:
    ctx: _WasmContext | None = getattr(_tls, "ctx", None)
    if ctx is None:
        engine, module = _get_engine_and_module()
        store = Store(engine)
        store.set_limits(memory_size=MAX_WASM_MEMORY_BYTES)
        instance = Instance(store, module, [])
        exports = instance.exports(store)
        ctx = _WasmContext(
            store=store,
            instance=instance,
            alloc=exports["alloc"],
            dealloc=exports["dealloc"],
            html_to_atjson=exports["html_to_atjson"],
            memory=exports["memory"],  # type: ignore[arg-type]
        )
        _tls.ctx = ctx
    return ctx


def _reset_wasm_context() -> None:
    if hasattr(_tls, "ctx"):
        del _tls.ctx


@validate_call
def html_to_atjson(html: str) -> ATJSON:
    if not html or not html.strip():
        return ATJSON()

    ctx = _get_wasm_context()
    html_bytes = html.encode("utf-8")
    in_len = len(html_bytes)

    try:
        in_ptr = ctx.alloc(ctx.store, in_len)
        if not in_ptr:
            raise RuntimeError("Failed to allocate input buffer in WASM memory")

        ctx.memory.write(ctx.store, html_bytes, in_ptr)
        res = ctx.html_to_atjson(ctx.store, in_ptr, in_len)
        ctx.dealloc(ctx.store, in_ptr, in_len)

        res_u64 = res & 0xFFFFFFFFFFFFFFFF
        out_ptr = (res_u64 >> 32) & 0xFFFFFFFF
        out_len = res_u64 & 0xFFFFFFFF

        out_bytes = bytes(ctx.memory.read(ctx.store, out_ptr, out_ptr + out_len))
        ctx.dealloc(ctx.store, out_ptr, out_len)
    except Exception:
        _reset_wasm_context()
        raise

    data = json.loads(out_bytes.decode("utf-8"))
    if "error" in data:
        raise RuntimeError(f"ATJSON conversion failed: {data['error']}")

    return ATJSON.model_validate(data)

use rquickjs::{Context, Function, Runtime, String as JsString};
use std::alloc::{alloc as sys_alloc, dealloc as sys_dealloc, Layout};
use std::cell::RefCell;

// Stubbed for wasm32-unknown-unknown since HTML parsing does not need a WASI clock.
#[no_mangle]
pub extern "C" fn __rquickjs_host_now_us() -> f64 {
    0.0
}

const JS_BUNDLE: &str = include_str!(env!("ATJSON_BUNDLE_JS"));

struct JsState {
    _runtime: Runtime,
    context: Context,
}

thread_local! {
    static STATE: RefCell<Option<JsState>> = const { RefCell::new(None) };
}

fn with_js<F, R>(f: F) -> R
where
    F: FnOnce(&Context) -> R,
{
    STATE.with(|cell| {
        let mut borrow = cell.borrow_mut();
        if borrow.is_none() {
            let runtime = Runtime::new().expect("failed to create QuickJS runtime");
            runtime.set_max_stack_size(512 * 1024);
            runtime.set_memory_limit(64 * 1024 * 1024);
            let context = Context::full(&runtime).expect("failed to create QuickJS context");
            context.with(|ctx| {
                ctx.eval::<(), _>(JS_BUNDLE)
                    .expect("failed to evaluate atjson bundle");
            });
            *borrow = Some(JsState {
                _runtime: runtime,
                context,
            });
        }
        f(&borrow.as_ref().unwrap().context)
    })
}

#[no_mangle]
pub extern "C" fn alloc(size: usize) -> *mut u8 {
    if size == 0 {
        return std::ptr::null_mut();
    }
    let layout = match Layout::from_size_align(size, 1) {
        Ok(l) => l,
        Err(_) => return std::ptr::null_mut(),
    };
    unsafe { sys_alloc(layout) }
}

/// # Safety
///
/// `ptr` must be null or a pointer previously returned by [`alloc`] (or [`pack_result`])
/// with the exact byte length `size` and 1-byte alignment, and must not be freed more than once.
#[no_mangle]
pub unsafe extern "C" fn dealloc(ptr: *mut u8, size: usize) {
    if ptr.is_null() || size == 0 {
        return;
    }
    if let Ok(layout) = Layout::from_size_align(size, 1) {
        sys_dealloc(ptr, layout);
    }
}

fn pack_result(output: Vec<u8>) -> u64 {
    let boxed: Box<[u8]> = output.into_boxed_slice();
    let len = boxed.len();
    let ptr = Box::into_raw(boxed) as *mut u8;
    ((ptr as u64) << 32) | (len as u64)
}

fn make_error_json(err_msg: &str) -> u64 {
    let json = format!(r#"{{"error":{}}}"#, serde_json_escape(err_msg));
    pack_result(json.into_bytes())
}

fn serde_json_escape(s: &str) -> String {
    // Simple JSON string encoding
    let mut out = String::with_capacity(s.len() + 2);
    out.push('"');
    for c in s.chars() {
        match c {
            '"' => out.push_str("\\\""),
            '\\' => out.push_str("\\\\"),
            '\n' => out.push_str("\\n"),
            '\r' => out.push_str("\\r"),
            '\t' => out.push_str("\\t"),
            c if (c as u32) < 0x20 => {
                out.push_str(&format!("\\u{:04x}", c as u32));
            }
            c => out.push(c),
        }
    }
    out.push('"');
    out
}

/// # Safety
///
/// `ptr` must be null or valid for reads of `len` bytes of UTF-8 HTML data.
#[no_mangle]
pub unsafe extern "C" fn html_to_atjson(ptr: *const u8, len: usize) -> u64 {
    if ptr.is_null() {
        return make_error_json("null pointer passed to html_to_atjson");
    }

    let html_slice = unsafe { std::slice::from_raw_parts(ptr, len) };
    let html_str = match std::str::from_utf8(html_slice) {
        Ok(s) => s,
        Err(e) => return make_error_json(&format!("Invalid UTF-8 input: {e}")),
    };

    let result_json = with_js(|context| {
        context.with(|ctx| {
            let global = ctx.globals();
            let func: Function = match global.get("htmlToAtjson") {
                Ok(f) => f,
                Err(e) => return Err(format!("Could not find htmlToAtjson function: {e}")),
            };
            let js_res: JsString = match func.call((html_str,)) {
                Ok(res) => res,
                Err(e) => return Err(format!("JavaScript execution error: {e}")),
            };
            match js_res.to_string() {
                Ok(s) => Ok(s),
                Err(e) => Err(format!("Failed to convert JS result to string: {e}")),
            }
        })
    });

    match result_json {
        Ok(json_str) => pack_result(json_str.into_bytes()),
        Err(err_msg) => make_error_json(&err_msg),
    }
}

use std::path::PathBuf;

fn main() {
    println!("cargo:rerun-if-env-changed=ATJSON_BUNDLE_JS");
    let bundle_path = std::env::var("ATJSON_BUNDLE_JS").unwrap_or_else(|_| {
        let manifest_dir = PathBuf::from(std::env::var("CARGO_MANIFEST_DIR").unwrap());
        manifest_dir
            .join("bundle.js")
            .to_string_lossy()
            .into_owned()
    });
    println!("cargo:rerun-if-changed={bundle_path}");
    println!("cargo:rustc-env=ATJSON_BUNDLE_JS={bundle_path}");
}

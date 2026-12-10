//! An operation the converter normalized (`tests/normalized_operation/`, cloudflare's
//! `x-fern-sdk-method-name`): its `x-ferrule-normalized` note does not stop generation.

use std::fs;
use std::path::PathBuf;

use ferrule_python_plugin::plugin::code_files;

#[test]
fn a_normalized_operation_generates() {
    let path = PathBuf::from(env!("CARGO_MANIFEST_DIR")).join("tests/normalized_operation/annotated.json");
    let forge: forge::Forge = serde_json::from_slice(&fs::read(path).expect("fixture")).expect("a document");
    let files = code_files(&forge, None).expect("generates");
    assert!(
        files.iter().any(|(p, _)| p == "src/fx/resources/zones.py"),
        "{:?}",
        files.iter().map(|(p, _)| p).collect::<Vec<_>>()
    );
}

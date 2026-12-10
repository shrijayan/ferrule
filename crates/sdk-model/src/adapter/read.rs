//! Annotated spec -> [`Forge`], leaving out the operations the converter did not bind.
//!
//! Forge makes a method of every operation with an `x-forge-method-name` or, since `cloudflare-forge`
//! 0.4, an `operationId`. The converter writes `x-forge-method-name` (or `x-forge-aliases`) only on
//! the operations a stainless.yml method binds; the rest are outside the SDK, as in Stainless, and
//! carry no `x-ferrule-*` to read. They get `x-forge-skip` here, so Forge leaves them out as it did
//! before it read `operationId`.

use forge::Forge;
use serde_json::Value;

/// The keys of a Path Item that are operations.
const HTTP_METHODS: [&str; 8] = ["get", "put", "post", "delete", "options", "head", "patch", "trace"];

/// Reads an annotated spec (JSON) into Forge, without the operations the converter did not bind.
///
/// # Errors
///
/// The bytes are not JSON, or not a document Forge reads.
pub fn read_forge(json: &[u8]) -> Result<Forge, serde_json::Error> {
    let mut doc: Value = serde_json::from_slice(json)?;
    skip_unbound_operations(&mut doc);
    serde_json::from_value(doc)
}

/// Marks `x-forge-skip` on every operation with neither an `x-forge-method-name` (other than the
/// empty string, which names nothing) nor `x-forge-aliases`.
fn skip_unbound_operations(doc: &mut Value) {
    let Some(Value::Object(paths)) = doc.get_mut("paths") else {
        return;
    };
    for item in paths.values_mut() {
        let Value::Object(item) = item else {
            continue;
        };
        for (key, op) in item.iter_mut() {
            let Value::Object(op) = op else {
                continue;
            };
            if !HTTP_METHODS.contains(&key.as_str()) {
                continue;
            }
            let named = op.get("x-forge-method-name").is_some_and(|n| n.as_str() != Some(""));
            if !named && !op.contains_key("x-forge-aliases") {
                op.insert("x-forge-skip".to_owned(), Value::Bool(true));
            }
        }
    }
}

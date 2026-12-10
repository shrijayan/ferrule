//! A resource named `client` (`tests/client_resource/`, opencode-python-sdk `mcp.client`): the
//! sync API tests must not assign the result to `client`, their fixture parameter.

use std::fs;
use std::path::PathBuf;

use ferrule_python_plugin::emit::files::api_tests::emit_api_tests;
use ferrule_python_plugin::emit::files_input::{placeholder_meta, to_project_files_input};
use ferrule_python_plugin::plugin::to_model;

#[test]
fn the_result_of_a_client_resource_does_not_shadow_the_fixture() {
    let path = PathBuf::from(env!("CARGO_MANIFEST_DIR")).join("tests/client_resource/annotated.json");
    let forge: forge::Forge = serde_json::from_slice(&fs::read(path).expect("fixture")).expect("a document");
    let client = to_model(&forge).expect("converts").expect("has operations");
    let input = to_project_files_input(&client, &placeholder_meta()).expect("project files");
    let tests = emit_api_tests(&input);
    let module = tests
        .iter()
        .find(|(p, _)| p == "tests/api_resources/mcp/test_client.py")
        .map(|(_, t)| t.as_str())
        .expect("a test module");
    assert!(!module.contains("client = client."), "{module}");
    assert!(!module.contains("client = response.parse()"), "{module}");
    assert!(
        module.contains("        client_ = client.mcp.client.token()\n"),
        "{module}"
    );
    assert!(module.contains("        client_ = response.parse()\n"), "{module}");
    assert!(
        module.contains("        client = await async_client.mcp.client.token()\n"),
        "{module}"
    );
}

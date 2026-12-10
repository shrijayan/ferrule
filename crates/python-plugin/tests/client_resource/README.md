# client_resource

A resource named `client` (opencode-python-sdk `mcp.client`): its sync API tests name the
result `client_`, because `client` is the test's fixture parameter; the async tests keep
`client`, because their fixture is `async_client`.
`annotated.json` is `ferrule-gen convert openapi.yml stainless.yml -o annotated.json`.

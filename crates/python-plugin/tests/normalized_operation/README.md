# normalized_operation

An operation whose `x-fern-sdk-group-name` and `x-fern-sdk-method-name` the converter rewrites to
their `x-forge-*` names (cloudflare's spec does this on every operation). The rewrite leaves an
`x-ferrule-normalized` note on the operation, which the plugin must accept.
`annotated.json` is `ferrule-gen convert openapi.yml stainless.yml -o annotated.json`.

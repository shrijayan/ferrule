# Copyright 2026 Ferrule contributors
# SPDX-License-Identifier: Apache-2.0
"""Offline tests for the oracle manifest and helpers."""

from __future__ import annotations

import dataclasses
import json
from typing import TYPE_CHECKING, cast

import pytest

from oracles import fetch

if TYPE_CHECKING:
    from pathlib import Path

GOOD_SHA = "a" * 40
STATS = {
    "configured_endpoints": 3,
    "openapi_spec_url": "https://example.invalid/spec.yml",
    "openapi_spec_hash": "b" * 32,
    "config_hash": "c" * 32,
}


def entry(**overrides: object) -> dict[str, object]:
    base: dict[str, object] = {
        "name": "demo-python",
        "group": "demo",
        "kind": "sdk",
        "repo": "acme/demo-python",
        "url": "https://github.com/acme/demo-python.git",
        "sha": GOOD_SHA,
        "commit_date": "2026-01-01T00:00:00Z",
        "pairs_with": None,
        "stats": dict(STATS),
        "verify_md5": {},
    }
    base.update(overrides)
    return base


def doc(*entries: dict[str, object]) -> str:
    return "# comment\n# more\n" + json.dumps({"version": 1, "oracles": list(entries)})


def test_real_manifest_is_valid() -> None:
    oracles = fetch.parse_manifest(fetch.MANIFEST.read_text(encoding="utf-8"))
    names = {o.name for o in oracles}
    assert {
        "onebusaway-config",
        "onebusaway-python",
        "groq-python",
        "lithic-python",
        "perplexity-py",
        "opencode-sdk-python",
    } <= names
    assert [o.name for o in fetch.select(oracles, ["onebusaway"])] == [
        "onebusaway-config",
        "onebusaway-python",
    ]


def test_parses_minimal_entry() -> None:
    (oracle,) = fetch.parse_manifest(doc(entry()))
    assert oracle.sha == GOOD_SHA
    assert oracle.stats is not None
    assert oracle.stats["configured_endpoints"] == "3"


@pytest.mark.parametrize(
    "overrides",
    [
        {"sha": "abc123"},
        {"name": "Bad_Name"},
        {"url": "https://evil.invalid/acme/demo-python.git"},
        {"kind": "binary"},
        {"stats": None},
        {"stats": {**STATS, "config_hash": "nope"}},
        {"stats": {**STATS, "configured_endpoints": 0}},
        {"verify_md5": {"../x": "d" * 32}},
        {"pairs_with": "missing"},
    ],
)
def test_rejects_bad_entries(overrides: dict[str, object]) -> None:
    with pytest.raises(fetch.ManifestError):
        fetch.parse_manifest(doc(entry(**overrides)))


def test_rejects_duplicates_and_bad_root() -> None:
    with pytest.raises(fetch.ManifestError):
        fetch.parse_manifest(doc(entry(), entry()))
    with pytest.raises(fetch.ManifestError):
        fetch.parse_manifest("not: [json")
    with pytest.raises(fetch.ManifestError):
        fetch.parse_manifest(json.dumps({"version": 2, "oracles": []}))


def test_select_unknown() -> None:
    oracles = fetch.parse_manifest(doc(entry()))
    assert fetch.select(oracles, []) == oracles
    with pytest.raises(fetch.ManifestError):
        fetch.select(oracles, ["nope"])


def test_parse_stats_yml() -> None:
    text = "configured_endpoints: 30\nopenapi_spec_url: https://x/y.yml\nconfig_hash: 'abc'\n"
    assert fetch.parse_stats_yml(text) == {
        "configured_endpoints": "30",
        "openapi_spec_url": "https://x/y.yml",
        "config_hash": "abc",
    }


CONFIG_MD5 = "c" * 32
SPEC_MD5 = "b" * 32
ABC_MD5 = "900150983cd24fb0d6963f7d28e17f72"  # md5(b"abc")
SPEC_URL = "https://example.invalid/specs/demo.yml"


def config_entry(**overrides: object) -> dict[str, object]:
    base: dict[str, object] = {
        "name": "demo-config",
        "group": "demo",
        "kind": "config",
        "repo": "acme/demo-config",
        "url": "https://github.com/acme/demo-config.git",
        "sha": "e" * 40,
        "commit_date": "2026-01-01T00:00:00Z",
        "pairs_with": "demo-python",
        "paired": "proven",
        "config_path": "stainless.yml",
        "spec": {"path": "openapi.yml"},
        "stats": None,
        "verify_md5": {"stainless.yml": CONFIG_MD5, "openapi.yml": SPEC_MD5},
    }
    base.update(overrides)
    return base


def sdk_entry(**overrides: object) -> dict[str, object]:
    return entry(pairs_with="demo-config", license="Apache-2.0", **overrides)


def test_real_manifest_config_entries() -> None:
    oracles = fetch.parse_manifest(fetch.MANIFEST.read_text(encoding="utf-8"))
    configs = fetch.select(oracles, [], "config")
    assert {o.name for o in configs} >= {
        "onebusaway-config",
        "opencode-config",
        "isaacus-config",
        "lumaai-config",
        "honcho-config",
        "stagehand-config",
        "ogx-config",
        "imagekit-config",
        "knock-config",
        "knock-mgmt-config",
        "papr-config",
    }
    by_name = {o.name: o for o in oracles}
    for config in configs:
        assert config.config_path is not None
        assert config.spec is not None
        if config.pairs_with is None:  # no Python target: another language's SDK names it
            assert config.paired is None
            assert fetch.paired_sdks(oracles, config)
            continue
        assert config.paired in fetch.PAIRED
        sdk = by_name[config.pairs_with]
        assert sdk.kind == "sdk"
        assert sdk.license in fetch.LICENSES
    assert all(o.kind == "sdk" for o in fetch.select(oracles, [], "sdk"))
    lost = {c.name for c in configs if c.spec is not None and c.spec.lost is not None}
    assert lost == {"opencode-config", "imagekit-config", "knock-config"}


def test_parses_proven_config_pair() -> None:
    config, sdk = fetch.parse_manifest(doc(config_entry(), sdk_entry()))
    assert config.config_path == "stainless.yml"
    assert config.spec == fetch.Spec(path="openapi.yml", url=None, md5=SPEC_MD5)
    assert config.paired == "proven"
    assert sdk.license == "Apache-2.0"
    assert fetch.select([config, sdk], ["demo"], "config") == [config]


def test_parses_spec_url_and_nearest() -> None:
    raw = config_entry(
        paired="nearest",
        spec={"url": SPEC_URL, "md5": "d" * 32},
        verify_md5={"stainless.yml": "f" * 32},
    )
    config, _ = fetch.parse_manifest(doc(raw, sdk_entry()))
    assert config.spec == fetch.Spec(path=None, url=SPEC_URL, md5="d" * 32)
    assert config.paired == "nearest"


def test_old_style_sdk_entry_still_parses() -> None:
    (oracle,) = fetch.parse_manifest(doc(entry()))
    assert oracle.license is None
    assert oracle.config_path is None
    assert oracle.spec is None
    assert oracle.paired is None


@pytest.mark.parametrize(
    "overrides",
    [
        {"config_path": None},
        {"config_path": "../stainless.yml"},
        {"config_path": "missing.yml"},
        {"paired": "maybe"},
        {"paired": None},
        {"pairs_with": None},
        {"spec": None},
        {"spec": {"path": "other.yml"}},
        {"spec": {"path": "openapi.yml", "url": SPEC_URL}},
        {"spec": {"url": "http://example.invalid/demo.yml", "md5": SPEC_MD5}},
        {"spec": {"url": "https://example.invalid/demo.exe", "md5": SPEC_MD5}},
        {"spec": {"url": SPEC_URL, "md5": "nope"}},
        {"verify_md5": {"stainless.yml": "0" * 32, "openapi.yml": SPEC_MD5}},
        {"verify_md5": {"stainless.yml": CONFIG_MD5, "openapi.yml": "0" * 32}},
        {"paired": "nearest"},
    ],
)
def test_rejects_bad_config_entries(overrides: dict[str, object]) -> None:
    raw = config_entry()
    for key, value in overrides.items():
        if value is None and key in {"config_path", "paired", "spec"}:
            del raw[key]
        else:
            raw[key] = value
    with pytest.raises(fetch.ManifestError):
        fetch.parse_manifest(doc(raw, sdk_entry()))


@pytest.mark.parametrize(
    "sdk",
    [
        entry(pairs_with="demo-config"),  # no license
        entry(pairs_with="demo-config", license="GPL-3.0"),
        entry(pairs_with="demo-config", license="MIT", spec={"path": "openapi.yml"}),
    ],
)
def test_rejects_bad_paired_sdk(sdk: dict[str, object]) -> None:
    with pytest.raises(fetch.ManifestError):
        fetch.parse_manifest(doc(config_entry(), sdk))


def test_config_must_pair_with_an_sdk() -> None:
    other = config_entry(name="other-config", pairs_with="demo-config")
    with pytest.raises(fetch.ManifestError):
        fetch.parse_manifest(doc(config_entry(), sdk_entry(), other))


def test_fetch_spec_from_checkout(tmp_path: Path) -> None:
    raw = config_entry(verify_md5={"stainless.yml": CONFIG_MD5, "openapi.yml": ABC_MD5})
    config, _ = fetch.parse_manifest(
        doc(raw, sdk_entry(stats={**STATS, "openapi_spec_hash": ABC_MD5}))
    )
    (tmp_path / "openapi.yml").write_bytes(b"abc")
    assert fetch.fetch_spec(config, tmp_path, tmp_path / "cache") == tmp_path / "openapi.yml"
    (tmp_path / "openapi.yml").write_bytes(b"abd")
    with pytest.raises(fetch.VerifyError):
        fetch.fetch_spec(config, tmp_path, tmp_path / "cache")


def test_fetch_spec_from_url(tmp_path: Path) -> None:
    raw = config_entry(
        paired="nearest",
        spec={"url": SPEC_URL, "md5": ABC_MD5},
        verify_md5={"stainless.yml": "f" * 32},
    )
    config, _ = fetch.parse_manifest(doc(raw, sdk_entry()))
    calls: list[str] = []

    def fake(url: str) -> bytes:
        calls.append(url)
        return b"abc"

    cache = tmp_path / "cache"
    target = fetch.fetch_spec(config, tmp_path, cache, fake)
    assert target == cache / "specs" / "demo-config.yml"
    assert target.read_bytes() == b"abc"
    assert fetch.fetch_spec(config, tmp_path, cache, fake) == target
    assert calls == [SPEC_URL]  # cached copy reused

    with pytest.raises(fetch.VerifyError):
        fetch.fetch_spec(config, tmp_path, tmp_path / "other", lambda _url: b"abd")
    assert not (tmp_path / "other" / "specs" / "demo-config.yml").exists()


LOST = "2026-12-09: the host returns 403"


def lost_config() -> fetch.Oracle:
    raw = config_entry(
        paired="nearest",
        spec={"url": SPEC_URL, "md5": ABC_MD5, "lost": LOST},
        verify_md5={"stainless.yml": "f" * 32},
    )
    config, _ = fetch.parse_manifest(doc(raw, sdk_entry()))
    return config


def test_parses_lost_spec() -> None:
    assert lost_config().spec == fetch.Spec(path=None, url=SPEC_URL, md5=ABC_MD5, lost=LOST)


@pytest.mark.parametrize("lost", ["", 7, None])
def test_rejects_bad_lost_spec(lost: object) -> None:
    raw = config_entry(
        paired="nearest",
        spec={"url": SPEC_URL, "md5": ABC_MD5, "lost": lost},
        verify_md5={"stainless.yml": "f" * 32},
    )
    with pytest.raises(fetch.ManifestError):
        fetch.parse_manifest(doc(raw, sdk_entry()))


def test_lost_spec_is_never_downloaded(tmp_path: Path) -> None:
    def refuse(url: str) -> bytes:
        raise AssertionError(url)

    with pytest.raises(fetch.SpecLostError, match=LOST):
        fetch.fetch_spec(lost_config(), tmp_path, tmp_path / "cache", refuse)


def test_lost_spec_uses_a_cached_copy(tmp_path: Path) -> None:
    cache = tmp_path / "cache"
    (cache / "specs").mkdir(parents=True)
    (cache / "specs" / "demo-config.yml").write_bytes(b"abc")
    assert fetch.fetch_spec(lost_config(), tmp_path, cache) == cache / "specs" / "demo-config.yml"


def test_spec_available(tmp_path: Path) -> None:
    config = lost_config()
    assert not fetch.spec_available(config, tmp_path / "cache")
    (tmp_path / "cache" / "specs").mkdir(parents=True)
    (tmp_path / "cache" / "specs" / "demo-config.yml").write_bytes(b"abc")
    assert fetch.spec_available(config, tmp_path / "cache")
    plain, _ = fetch.parse_manifest(doc(config_entry(), sdk_entry()))
    assert fetch.spec_available(plain, tmp_path / "cache")


def test_download_refuses_plain_http() -> None:
    with pytest.raises(fetch.VerifyError):
        fetch.download("http://example.invalid/spec.yml")


def test_parse_args() -> None:
    assert fetch.parse_args([]) == fetch.Args([], None, "python")
    assert fetch.parse_args(["--kind", "config", "demo"]) == fetch.Args(["demo"], "config")
    args = fetch.parse_args(["--language", "go", "--group", "demo", "--group", "x", "y"])
    assert args == fetch.Args(["y"], None, "go", ("demo", "x"))
    assert fetch.parse_args(["--language", "all"]).language == "all"
    with pytest.raises(SystemExit):
        fetch.parse_args(["--kind", "binary"])
    with pytest.raises(SystemExit):
        fetch.parse_args(["--language", "cobol"])


def test_group_flag_must_name_a_group() -> None:
    oracles = fetch.parse_manifest(doc(config_entry(), sdk_entry()))
    assert fetch.Args(["demo-python"], groups=("demo",)).wanted(oracles) == [
        "demo",
        "demo-python",
    ]
    with pytest.raises(fetch.ManifestError, match="unknown group"):
        fetch.Args([], groups=("demo-python",)).wanted(oracles)


def test_verify_files(tmp_path: Path) -> None:
    (oracle,) = fetch.parse_manifest(
        doc(entry(verify_md5={"a.txt": "900150983cd24fb0d6963f7d28e17f72"}))
    )
    (tmp_path / "a.txt").write_text("abc", encoding="utf-8")
    stats = "\n".join(f"{k}: {v}" for k, v in STATS.items())
    (tmp_path / ".stats.yml").write_text(stats, encoding="utf-8")
    fetch.verify_files(oracle, tmp_path)
    (tmp_path / "a.txt").write_text("abd", encoding="utf-8")
    with pytest.raises(fetch.VerifyError):
        fetch.verify_files(oracle, tmp_path)


def lang_entry(language: str, **overrides: object) -> dict[str, object]:
    """Build a non-Python sdk of the demo group, proven against demo-config."""
    base = entry(
        name=f"demo-{language}",
        language=language,
        repo=f"acme/demo-{language}",
        url=f"https://github.com/acme/demo-{language}.git",
        pairs_with="demo-config",
        paired="proven",
        license="MIT",
    )
    if language in fetch.LAYOUTS:
        base["layout"] = fetch.LAYOUTS[language][0]
    for key, value in overrides.items():
        if value is None and key in {"layout", "paired", "license"}:
            base.pop(key, None)
        else:
            base[key] = value
    return base


def test_language_defaults_to_python() -> None:
    config, sdk = fetch.parse_manifest(doc(config_entry(), sdk_entry()))
    assert (sdk.language, sdk.layout, sdk.paired) == ("python", None, None)
    assert (config.language, config.layout) == (None, None)


def test_parses_language_sdks() -> None:
    oracles = fetch.parse_manifest(
        doc(
            config_entry(),
            sdk_entry(),
            lang_entry("typescript", layout="node"),
            lang_entry("go", layout="v2"),
            lang_entry("java"),
            lang_entry("ruby", paired="nearest", stats={**STATS, "config_hash": "0" * 32}),
        )
    )
    by_name = {o.name: o for o in oracles}
    ts, go, java = by_name["demo-typescript"], by_name["demo-go"], by_name["demo-java"]
    assert (ts.language, ts.layout, ts.paired) == ("typescript", "node", "proven")
    assert (go.language, go.layout) == ("go", "v2")
    assert (java.language, java.layout) == ("java", None)
    assert by_name["demo-ruby"].paired == "nearest"
    assert [o.name for o in fetch.paired_sdks(oracles, by_name["demo-config"])] == [
        "demo-python",
        "demo-typescript",
        "demo-go",
        "demo-java",
        "demo-ruby",
    ]


@pytest.mark.parametrize(
    "bad",
    [
        {"language": "cobol"},
        {"language": "typescript", "layout": None},
        {"language": "typescript", "layout": "deno"},
        {"language": "go", "layout": "v3"},
        {"language": "java", "layout": "v1"},
        {"language": "ruby", "paired": None},
        {"language": "ruby", "paired": "maybe"},
        {"language": "ruby", "group": "other"},
        {"language": "ruby", "license": None},
        {"language": "ruby", "pairs_with": "demo-python"},
        {"language": "ruby", "stats": {**STATS, "config_hash": "0" * 32}},  # not proven
        {"language": "ruby", "paired": "nearest"},  # both hashes match, so proven
        {"language": "ruby", "pairs_with": None},  # paired names no config
        {"language": "ruby", "spec": {"path": "openapi.yml"}},
        {"language": "python", "name": "demo-python2"},  # pairing belongs on the config
        {"language": "python", "name": "demo-python2", "paired": None},  # 2 python sdks
    ],
)
def test_rejects_bad_language_sdks(bad: dict[str, object]) -> None:
    raw = lang_entry(cast("str", bad.pop("language")), **bad)
    with pytest.raises(fetch.ManifestError):
        fetch.parse_manifest(doc(config_entry(), sdk_entry(), raw))


def no_python_config(**overrides: object) -> dict[str, object]:
    """A demo config with no Python target: no pairs_with and no paired of its own."""
    raw = config_entry(name="demo-csharp-config", pairs_with=None)
    raw.pop("paired")
    raw.update(overrides)
    return raw


def test_parses_config_without_a_python_sdk() -> None:
    sdk = lang_entry("csharp", pairs_with="demo-csharp-config")
    config, csharp = fetch.parse_manifest(doc(no_python_config(), sdk))
    assert (config.pairs_with, config.paired) == (None, None)
    assert (csharp.language, csharp.paired) == ("csharp", "proven")
    assert fetch.paired_sdks([config, csharp], config) == [csharp]
    # A group holds both configs: `demo` stays the Python pair, csharp picks the other one.
    oracles = fetch.parse_manifest(doc(config_entry(), sdk_entry(), no_python_config(), sdk))
    assert [o.name for o in fetch.select(oracles, ["demo"])] == ["demo-config", "demo-python"]
    assert [o.name for o in fetch.select(oracles, ["demo"], None, "csharp")] == [
        "demo-csharp-config",
        "demo-csharp",
    ]


@pytest.mark.parametrize(
    "case",
    [
        "no sdk names it",
        "paired without a python sdk",
    ],
)
def test_rejects_bad_config_without_a_python_sdk(case: str) -> None:
    if case == "no sdk names it":
        raw = doc(no_python_config())
    else:
        raw = doc(
            no_python_config(paired="proven"),
            lang_entry("csharp", pairs_with="demo-csharp-config"),
        )
    with pytest.raises(fetch.ManifestError):
        fetch.parse_manifest(raw)


def test_rejects_language_on_config_and_two_sdks_per_language() -> None:
    with pytest.raises(fetch.ManifestError, match="only for sdk"):
        fetch.parse_manifest(doc(config_entry(language="python"), sdk_entry()))
    twin = lang_entry(
        "go", name="demo-go2", repo="acme/demo-go2", url="https://github.com/acme/demo-go2.git"
    )
    with pytest.raises(fetch.ManifestError, match="both go sdks"):
        fetch.parse_manifest(doc(config_entry(), sdk_entry(), lang_entry("go"), twin))


def test_select_by_language() -> None:
    lone = entry(
        name="lone-go",
        group="lone",
        language="go",
        layout="v1",
        repo="acme/lone-go",
        url="https://github.com/acme/lone-go.git",
    )
    oracles = fetch.parse_manifest(
        doc(config_entry(), sdk_entry(), lang_entry("typescript"), lang_entry("go"), lone)
    )

    def names(wanted: list[str], kind: str | None = None, language: str = "python") -> list[str]:
        return [o.name for o in fetch.select(oracles, wanted, kind, language)]

    assert names(["demo"]) == ["demo-config", "demo-python"]
    assert names([]) == ["demo-config", "demo-python"]
    assert names(["demo"], None, "typescript") == ["demo-config", "demo-typescript"]
    assert names([], "sdk", "go") == ["demo-go", "lone-go"]
    assert names([], "config", "go") == ["demo-config"]
    assert names(["lone"], None, "typescript") == []
    assert names(["demo"], None, "all") == [
        "demo-config",
        "demo-python",
        "demo-typescript",
        "demo-go",
    ]
    # An oracle named exactly is selected whatever the language filter says.
    assert names(["demo-go"]) == ["demo-go"]
    assert names(["demo", "demo-go"]) == ["demo-config", "demo-python", "demo-go"]
    with pytest.raises(fetch.ManifestError, match="unknown language"):
        fetch.select(oracles, [], None, "cobol")


def test_real_manifest_languages() -> None:
    oracles = fetch.parse_manifest(fetch.MANIFEST.read_text(encoding="utf-8"))
    by_name = {o.name: o for o in oracles}
    others = [o for o in oracles if o.kind == "sdk" and o.language != "python"]
    assert len(others) == 25
    for sdk in others:
        assert sdk.name == f"{sdk.group}-{sdk.language}"
        assert sdk.license in fetch.LICENSES
        config = by_name[str(sdk.pairs_with)]
        assert config.kind == "config"
        # nearest exactly where the Python pair is; a config with no Python SDK has no paired.
        assert sdk.paired == (config.paired or "proven")
    assert fetch.select(oracles, ["onebusaway"]) == [
        by_name["onebusaway-config"],
        by_name["onebusaway-python"],
    ]
    assert [o.name for o in fetch.select(oracles, ["onebusaway"], "sdk", "all")] == [
        "onebusaway-python",
        "onebusaway-typescript",
        "onebusaway-go",
        "onebusaway-java",
        "onebusaway-kotlin",
        "onebusaway-ruby",
    ]
    python = [
        o.name
        for o in oracles
        if o.language == "python" or (o.kind == "config" and o.pairs_with is not None)
    ]
    assert [o.name for o in fetch.select(oracles, [])] == python
    assert [o.name for o in fetch.select(oracles, ["imagekit"], None, "csharp")] == [
        "imagekit-csharp-config",
        "imagekit-csharp",
    ]
    assert [o.name for o in fetch.select(oracles, ["imagekit"])] == [
        "imagekit-config",
        "imagekit-python",
    ]


def test_checkout_refuses_non_https(tmp_path: Path) -> None:
    (oracle,) = fetch.parse_manifest(doc(entry()))
    plain = dataclasses.replace(oracle, url="http://github.com/acme/demo-python.git")
    with pytest.raises(fetch.VerifyError, match="non-https"):
        fetch.checkout(plain, tmp_path)
    assert not (tmp_path / "demo-python").exists()

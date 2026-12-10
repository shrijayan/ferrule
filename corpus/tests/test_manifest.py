# Copyright 2026 Ferrule contributors
# SPDX-License-Identifier: Apache-2.0
"""Offline tests for the corpus manifest and helpers."""

from __future__ import annotations

import gzip
import hashlib
import io
import json
import re
import subprocess
from typing import TYPE_CHECKING

import pytest

from corpus import fetch

if TYPE_CHECKING:
    from pathlib import Path

SHA = "a" * 40
TIER1 = [
    "stripe",
    "github",
    "openai",
    "kubernetes",
    "twilio",
    "cloudflare",
    "azure-storage",
    "slack",
    "plaid",
    "square",
    "digitalocean",
    "discord",
    "docker",
    "jira",
]


def spec(**overrides: object) -> dict[str, object]:
    base: dict[str, object] = {
        "name": "demo",
        "url": f"https://raw.githubusercontent.com/acme/api/{SHA}/openapi.json",
        "format": "json",
        "source": {"repo": "acme/api", "sha": SHA, "path": "openapi.json"},
        "sha256": "b" * 64,
        "size": 10,
    }
    base.update(overrides)
    return base


def doc(tier1: list[dict[str, object]], tier2: list[dict[str, object]] | None = None) -> str:
    return "# c\n" + json.dumps({"version": 1, "tier1": tier1, "tier2": tier2 or []})


def test_real_manifest_is_valid() -> None:
    manifest = fetch.parse_manifest(fetch.MANIFEST.read_text(encoding="utf-8"))
    assert [s.name for s in manifest.tier1] == TIER1
    assert [g.name for g in manifest.tier2] == ["apis-guru"]


def test_parses_good_spec() -> None:
    manifest = fetch.parse_manifest(doc([spec()]))
    assert manifest.tier1[0].source_sha == SHA


def test_non_github_spec_needs_no_source() -> None:
    entry = spec(url="https://example.invalid/openapi.json", source=None)
    assert fetch.parse_manifest(doc([entry])).tier1[0].source_sha is None


@pytest.mark.parametrize(
    "overrides",
    [
        {"sha256": "short"},
        {"url": "http://example.invalid/x.json", "source": None},
        {"url": "https://raw.githubusercontent.com/acme/api/main/openapi.json"},
        {"source": None},
        {"source": {"repo": "acme/api", "sha": "main", "path": "openapi.json"}},
        {"format": "xml"},
        {"size": 0},
        {"name": "Nope"},
    ],
)
def test_rejects_bad_specs(overrides: dict[str, object]) -> None:
    with pytest.raises(fetch.ManifestError):
        fetch.parse_manifest(doc([spec(**overrides)]))


def test_rejects_bad_tier2_and_duplicates() -> None:
    git = {"name": "dir", "kind": "git", "repo": "a/b", "url": "https://github.com/a/b.git"}
    with pytest.raises(fetch.ManifestError):
        fetch.parse_manifest(doc([], [{**git, "sha": "abc"}]))
    with pytest.raises(fetch.ManifestError):
        fetch.parse_manifest(doc([], [{**git, "sha": SHA, "kind": "tarball"}]))
    with pytest.raises(fetch.ManifestError):
        fetch.parse_manifest(doc([spec(), spec()]))


def test_cached_file_short_circuits(tmp_path: Path) -> None:
    body = b'{"openapi": "3.1.0"}'
    entry = spec(sha256=hashlib.sha256(body).hexdigest(), url="https://example.invalid/x.json")
    entry["source"] = None
    parsed = fetch.parse_manifest(doc([entry])).tier1[0]
    path = fetch.cache_path(parsed, tmp_path)
    path.parent.mkdir(parents=True)
    path.write_bytes(body)
    # A verified cached copy is reused without touching the (unreachable) URL.
    assert fetch.fetch_spec(parsed, tmp_path) == path


def test_compare_is_optional_and_validated() -> None:
    assert fetch.parse_spec(spec()).compare is None
    good = {"repo": "acme/acme-python", "sha": SHA, "package": "acme"}
    assert fetch.parse_spec(spec(compare=good)).compare == fetch.Compare(
        "acme/acme-python", SHA, "acme"
    )
    for bad in ({**good, "sha": "main"}, {**good, "repo": "acme"}, {**good, "package": "a-b"}):
        with pytest.raises(fetch.ManifestError):
            fetch.parse_spec(spec(compare=bad))


def test_real_manifest_pins_compared_sdks() -> None:
    manifest = fetch.parse_manifest(fetch.MANIFEST.read_text(encoding="utf-8"))
    compared = {s.name: s.compare.repo for s in manifest.tier1 if s.compare}
    assert compared == {
        "openai": "openai/openai-python",
        "cloudflare": "cloudflare/cloudflare-python",
        "digitalocean": "digitalocean/gradient-python",
    }


def test_matrix_lists_every_tier1_spec() -> None:
    # The nightly corpus job's matrix came out empty, so no spec ran.
    script = fetch.ROOT.parent / "scripts" / "ci" / "corpus-matrix.sh"
    out = subprocess.run(["bash", str(script)], capture_output=True, text=True, check=False)  # noqa: S603, S607
    assert out.stdout == f"specs={json.dumps(TIER1)}\n", out.stderr


class FakeResponse(io.BytesIO):
    def __init__(self, body: bytes, headers: dict[str, str]) -> None:
        super().__init__(body)
        self.headers = headers


def test_fetch_decodes_a_gzip_content_encoding(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    # The Wayback Machine serves its snapshots gzip-encoded whatever the request asks for.
    body = b'{"openapi": "3.0.1"}'
    entry = spec(sha256=hashlib.sha256(body).hexdigest(), url="https://example.invalid/x.json")
    entry["source"] = None
    parsed = fetch.parse_manifest(doc([entry])).tier1[0]
    response = FakeResponse(gzip.compress(body), {"Content-Encoding": "gzip"})

    def urlopen(*_args: object, **_kwargs: object) -> FakeResponse:
        return response

    monkeypatch.setattr(fetch.urllib.request, "urlopen", urlopen)
    assert fetch.fetch_spec(parsed, tmp_path).read_bytes() == body


def test_a_spec_without_a_git_source_is_pinned_to_a_snapshot() -> None:
    # Atlassian replaces its file in place; an archived snapshot never changes.
    manifest = fetch.parse_manifest(fetch.MANIFEST.read_text(encoding="utf-8"))
    for s in manifest.tier1:
        if s.source_sha is None:
            assert re.fullmatch(r"https://web\.archive\.org/web/\d{14}id_/https://.+", s.url), s.url

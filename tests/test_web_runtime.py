"""Offline checks for the public worker artifacts."""

from hashlib import sha256
from io import BytesIO
from zipfile import ZipFile

import pytest

from web import runtime


def test_cache_and_download_are_both_verified(tmp_path, monkeypatch):
    target = tmp_path / "lib.wasm"
    expected = sha256(b"verified").hexdigest()
    target.write_bytes(b"verified")
    monkeypatch.setattr(runtime, "urlopen", lambda *a, **kw: BytesIO(b"unexpected"))
    runtime._fetch(target, "https://example.com/lib.wasm", expected)
    target.write_bytes(b"corrupted cache")
    with pytest.raises(ValueError, match="Invalid checksum"):
        runtime._fetch(target, "https://example.com/lib.wasm", expected)
    assert target.read_bytes() == b"corrupted cache"


def test_bundle_includes_only_generator_packages_and_licenses(tmp_path):
    path = tmp_path / "generator.zip"
    runtime._bundle(path)
    with ZipFile(path) as archive:
        names = set(archive.namelist())
    assert "bridge.py" in names
    assert "hr_generator/results.py" in names
    assert "hr_generator/views.py" not in names
    for package in ("faker", "openpyxl", "et_xmlfile"):
        assert f"{package}/__init__.py" in names
    for name in names:
        if ".dist-info/" in name:
            assert name.split("/")[-1].startswith("LICEN")
        elif name != "bridge.py":
            assert name.startswith(
                ("hr_generator/", "faker/", "openpyxl/", "et_xmlfile/")
            )
            assert name.endswith(".py")

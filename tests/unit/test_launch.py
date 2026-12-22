"""Check release material without distributing any Docker layers or raw reports."""

import hashlib
import json
from pathlib import Path
from zipfile import ZipFile

import pytest

from release.notices import build, materials, validate


def scan(path: Path, local: bool) -> Path:
    records = []
    for kind in ("apk", "python-pkg", "node-pkg"):
        packages = [
            {"Name": r["name"], "Version": r["version"]}
            for r in json.loads(materials()["components.json"])["components"]
            if r["ecosystem"] == kind
        ]
        if kind == "node-pkg":
            packages.append({"Name": "agentproof-dashboard", "Version": "1.0.0"})
        if local and kind == "python-pkg":
            packages.append({"Name": "agentproof-ai", "Version": "1.0.0"})
        records.append({"Type": "alpine" if kind == "apk" else kind, "Packages": packages})
    path.write_text(json.dumps({"Results": records, "private": "excluded-test-field"}))
    return path


def test_repeatable_notices(tmp_path: Path) -> None:
    local = scan(tmp_path / "local.json", True)
    demo = scan(tmp_path / "demo.json", False)
    output = tmp_path / "notices.zip"
    digest = build(local, demo, output)
    assert build(local, demo, tmp_path / "second.zip") == digest
    with ZipFile(output) as archive:
        for line in archive.read("SHA256SUMS").decode().splitlines():
            checksum, name = line.split("  ")
            assert hashlib.sha256(archive.read(name)).hexdigest() == checksum
        for target, count in (("local", 85), ("demo", 84)):
            payload = archive.read(f"{target}-inventory.json")
            assert b"excluded-test-field" not in payload
            assert len(json.loads(payload)) == count
    with pytest.raises(ValueError, match="inventory drift"):
        build(local, local, tmp_path / "mixed.zip")
    records = json.loads(local.read_bytes())
    records["Results"][0]["Packages"][0]["Version"] = "changed"
    local.write_text(json.dumps(records))
    with pytest.raises(ValueError, match="inventory drift"):
        build(local, demo, tmp_path / "drift.zip")


@pytest.mark.parametrize(
    ("field", "bad"),
    [
        ("source", ""),
        ("license", ""),
        ("notices", []),
        ("notices", ["OS-NOTICES.txt:2-999999"]),
        ("duties", ["unknown"]),
        ("targets", ["demo"]),
        ("version", "changed"),
    ],
)
def test_invalid_attribution(field: str, bad: object) -> None:
    files = materials()
    index = json.loads(files["components.json"])
    index["components"][0][field] = bad
    files["components.json"] = json.dumps(index).encode()
    with pytest.raises(ValueError):
        validate(files)


def test_altered_grant() -> None:
    files = materials()
    files["NODE-NOTICES.txt"] += b"changed"
    with pytest.raises(ValueError, match="Review changes"):
        validate(files)


def test_missing_unscanned_material() -> None:
    files = materials()
    index = json.loads(files["components.json"])
    index["components"] = [
        r for r in index["components"] if r["ecosystem"] in {"apk", "node-pkg", "python-pkg"}
    ]
    files["components.json"] = json.dumps(index).encode()
    with pytest.raises(ValueError, match="Reconcile changes"):
        validate(files)
    files = materials()
    files["source-map.json"] = b"{}"
    with pytest.raises(ValueError, match="Reconcile changes"):
        validate(files)

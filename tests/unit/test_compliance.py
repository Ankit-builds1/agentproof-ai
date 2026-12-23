"""A complete review record cannot authorize binary distribution."""

import io
import json
import sys
import tarfile
from collections import Counter
from zipfile import ZipFile

import pytest

from release import closure, sources
from release.notices import ROOT, bundle, digest, excluded


def test_register_retains_all_review_flags():
    files = closure.inputs()
    rows = closure.register(files)
    original = json.loads(files["components.json"])["components"]
    assert len(rows) == 639
    for row, prior in zip(rows, original, strict=True):
        assert prior.items() <= row.items()
        assert ("assessment" in row) == ("review" in prior["duties"])
    static = closure.supplements(files)
    results, document = closure.report(rows, {"local": 85, "demo": 84}, False, static)
    summary = json.loads(results)
    assert summary["review_flags"] == 316
    assert summary["observed"] == {"present": 109, "unknown": 198, "absent": 3, "build-only": 6}
    assert summary["missing"]["grant_review"] == [10, 44, 619, 624, 634]
    assert summary["missing"]["cache_missing"]
    assert len(summary["missing"]["unknown_inclusion"]) == 198
    assert 635 in summary["missing"]["replacement_review"]
    assert 476 in summary["missing"]["source_review"]
    assert summary["status"] == "BLOCKED" and b"BLOCKED" in document
    assert len(sources.sources()) == 821
    assert len(set(sources.sources().values())) == 728


def test_supplemental_components_keep_their_notices():
    files = closure.inputs()
    rows = closure.supplements(files)
    assert [r["name"] for r in rows] == [
        "utmps",
        "skalibs",
        "core-js",
        "whatwg-fetch",
        "object-assign",
        "mitt",
        "htmlescape",
        "quicklink",
        "escape-string-regexp",
        "modern-normalize",
    ]
    original = files["supplemental-components.json"]
    for old, new, message in (
        (b"19348-19365", b"19367-19384", "Incomplete notice for utmps"),
        (b'"S2"', b'"S3"', "keep its record"),
        (b"10,", b"11,", "Wrong parent"),
        (b"445", b"446", "Wrong parent"),
        (b"Denis Pushkarev", b"Someone else", "Incomplete notice for core-js"),
        (b"90a3deda", b"00000000", "Incomplete notice for skalibs"),
    ):
        assert old in original
        files["supplemental-components.json"] = original.replace(old, new)
        with pytest.raises(ValueError, match=message):
            closure.supplements(files)
    data = json.loads(original)
    data["reason"] = "changed"
    files["supplemental-components.json"] = closure.encoded(data)
    with pytest.raises(ValueError, match="Review changes to supporting materials"):
        closure.register(files)


def test_individual_review_keeps_every_original_classification():
    original = json.loads(closure.inputs()["components.json"])["components"]
    path = ROOT / "docs/release/component-reconciliation.json"
    records = json.loads(path.read_text(encoding="utf-8"))["records"]
    assert [r["id"] for r in records] == list(range(1, 640))
    for record, prior in zip(records, original, strict=True):
        assert all(record[key] == prior[key] for key in ("ecosystem", "name", "version", "duties"))
        assert (record["original"] == "unflagged") == ("review" not in prior["duties"])
        assert record["basis"].strip()
    assert Counter(r["original"] for r in records) == {
        "unflagged": 323,
        "unknown": 198,
        "present": 109,
        "build-only": 6,
        "absent": 3,
    }
    earlier = Counter(r["previous"]["rc3"] for r in records if "previous" in r)
    assert earlier == {"not-individually-assessed": 244, "uncertain": 32}
    settled = {"verified-present", "verified-absent", "build-only", "compiled-input"}
    assert {r["rc3"] for r in records} == settled


@pytest.mark.parametrize(
    ("name", "field"),
    [
        ("web-evidence.json", "presence"),
        ("rust-evidence.json", "terms"),
        ("runtime-evidence.json", "evidence"),
        ("runtime-evidence.json", "gap"),
    ],
)
def test_missing_review_proof(name, field):
    files = closure.inputs()
    rows = json.loads(files[name])
    next(iter(rows.values()))[field] = ""
    files[name] = closure.encoded(rows)
    with pytest.raises(ValueError, match="Incomplete assessment"):
        closure.register(files)


def test_missing_flag_or_license_text():
    files = closure.inputs()
    files["rust-evidence.json"] = b"{}"
    with pytest.raises(ValueError, match="Incomplete flag review"):
        closure.register(files)
    files = closure.inputs()
    native = json.loads(files["relocation/native-inputs.json"])
    native["archives"]["exif"]["notices"][0]["text"] = ""
    files["relocation/native-inputs.json"] = closure.encoded(native)
    with pytest.raises(ValueError, match="license text"):
        closure.register(files)


@pytest.mark.parametrize(
    "name",
    ["source-map.json", "additional-sources.json", "relocation/probe.sh", "RUST-SUPPLEMENT.txt"],
)
def test_missing_source_references_or_probe(name):
    files = closure.inputs()
    files[name] = b"{}"
    with pytest.raises(ValueError):
        closure.register(files)


def test_archive_verifies_even_with_replaced_sidecar(tmp_path):
    p = tmp_path / "proof.zip"
    entries = {"LICENSE": b"example"}
    checksum = bundle(entries, p)
    closure.verify_zip(p, entries, checksum)
    with pytest.raises(ValueError, match="checksum"):
        closure.verify_zip(p, entries, "0" * 64)
    with ZipFile(p, "w") as z:
        z.writestr("LICENSE", b"example")
        z.writestr("SHA256SUMS", b"counterfeit")
    with pytest.raises(ValueError, match="checksum list"):
        closure.verify_zip(p, entries, digest(p.read_bytes()))
    with ZipFile(p, "a") as z:
        z.writestr("unexpected", b"data")
    with pytest.raises(ValueError, match="Unexpected"):
        closure.verify_zip(p, entries, digest(p.read_bytes()))


def test_private_cache_checks_every_member(tmp_path, monkeypatch):
    p = tmp_path / "sources.tar"
    key = "sha256/" + digest(b"source")
    monkeypatch.setattr(sources, "metadata", lambda extra: {"index": b"source map"})
    monkeypatch.setattr(sources, "sources", lambda extra=True: {"input": key})
    good = [("index", b"source map"), (key, b"source")]
    for case in [
        good,
        good[:1],
        good + good[1:],
        good[:1] + [(key, b"forged")],
        [("index", b"forged"), good[1]],
        good + [("../bad", b"data")],
    ]:
        with tarfile.open(p, "w") as archive:
            for name, data in case:
                member = tarfile.TarInfo(name)
                member.size = len(data)
                archive.addfile(member, io.BytesIO(data))
        if case == good:
            assert sources.verify_cache(p) == 1
        else:
            with pytest.raises(ValueError):
                sources.verify_cache(p)


def test_publication_remains_blocked_after_integrity_passes(tmp_path, monkeypatch):
    inputs = closure.inputs()
    original = closure.register(inputs)
    removed = excluded(inputs)
    local = tmp_path / "local.json"
    demo = tmp_path / "demo.json"
    for output in (local, demo):
        results = []
        for eco in ("apk", "node-pkg", "python-pkg"):
            pkgs = [
                {"Name": r["name"], "Version": r["version"]}
                for r in original
                if r["ecosystem"] == eco and (eco, r["name"], r["version"]) not in removed
            ]
            if eco == "node-pkg":
                pkgs.append({"Name": "agentproof-dashboard", "Version": "1.0.0"})
            if output == local and eco == "python-pkg":
                pkgs.append({"Name": "agentproof-ai", "Version": "1.0.0"})
            results.append({"Type": "alpine" if eco == "apk" else eco, "Packages": pkgs})
        output.write_bytes(closure.encoded({"Results": results}))
    argv = ["closure", str(local), str(demo), "--output", str(tmp_path)]
    monkeypatch.setattr(sys, "argv", argv)
    assert closure.main() == 0
    monkeypatch.setattr(sys, "argv", [*argv, "--verify", "--publication"])
    assert closure.main() == 2
    with pytest.raises(ValueError, match="inventory drift"):
        closure.prepare(demo, local, None)

    for name in ("compliance.json", "compliance.md", "source-index.json"):
        path = tmp_path / name
        saved = path.read_bytes()
        path.write_bytes(b"altered")
        with pytest.raises(ValueError, match="Standalone report mismatch"):
            closure.main()
        path.write_bytes(saved)
    sidecar = tmp_path / (closure.NAME + ".sha256")
    sidecar.write_bytes(sidecar.read_bytes() + b"extra")
    with pytest.raises(ValueError, match="Invalid checksum file"):
        closure.main()


def test_outer_source_cache_digest(tmp_path):
    path = tmp_path / "changed.tar"
    path.write_bytes(b"unexpected tar header")
    with pytest.raises(ValueError, match="Source tar checksum mismatch"):
        closure.prepare(tmp_path / "local", tmp_path / "demo", path)

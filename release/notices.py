"""Build a deterministic notice bundle, never a source offer or publication approval."""

import hashlib
import json
import re
import sys
import tomllib
from pathlib import Path
from zipfile import ZipFile, ZipInfo

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "release/compliance"
OUTPUT = ROOT / ".artifacts/launch/AgentProof-1.0.0-notices.zip"
GRANTS = {
    "OS-NOTICES.txt": "b1f45866742b13bc4a796e263b2e62ee7e747489522bb43894d5c4f3de1abb59",
    "PYTHON-NOTICES.txt": "e765ea7bddedae1d0be57afe06a694205756163f96e2cda6eca3e07b2c126f16",
    "NODE-NOTICES.txt": "3cf95148e9920eda48c53d8e0e0bfe82183ccbd8bc5553e7990405eb6d2aab9e",
}
# Trivy cannot see vendored inputs, overwritten layers or static dependencies.
REVIEWED = {
    "components.json": "5844210822f394f69527fd4bf8a89ab3bb8c3ae071802c623aa65e8f02298d57",
    "alpine-inventory.json": "b66c4929fc13af66d093a50b39a7bec99d49dd787beedf88dd7824bccded5530",
    "cross-match.json": "dc6e86a81530a342d921ee8fa4ea49a8080f133293b25120669621f81de58582",
    "native-verified.json": "d55afa310c8647dade6180971ae54c78f1886526a4ce4262249a1163d6d30a63",
    "source-map.json": "40f804f330611d7b55c9a0e09b9b8002d7d16f4c7b4f637b58cca7ecc9fe592d",
}
DUTIES = {
    "retain",
    "apache",
    "special",
    "gpl",
    "lgpl",
    "gcc-exception",
    "mpl",
    "ofl",
    "cc-by",
    "review",
}
SCANNED = {"alpine": "apk", "python-pkg": "python-pkg", "node-pkg": "node-pkg"}
Package = tuple[str, str, str]


def digest(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def materials() -> dict[str, bytes]:
    files = {
        p.name: p
        for p in (
            ROOT / "LICENSE",
            ROOT / "Dockerfile",
            ROOT / "pyproject.toml",
            ROOT / "uv.lock",
            ROOT / "frontend/package-lock.json",
            ROOT / "frontend/package.json",
        )
    }
    for name in (
        "components.json",
        "alpine-inventory.json",
        "cross-match.json",
        "native-verified.json",
        "source-map.json",
        "excluded.json",
        "SOURCES.md",
        "REDISTRIBUTION.md",
        "relink.mjs",
    ):
        files[name] = DATA / name
    content = {name: p.read_bytes().replace(b"\r\n", b"\n") for name, p in files.items()}
    for name in GRANTS:
        path = (
            ROOT / "frontend/public/third-party-notices.txt"
            if name == "NODE-NOTICES.txt"
            else DATA / name
        )
        content[name] = path.read_bytes()
    return content


def excluded(content: dict[str, bytes]) -> set[Package]:
    """Reviewed packages that later images must not contain. Their records stay in the index."""
    rows = json.loads(content["excluded.json"])["packages"]
    return {(row["ecosystem"], row["name"], row["version"]) for row in rows}


def validate(content: dict[str, bytes]) -> set[Package]:
    for name, checksum in GRANTS.items():
        if digest(content[name]) != checksum:
            raise ValueError(f"Review changes to {name} and its line references")
    sizes = {k: len(content[k].rstrip(b"\n").split(b"\n")) for k in GRANTS}
    if not all(data.strip() for data in content.values()):
        raise ValueError("Empty supporting material")
    if (
        tomllib.loads(content["pyproject.toml"].decode())["project"]["version"] != "1.0.0"
        or json.loads(content["package.json"])["version"] != "1.0.0"
    ):
        raise ValueError("Review candidate versions")
    index = json.loads(content["components.json"])
    if index["schema"] != 1 or not index["components"]:
        raise ValueError("Invalid component index")
    packages = set()
    for item in index["components"]:
        for field in ("ecosystem", "name", "version", "license", "scope", "source"):
            if not isinstance(item[field], str) or not item[field].strip():
                raise ValueError(f"Missing {field}")
        key = (item["ecosystem"], item["name"], item["version"])
        if key in packages or item["targets"] != ["local", "demo"]:
            raise ValueError(f"Duplicate or incorrect scope for {key}")
        packages.add(key)
        if not item["notices"] or not {"retain"} <= set(item["duties"]) <= DUTIES:
            raise ValueError(f"Check duties or notice for {key}")
        for locator in item["notices"]:
            match = re.fullmatch(r"([A-Z]+-NOTICES\.txt):(\d+)-(\d+)", locator)
            if not match or not 1 <= int(match[2]) <= int(match[3]) <= sizes.get(match[1], 0):
                raise ValueError(f"Invalid notice range for {key}")
        if key[0] == "base" and f"FROM {key[1]}:{key[2]} ".encode() not in content["Dockerfile"]:
            raise ValueError("Review Dockerfile pins")
    for name, checksum in REVIEWED.items():
        if digest(content[name]) != checksum:
            raise ValueError(f"Reconcile changes to {name} with the full inventory")
    removed = excluded(content)
    if not removed <= packages:
        raise ValueError("Every excluded package must keep its inventory record")
    return {key for key in packages if key[0] in SCANNED.values()} - removed


def inventory(report: Path, target: str, expected: set[Package]) -> bytes:
    packages = set()
    for record in json.loads(report.read_bytes())["Results"]:
        for pkg in record.get("Packages", []):
            key = (SCANNED[record["Type"]], pkg["Name"], pkg["Version"])
            if key in packages:
                raise ValueError(f"Duplicate package in {target} scan")
            packages.add(key)
    required = expected | {("node-pkg", "agentproof-dashboard", "1.0.0")}
    if target == "local":
        required.add(("python-pkg", "agentproof-ai", "1.0.0"))
    if packages != required:
        raise ValueError(
            f"Review {target} inventory drift: {len(required - packages)} missing, "
            f"{len(packages - required)} unexpected"
        )
    rows = [dict(ecosystem=k, name=n, version=v) for k, n, v in sorted(packages)]
    print(target, len(rows), "scanner records matched")
    return (json.dumps(rows, indent=2) + "\n").encode()


def bundle(files: dict[str, bytes], output: Path) -> str:
    manifest = "".join(f"{digest(data)}  {name}\n" for name, data in sorted(files.items()))
    entries = {**files, "SHA256SUMS": manifest.encode()}
    output.parent.mkdir(parents=True, exist_ok=True)
    with ZipFile(output, "w") as archive:
        for name, data in sorted(entries.items()):
            info = ZipInfo(name)
            info.create_system = 3
            info.external_attr = 0o100644 << 16
            archive.writestr(info, data)
    with ZipFile(output) as archive:
        if archive.testzip() or any(archive.read(n) != v for n, v in entries.items()):
            raise ValueError("Archive differs from inputs")
    return digest(output.read_bytes())


def build(local: Path, demo: Path, output: Path = OUTPUT) -> str:
    content = materials()
    expected = validate(content)
    for target, report in [("local", local), ("demo", demo)]:
        content[f"{target}-inventory.json"] = inventory(report, target, expected)
    return bundle(content, output)


if __name__ == "__main__":
    if len(sys.argv) != 3:
        sys.exit("Usage: python -m release.notices LOCAL_TRIVY_JSON DEMO_TRIVY_JSON")
    print(OUTPUT.name, build(Path(sys.argv[1]), Path(sys.argv[2])))
    print("Binary publication BLOCKED. See REDISTRIBUTION.md.")

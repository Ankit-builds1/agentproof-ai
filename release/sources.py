"""Verify the partial cache without extracting files or executing upstream build scripts."""

import hashlib
import io
import json
import re
import tarfile
from pathlib import Path
from urllib.parse import urljoin

from release.notices import DATA, digest


def sources(extra: bool = True) -> dict[str, str]:
    """Return logical source names and the content-addressed tar member for each."""
    mapping = json.loads((DATA / "source-map.json").read_bytes())
    refs: dict[str, str] = {}

    def add(key: str, url: str, row: dict[str, str]) -> None:
        algo = "sha512" if "sha512" in row else "sha256"
        value = row[algo]
        if (
            key in refs
            or not url.startswith("https://")
            or not re.fullmatch("[0-9a-f]{" + str(2 * hashlib.new(algo).digest_size) + "}", value)
        ):
            raise ValueError("Invalid source reference: " + key)
        refs[key] = algo + "/" + value

    for name, recipe in mapping["aports"].items():
        base = recipe["recipe"]
        add(name + "/APKBUILD", base, recipe)
        for key, info in recipe["inputs"].items():
            add(name + "/" + key, info.get("url", urljoin(base, key)), info)
    for group in ("sharp_libvips", "other_sources"):
        for key, info in mapping[group].items():
            add(group + "/" + key, info["url"], info)
    if extra:
        for key, info in json.loads((DATA / "additional-sources.json").read_bytes()).items():
            add("extra/" + key, info["url"], info)
    return refs


def metadata(extra: bool) -> dict[str, bytes]:
    names = ["source-map.json"]
    if extra:
        names.append("additional-sources.json")
    return {name: (DATA / name).read_bytes().replace(b"\r\n", b"\n") for name in names}


def verify_cache(path: Path, extra: bool = True) -> int:
    maps = metadata(extra)
    payload = set(sources(extra).values())
    missing = set(maps) | payload
    with tarfile.open(path, "r:") as archive:
        for member in archive:
            key = member.name
            if key not in missing or not member.isfile() or member.size > 512 * 1024**2:
                raise ValueError("Unexpected or duplicate cache member")
            stream = archive.extractfile(member)
            if stream is None:
                raise ValueError("Missing cache member")
            if key in maps:
                if member.size != len(maps[key]) or stream.read() != maps[key]:
                    raise ValueError("Cache map mismatch")
            else:
                algorithm, expected = key.split("/")
                check = hashlib.new(algorithm)
                while block := stream.read(1024 * 1024):
                    check.update(block)
                if check.hexdigest() != expected:
                    raise ValueError("Source hash mismatch")
            missing.remove(key)
    if missing:
        raise ValueError(f"Missing {len(missing)} cache entries")
    return len(payload)


def extend_cache(original: Path, additions: Path, output: Path) -> int:
    """Add SHA256-addressed local files. Preserve the original tar."""
    if output.exists():
        raise FileExistsError(output)
    verify_cache(original, False)
    with tarfile.open(original, "r:") as src, tarfile.open(output, "x:") as dest:

        def write(key: str, data: bytes) -> None:
            entry = tarfile.TarInfo(key)
            entry.size = len(data)
            dest.addfile(entry, io.BytesIO(data))

        for name, content in metadata(True).items():
            write(name, content)
        for name in sorted(set(sources().values())):
            if name in src.getnames():
                stream = src.extractfile(name)
                if stream is None:
                    raise ValueError("Missing payload")
                data = stream.read()
            else:
                data = (additions / name).read_bytes()
                if "sha256/" + digest(data) != name:
                    raise ValueError("Additional source mismatch")
            write(name, data)
    return verify_cache(output)

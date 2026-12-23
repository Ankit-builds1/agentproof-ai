"""Package reproducible review evidence. Integrity and publication are separate decisions."""

import argparse
import hashlib
import json
from collections import Counter
from pathlib import Path
from typing import Any
from zipfile import ZipFile

from release.notices import DATA, ROOT, bundle, digest, inventory, materials, validate
from release.sources import sources, verify_cache

OUTPUT = ROOT / ".artifacts/closure"
NAME = "AgentProof-compliance-review.zip"
SOURCE_SHA256 = "0b9433ac026754dc9066e4e946e6b343c5e55ad1197f81f42753605fbf98d59d"
EXTRAS = (
    "additional-sources.json",
    "runtime-evidence.json",
    "web-evidence.json",
    "rust-evidence.json",
    "RUST-SUPPLEMENT.txt",
    "alpine-grants.json",
    "wheel-comparison.json",
    "native-relink.md",
    "relocation/probe.sh",
    "relocation/native-inputs.json",
    "CLOSURE.md",
    "supplemental-components.json",
)
PRESENCE = {"present", "absent", "build-only", "unknown"}
# All gates are open in this candidate. No user-supplied flag or checksum waives them.
BLOCKERS = {
    "attribution": "Confirm bundled file selection, actual grants, notices and modifications.",
    "source": "Provide exact buildable corresponding source, toolchain and installation inputs.",
    "relink": "Supply and test the production static relink and applicable library replacements.",
    "access": "Verify recipient delivery, instructions and access for each distribution route.",
}
Row = dict[str, Any]


SUPPLEMENTAL = {
    10: "Alpine links utmps and skalibs (ISC) into busybox. Deliver their source with BusyBox.",
    44: "The earlier busybox has the same static code. Deliver its source for that layer too.",
    619: "Review FreeType's alternate terms, exceptions and credit requirements.",
    624: "Confirm Highway's BSD or Apache option and any file-specific exceptions.",
    634: "The libultrahdr LICENSE states both MIT and Apache 2.0. Reconcile the MIT summary.",
}


def actions(item: Row) -> dict[str, str]:
    duties = set(item["duties"])
    native = item["ecosystem"] == "libvips"
    source = "Check headers for additional duties. No source obligation inferred from notice alone."
    replacement = "No separate relinking requirement established. Check the actual combination."
    if duties & {"gpl", "lgpl", "gcc-exception"}:
        source = "Verify complete corresponding source, changes, build and installation inputs."
    if "mpl" in duties:
        source = "Match covered files and changes. Verify source access and recipient notices."
    if "lgpl" in duties or native:
        replacement = (
            "Verify library replacement or provide matching relinkable objects and scripts."
        )
    if "gcc-exception" in duties:
        replacement = "Check GCC runtime exception eligibility and library delivery separately."
    if "review" in duties and item["assessment"]["presence"] == "unknown":
        source = "Determine actual inclusion. " + source
    return {
        "source": source,
        "replacement": replacement,
        "modifications": "Compare upstream and delivered files. Retain required change notices, "
        "authors and dates. Confirm any patch and vendoring obligations.",
        "attribution": "Keep all cited grants and copyrights. Resolve selected terms and credits "
        "against the actual payload before delivery.",
    }


def missing_evidence(rows: list[Row], cache: bool) -> dict[str, Any]:
    """List concrete missing proofs for this review. A source hash cannot supply these."""
    return {
        "cache_missing": not cache,
        "unknown_inclusion": [
            r["id"] for r in rows if r.get("assessment", {}).get("presence") == "unknown"
        ],
        "grant_review": sorted(SUPPLEMENTAL),
        "source_review": [
            r["id"] for r in rows if set(r["duties"]) & {"gpl", "lgpl", "mpl", "gcc-exception"}
        ],
        "replacement_review": [
            r["id"] for r in rows if "lgpl" in r["duties"] or r["ecosystem"] == "libvips"
        ],
        "production_materials_missing": [
            "Original toolchain and installer inputs",
            "Final linked object inventory",
            "Matching application objects and library archives",
            "Modified full libvips test",
            "Recipient access test and delivery terms",
        ],
    }


def inputs() -> dict[str, bytes]:
    docs = materials()
    for name in EXTRAS:
        data = (DATA / name).read_bytes()
        docs[name] = data if name.endswith(".txt") else data.replace(b"\r\n", b"\n")
    docs["review-pins.json"] = (DATA / "review-pins.json").read_bytes().replace(b"\r\n", b"\n")
    return docs


def encoded(data: object) -> bytes:
    return (json.dumps(data, indent=2, sort_keys=True, ensure_ascii=False) + "\n").encode()


def check_grants(files: dict[str, bytes]) -> None:
    sharp = json.loads(files["source-map.json"])["sharp_libvips"]
    archives = json.loads(files["relocation/native-inputs.json"])["archives"]
    grants = list(json.loads(files["alpine-grants.json"]).values())
    if len(grants) != 14 or set(archives) != {k for k in sharp if not k.startswith("patch-")}:
        raise ValueError("Incomplete source grants")
    for key, record in archives.items():
        if record["sha256"] != sharp[key]["sha256"] or not record["notices"]:
            raise ValueError("Missing native notice or source")
        grants.extend(record["notices"])
    if len(grants) != 55 or any(
        not grant["text"].strip()
        or digest(grant["text"].encode(grant["encoding"])) != grant["sha256"]
        for grant in grants
    ):
        raise ValueError("Missing or altered license text")


def supplements(files: dict[str, bytes]) -> list[Row]:
    """Check components that the original inventory missed against their shipped notices."""
    rows: list[Row] = json.loads(files["supplemental-components.json"])["components"]
    parents = json.loads(files["components.json"])["components"]
    if [r["id"] for r in rows] != [f"S{n}" for n in range(1, 11)]:
        raise ValueError("Every supplemental component must keep its record")
    for row in rows:
        static = row["ecosystem"] == "alpine-static"
        parent = "busybox" if static else "next"
        if any(parents[i - 1]["name"] != parent for i in row["inside"]):
            raise ValueError(f"Wrong parent for {row['name']}")
        name, _, lines = row["notices"][0].partition(":")
        first, last = map(int, lines.split("-"))
        notice = b"\n".join(files[name].split(b"\n")[first - 1 : last]).decode()
        upstream = row["version"].rpartition("-r")[0] if static else row["version"]
        terms = (
            "http://www.apache.org/licenses/LICENSE-2.0"
            if row["license"] == "Apache-2.0"
            else "copyright notice and this permission notice"
        )
        extra = (row["source_sha256"], row["recipe"]) if static else ()
        for part in (
            f"{row['name']} {upstream} | {row['license']}",
            row["source"],
            row["credit"],
            terms,
            *extra,
        ):
            if part not in " ".join(notice.split()):
                raise ValueError(f"Incomplete notice for {row['name']}")
    return rows


def register(files: dict[str, bytes]) -> list[Row]:
    validate(files)
    check_grants(files)
    supplements(files)
    components = json.loads(files["components.json"])["components"]
    flags = {str(i) for i, r in enumerate(components, 1) if "review" in r["duties"]}
    observed: dict[str, Row] = {}
    for group in ("runtime", "rust", "web"):
        records = json.loads(files[group + "-evidence.json"])
        if observed.keys() & records.keys():
            raise ValueError("Duplicate assessment")
        observed.update(records)
    if len(components) != 639 or len(flags) != 316 or set(observed) != flags:
        raise ValueError("Incomplete flag review")
    # Keep one-based upstream record numbers stable across reports.
    result = []
    for i, component in enumerate(components, 1):
        if not component["source"].startswith("https://"):
            raise ValueError("Missing source reference")
        item = {"id": i, **component}
        if str(i) in flags:
            evidence = observed[str(i)]
            if evidence.get("presence") not in PRESENCE or any(
                not isinstance(evidence.get(field), str) or not evidence[field].strip()
                for field in ("evidence", "terms", "gap")
            ):
                raise ValueError(f"Incomplete assessment at row {i}")
            item["assessment"] = evidence
        item["actions"] = actions(item)
        if i in SUPPLEMENTAL:
            item["supplemental_issue"] = SUPPLEMENTAL[i]
        result.append(item)
    pins = json.loads(files["review-pins.json"])
    if pins != {k: digest(files[k]) for k in EXTRAS}:
        raise ValueError("Review changes to supporting materials")
    return result


def report(
    rows: list[Row], counts: dict[str, int], cache: bool, static: list[Row]
) -> tuple[bytes, bytes]:
    flagged = [r for r in rows if "assessment" in r]
    totals = Counter(r["assessment"]["presence"] for r in flagged)
    missing = missing_evidence(rows, cache)
    lines = [
        "# Publication review",
        "",
        "**BLOCKED for both Linux x86-64 images.** A presence finding is not a grant of rights.",
        "",
        f"{len(rows)} records. All {len(flagged)} original review flags retained.",
        "",
        " | ".join(f"{k} {totals[k]}" for k in sorted(totals)),
        "",
        f"Local inventory {counts['local']}. Demo inventory {counts['demo']}.",
        "Source cache verified against both maps." if cache else "Source cache not supplied.",
        "",
        "## Unresolved requirements",
        "",
        *["- " + s for s in BLOCKERS.values()],
        "",
        "Read CLOSURE.md, SOURCES.md and native-relink.md before handling these materials.",
        "Duty codes and recipient conditions are in REDISTRIBUTION.md. Numbers count from one.",
        "Packages in excluded.json left the images after this review. Their records are kept.",
        "",
        "## Additional findings outside the original flags",
        "",
        *[f"- Record {k} · {v}" for k, v in SUPPLEMENTAL.items()],
        "",
        "## Components missing from the package records",
        "",
        *[
            f"- {r['id']} · {r['name']} {r['version']} · {r['license']} · {r['source_duty']}"
            for r in static
        ],
        "",
        "## Missing production materials",
        "",
        *["- " + need for need in missing["production_materials_missing"]],
        "",
        "## Individual reviews",
    ]
    for row in flagged:
        fact = row["assessment"]
        lines.extend(
            [
                "",
                f"### {row['id']} · {row['name']} · {row['version']}",
                "",
                f"Both images · {fact['presence']} · {row['scope']}",
                "",
                fact["evidence"],
                "",
                fact["terms"],
                "",
                *["- " + task for task in row["actions"].values()],
                "",
                f"Review action · {fact['gap']}",
                "",
                "Notices · " + ", ".join(row["notices"]),
                "",
                "Duties · " + ", ".join(row["duties"]),
                "",
                f"[Source reference]({row['source']})",
            ]
        )
    summary = {
        "status": "BLOCKED",
        "gaps": BLOCKERS,
        "missing": missing,
        "review_flags": len(flagged),
        "observed": dict(totals),
        "image_counts": counts,
        "source_cache_verified": cache,
        "source_cache_complete": False,
        "records": rows,
        "supplemental_components": static,
    }
    return encoded(summary), ("\n".join(lines) + "\n").encode()


def verify_zip(path: Path, expected: dict[str, bytes], checksum: str) -> None:
    with path.open("rb") as stream:
        if hashlib.file_digest(stream, "sha256").hexdigest() != checksum:
            raise ValueError("Archive checksum mismatch")
    sums = "".join(f"{digest(data)}  {name}\n" for name, data in sorted(expected.items()))
    entries = {**expected, "SHA256SUMS": sums.encode()}
    with ZipFile(path) as archive:
        if sorted(archive.namelist()) != sorted(entries):
            raise ValueError("Unexpected or missing review archive entries")
        for key, data in entries.items():
            if archive.getinfo(key).file_size != len(data) or archive.read(key) != data:
                raise ValueError("Review member or checksum list mismatch")


def prepare(local: Path, demo: Path, cache: Path | None) -> dict[str, bytes]:
    files = inputs()
    rows = register(files)
    expected = validate(files)
    refs = sources()
    if len(refs) != 821 or len(set(refs.values())) != 728:
        raise ValueError("Reconcile the source manifests")
    files["source-index.json"] = encoded(refs)
    if cache is not None:
        with cache.open("rb") as stream:
            if hashlib.file_digest(stream, "sha256").hexdigest() != SOURCE_SHA256:
                raise ValueError("Source tar checksum mismatch")
        if verify_cache(cache) != 728:
            raise ValueError("Incomplete review cache")
    counts = {}
    for target, path in (("local", local), ("demo", demo)):
        scanned = inventory(path, target, expected)
        counts[target] = len(json.loads(scanned))
        files[target + "-inventory.json"] = scanned
    files["compliance.json"], files["compliance.md"] = report(
        rows, counts, cache is not None, supplements(files)
    )
    return files


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("local", type=Path)
    parser.add_argument("demo", type=Path)
    parser.add_argument("--cache", type=Path)
    parser.add_argument("--output", type=Path, default=OUTPUT)
    parser.add_argument("--verify", action="store_true", help="Check an existing ZIP and sidecar")
    parser.add_argument("--publication", action="store_true", help="Require publication clearance")
    args = parser.parse_args()
    files = prepare(args.local, args.demo, args.cache)
    folder: Path = args.output
    path = folder / NAME
    sidecar = folder / (NAME + ".sha256")
    reports = ("compliance.json", "compliance.md", "source-index.json")
    if not args.verify:
        checksum = bundle(files, path)
        sidecar.write_bytes(f"{checksum}  {NAME}\n".encode())
        for item in reports:
            (folder / item).write_bytes(files[item])
    for item in reports:
        if (folder / item).read_bytes() != files[item]:
            raise ValueError(f"Standalone report mismatch: {item}")
    checksum = sidecar.read_text()[:64]
    if sidecar.read_bytes() != f"{checksum}  {NAME}\n".encode():
        raise ValueError("Invalid checksum file")
    verify_zip(path, files, checksum)
    print("Verified", NAME, checksum)
    print("BLOCKED for local and demo. See compliance.md.")
    for key, need in BLOCKERS.items():
        print(key, need)
    # Closed by design until actual production evidence is reviewed and implemented.
    return 2 if args.publication else 0


if __name__ == "__main__":
    raise SystemExit(main())

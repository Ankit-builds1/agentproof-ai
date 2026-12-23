"""The static demo must hold only the pinned synthetic runs and public page files."""

import json
import shutil
from http.server import ThreadingHTTPServer
from pathlib import Path
from threading import Thread

import pytest
import yaml

from release import static_site as static

HTML = "<!doctype html><title>Demo</title>"


@pytest.fixture
def site(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    folder = tmp_path / "site"
    folder.mkdir()
    shutil.copytree(static.RECORDED, folder / "data")
    shutil.copyfile(static.NOTICES, folder / "third-party-notices.txt")
    (folder / "404.html").write_text(HTML + "missing", encoding="utf-8")
    for page in static.PAGES:
        target = folder / page.strip("/")
        target.mkdir(exist_ok=True)
        (target / "index.html").write_text(HTML + page, encoding="utf-8")
    monkeypatch.setattr(static, "MANIFEST", tmp_path / "SHA256SUMS")
    seal(folder)
    return folder


def seal(folder: Path) -> None:
    rows = static.hashes(folder).items()
    static.MANIFEST.write_text("".join(f"{h}  {n}\n" for n, h in rows), encoding="utf-8")


def test_the_recording_holds_only_the_two_pinned_synthetic_runs() -> None:
    names = static.recorded(static.RECORDED)
    assert len(names) == 6
    text = b"".join((static.RECORDED / name).read_bytes() for name in names)
    assert static.PRIVATE.search(text) is None
    runs = json.loads((static.RECORDED / "runs.json").read_bytes())["items"]
    assert {run["agent"]["revision"] for run in runs} == {"reference-2", "faulty-2"}


@pytest.mark.parametrize("change", ["score", "extra", "export"])
def test_a_changed_recording_is_rejected(change: str, tmp_path: Path) -> None:
    folder = tmp_path / "data"
    shutil.copytree(static.RECORDED, folder)
    path = next(folder.glob("evidence-*.json"))
    evidence = json.loads(path.read_bytes())
    if change == "extra":
        (folder / "run-private.json").write_text("{}", encoding="utf-8")
    elif change == "export":
        evidence["exportable"] = True
    else:
        evidence["decision"]["score_bps"] = 9999
    path.write_text(json.dumps(evidence), encoding="utf-8")
    with pytest.raises(ValueError):
        static.recorded(folder)


@pytest.mark.parametrize(
    ("name", "body"),
    [
        (".env", b"KEY=1"),
        ("server.py", b"print()"),
        ("image.tar", b"x"),
        ("app.js.map", b"{}"),
        ("run.json", b"{}"),
        ("app.js", b"//# sourceMappingURL=app.js.map"),
        ("app.js", b'const f="C:/Users/someone/trace"'),
        ("app.js", b'const f="/home/someone/trace"'),
        ("app.js", b"AGENTPROOF_API_TOKEN"),
        ("app.js", b"Traceback (most recent call last)"),
        ("app.js", b"\0binary"),
        ("app.woff2", b"MZ"),
        ("app.txt", b"someone@example.com"),
    ],
)
def test_private_or_unexpected_files_fail_even_when_sealed(
    site: Path, name: str, body: bytes
) -> None:
    (site / name).write_bytes(body)
    seal(site)
    with pytest.raises(ValueError):
        static.check(site)


def test_every_file_must_match_the_manifest(site: Path) -> None:
    assert static.check(site) == len(static.manifest())
    (site / "index.html").write_text(HTML + "changed", encoding="utf-8")
    with pytest.raises(ValueError, match="manifest"):
        static.check(site)
    seal(site)
    (site / "third-party-notices.txt").write_text("", encoding="utf-8")
    seal(site)
    with pytest.raises(ValueError, match="Notices"):
        static.check(site)


def test_the_published_branch_holds_files_only(site: Path, tmp_path: Path) -> None:
    static.publish(site, tmp_path / "branch")
    top = {path.name for path in (tmp_path / "branch").iterdir()}
    assert top == {"site", "render.yaml", "README.md", "SHA256SUMS", "LICENSE", ".gitattributes"}


def test_render_serves_files_without_installing_or_building() -> None:
    text = (static.STATIC / "render.yaml").read_text(encoding="utf-8")
    blueprint = yaml.safe_load(text)
    (service,) = blueprint["services"]
    assert set(blueprint) == {"previews", "services"}
    assert blueprint["previews"] == {"generation": "off"}
    assert service["runtime"] == "static" and service["autoDeployTrigger"] == "off"
    assert service["buildCommand"] == "true" and service["staticPublishPath"] == "./site"
    assert service["envVars"] == [{"key": "SKIP_INSTALL_DEPS", "value": "true"}]
    assert not {"dockerfilePath", "image", "startCommand", "disk", "plan"} & set(service)


def test_the_probe_accepts_an_exact_copy_and_reports_a_changed_one(site: Path) -> None:
    with ThreadingHTTPServer(("127.0.0.1", 0), static.handler(site)) as server:
        Thread(target=server.serve_forever, daemon=True).start()
        url = f"http://127.0.0.1:{server.server_port}"
        assert all(dict(static.probe(url)).values())
        (site / "index.html").write_text(HTML + "changed", encoding="utf-8")
        assert not dict(static.probe(url))["every page matches"]
        server.shutdown()

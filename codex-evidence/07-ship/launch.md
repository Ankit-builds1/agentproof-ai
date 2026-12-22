# 1.0.0 launch preparation · 22 December 2026 IST

The owner requested a distribution audit, a read-only Render handoff and a proposed release. Work began on `codex/v1-launch-preparation` after checking the clean synchronized [AP-08 merge](https://github.com/Ankit-builds1/agentproof-ai/commit/57816217c8865f3b1aa60754cbaebbe95a362476). The participant confirmed GPT-6.3 Astra with High reasoning for this work. Codex used repository inspection, parallel agents, upstream sources, local shell commands, browser automation and GitHub checks. This entry records preparation only. No tag, release, deployment or binary distribution is authorized.

## Distribution review

See the [component register](../../release/compliance/components.json), [binary checklist](../../release/compliance/REDISTRIBUTION.md) and [source retrieval notes](../../release/compliance/SOURCES.md). Two parallel agents traced notice ranges and fetched source inputs. One found that Node's consolidated license lacked the [nbytes MIT grant](https://github.com/nodejs/node/blob/v24.24.0/deps/nbytes/LICENSE). The dashboard notices now include the upstream file, checked against Git blob `83c1fb9f1d90c4b4859858aa3fbe161ce2440145`.

The 639 records include 40 installed APK entries, five earlier APK copies, 20 Python and 23 Node runtime packages plus 551 other build, nested, platform and runtime entries. The 316 review flags include alternative grants and uncertain inclusion. These are review tasks, not a count of violations. The source agent verified 483 inputs in a local partial cache. It tested the BusyBox example and external libvips loading on both AP-08 images. Full static relinking, exact build and wheel modification provenance and recipient access to source remain open. Binary publication is **blocked**.

## Verification

- Ran `uv sync --locked`, Ruff and mypy. The launch and automation subset passed all 40 tests. The Windows run of `uv run --locked python -m pytest -q --cov -rs` passed 262 tests with 88% coverage of `src/agentproof`. Two symlink tests skipped because this host could not create links. Starlette warned about the deprecated httpx test client. Checked 42 source files locally and 50 under Linux type settings. `uv run --locked python -m ci.reproduce` checked both [decision pins](../../ci/controls.py), reproduced the Faulty digest, matched the recorded example and rejected tampering. This local reproduction reported `isolated=false`.
- In `frontend`, type checking, 86 Vitest tests, the production build and all 10 development Playwright cases passed. The two packaged Playwright flows checked the full trusted-owner workflow and the separate demo. The initial local volume had no runs. The demo already had two.
- The Reference run passed at 100%. Faulty was blocked at 79.41% with seven nonpassing checks out of 34. The browser exercised trace inspection, comparison, export, import and replay. Both digests and the persisted local run IDs survived container recreation. The two demo IDs differed from the local ones.
- `python -m release.verify` checked the notice bytes, service permissions, loopback binding, health, Host and Origin restrictions, 20 dashboard and 16 backend write denials, SQLite write rejection after disabling `query_only`, missing and conflicting settings, competing owners, both child exit paths and graceful shutdown. The disposable demo used `RENDER=true`, port 10081, a simulated managed hostname, 512 MiB and half a CPU.
- Validated [render.yaml](../../render.yaml) against [Render's JSON schema](https://render.com/schema/render.yaml.json) using PyYAML and jsonschema. The [environment matrix and hosted acceptance plan](../../docs/launch/render.md) distinguish local verification from pending Render checks. The independent static reviewer found no blocker in startup, secret handling, read-only enforcement, health or routing. Actual ingress, probe latency and free-plan capacity remain untested.
- An independent inventory reviewer reproduced acceptance of a truncated register and empty source map. We added reviewed-file hashes and negative tests, and clarified Cairo's MPL 1.1 requirements. The archive check does not certify legal compliance.

## Rebuilt images and checksums

After adding the missing notice we ran `docker compose config -q`, `docker compose build --pull --no-cache` and `docker build --pull --no-cache -t ap08demo:verify .`. The [container workflow](../../.github/workflows/containers.yml) documents the disposable pair, browser tests, lifecycle verification and scanner options. The [Alpine comparison](launch-alpine.json) records the two local Docker IDs and the feed checksums. Rebuilding can change IDs and seed timestamps.

| Local check | Compose | Read-only demo |
| --- | ---: | ---: |
| Layers inspected | 18 | 17 |
| Browser static files checked for owner variable name | 50 | 50 |
| Package records including first-party manifests | 85 | 84 |
| Trivy vulnerability matches | 0 | 0 |
| Trivy secret matches | 0 | 0 |

The exported image configurations matched the respective Trivy scans. A separate layer check for environment files, key and credential filenames, report and database paths found only the expected demo snapshot. The public static files did not contain the owner variable name. We tested the [library replacement helper](../../release/compliance/relink.mjs) on both rebuilds. Both loaded an external copy of the same libvips, round-tripped a PNG pixel and rejected the internal fallback.

Trivy 0.77.0 warned that Alpine 3.25 was absent from its end-of-life table. For each image we also matched the installed APK origins to the [Alpine main](https://secdb.alpinelinux.org/v3.25/main.json) and [community](https://secdb.alpinelinux.org/v3.25/community.json) feeds and compared versions using `apk version -t`. No package fell below a listed fix in 237 comparisons per image. Only 24 of 40 package records had advisory entries. Embedded code, the ensurepip wheel and superseded layers can escape runtime scans. Zero matches do not prove the absence of vulnerabilities.

`python -m release.notices` generated the local 20-member review ZIP with SHA-256 `210f9dac2df1c53343cd6b8485975f38998e17b2cc2559f4cebddca7ba1ab8d1`. The independent reviewer verified its checksums and all 483 cached source inputs. The [rebuild instructions](../../release/compliance/REDISTRIBUTION.md#rebuild-the-review-archive) explain how to reproduce it. Raw scans, image archives and the partial source cache stay outside Git.

## Screenshots

These captures use only the two packaged fixtures. The last two show the local demo image.

[Local overview](launch-images/overview-desktop.png) · [Trace investigation](launch-images/trace-desktop.png) · [Comparison](launch-images/compare-desktop.png) · [Offline replay](launch-images/replay-desktop.png) · [Read-only demo](launch-images/demo.png) · [Sample report](launch-images/sample.png)

[Proposed tag, release notes and installation](../../docs/launch/README.md) · [Eight-stage evidence index](../README.md)

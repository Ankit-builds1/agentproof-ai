# Publication compliance review · 22 December 2026 IST

The owner requested a separate review of third-party redistribution for the two Linux x86-64 images. The participant confirmed GPT-6.3 Astra with High reasoning. The feature branch starts at [the reviewed head](https://github.com/Ankit-builds1/agentproof-ai/commit/89bc7dd402dc8c45866b02d3be9728abf2332c93) of [PR #13](https://github.com/Ankit-builds1/agentproof-ai/pull/13). The data and automation changes do not alter the Docker targets.

## Scope and decision

**Keep both images blocked for binary publication.** The [review guide](../../release/compliance/CLOSURE.md) records the source retrieval procedure, register semantics, evidence limitations and the questions for a qualified open-source licensing professional. Original records, notice files and source-map bytes remain unchanged. No source offer, public access service or product release has been established.

Parallel agents examined Rust, web assets and native libraries. The parent session checked Alpine packaging, Python, wheel and base-image inputs, assembled the source cache and added validation. Two independent agents checked the evidence and the resulting review package.

| Evidence | Observation |
| --- | --- |
| Original 639 records | All 316 review flags retained and assessed individually. Evidence supports 109 present, six build-only and three absent at checked paths. Inclusion of 198 remains unknown. |
| Source review | Reverified 483 original payloads. Two maps now cover 821 logical references backed by 728 distinct local files. These include possible build inputs, with gaps in provenance and production relinking. |
| Notices | Extracted 14 Alpine and 41 native source texts. Added Rust notices and lockfile findings. All 20 Python wheels matched the pins and the inspected image payloads. |
| Relink diagnostic | Changed libexif, linked the same diagnostic caller against the two static archives and checked both images. See [observed hashes and commands](../../release/compliance/native-relink.md). The production sharp library still needs a full relink. |
| Broad review | The first reviewer identified additional FreeType, Highway and libultrahdr terms. Supplemental findings reference original records 619, 624 and 634 without changing the source register. |
| Package review | The second reviewer checked 35 ZIP entries and the private source archive. We added regression tests and verification of the sibling reports, exact checksum file format and the outer tar digest following that review. |

## Local verification

- Ran `uv sync --locked`, Ruff lint and formatting checks, mypy on the Windows project and the Linux release code, and `uv run --locked python -m ci.reproduce`. Both fixture decisions matched, replay reproduced the Faulty digest, and tampering was rejected.
- The focused compliance, launch and automation suites passed all 54 cases. The [regression tests](../../tests/unit/test_compliance.py) exercise invalid grant text, missing or altered review data, mismatched inventories, invalid caches and tampered archives.
- The [review command](../../release/closure.py) verified 85 local and 84 demo scanner records. The cache-backed review ZIP SHA-256 was `4ffa020adfdda7006f0f646f367a55aca357a692cf1f43ec9e6362172cf7dbab`. The private partial source tar SHA-256 was `0b9433ac026754dc9066e4e946e6b343c5e55ad1197f81f42753605fbf98d59d`.
- With the private cache, `--verify --publication` returned 2. This is a deliberate stop for the reviewed candidate. The integrity workflow cannot determine legal sufficiency. Its CI report states that private source bytes were unavailable. Hosted job evidence belongs in the remediation PR.
- The full Windows suite passed 276 tests with 88% coverage. Two symlink tests skipped on this host. One test client deprecation warning remains.

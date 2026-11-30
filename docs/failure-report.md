# Portable failure report and offline replay

## Format v1

A UTF-8 JSON object with suffix `.agentproof.json` carries the entire replay input. Use a single bounded file with no archive extraction, remote URI resolution or plugin loading. Reject files over 16 MiB before decoding. Reject duplicate keys, unsupported versions, non-integer numeric values, integers outside the JCS exact range, invalid UTF-8, more than 32 structural levels, more than 20 cases or 1,000 events per case, and malformed digest or shape. A 16 MiB report can hold fewer than the theoretical maximum event count when payloads are large.

Use the same recursive value domain at admission, ingestion, export and replay. Values may be strings, booleans, null, safe integers, arrays or string-keyed objects. Reject JSON fractional and exponent-form number tokens even if the value would round to an integer. Bound integers to ±9,007,199,254,740,991. Check the original HTTP JSON tokens and Python SDK values before type coercion. Apply the contract to configuration, source facts and trace facts before hashing. If an adapter needs a decimal setting, define a scaled integer or validated decimal string and document its unit in the adapter schema.

| Field | Contents |
| --- | --- |
| `schema_version` | Integer `1`. Selects the format and parser. |
| `payload.manifest` | Agent key and version, adapter and tool schema revisions, projected config, suite key and revision with complete scenario expectations and source facts, policy key and revision with rules, `trace_schema_version` and `engine_version`. Run UUIDs and local paths stay outside canonical inputs. |
| `payload.trace` | Array `events` in suite/sequence order and `seal` with case event counts in suite order or null when missing. |
| `payload.expected_decision` | Stored normalized `Decision`, including findings and evidence references, the manifest digest and trace digest. |
| `payload_digest` | Lowercase `sha256:` digest of JCS-canonical bytes for the full envelope without `payload_digest`, including `schema_version`. |

Use RFC 8785 JCS for canonical bytes. SHA-256 of the canonical manifest and trace independently supplies the digests within the decision. Document the digest boundary so exporters and importers can reproduce it. A digest catches disagreement or damage. Anyone who can edit the file can also recompute it. The report is a reproducible evaluation input and carries no signed claim about who recorded the events. [RFC 8785](https://www.rfc-editor.org/rfc/rfc8785)

The exporter writes projected facts directly from the same serialized snapshot used for evaluation. It never attempts to redact an already-scored private field at import time. If a critical rule requires information outside the allowed projection, the result is incomplete or the export is unavailable. Write to a temporary sibling file and atomically rename after validation to avoid announcing a partial export.

Limit the canonical manifest to 256 KiB, recorded trace to 8 MiB and findings to 4 MiB. Count encoded event sizes plus delimiters and reserve bounded space for the seal and diagnostics. Stop capture and finalize as incomplete when a cap is reached. Preserve a representable prefix and stable diagnostics. Verify the final report fits 16 MiB and check stored digests before export. Bound string sizes and collection cardinality in the typed schemas.

## Replay

1. Read the local file under the format limits. Validate the envelope and require recognized engine and trace schema versions. Parse with resource limits and verify envelope, manifest and trace digests. Corrupt hashes or invalid schemas are typed errors.
2. Construct the same domain inputs used by evaluation. Run the registered local deterministic engine version. A valid trace shape missing required observations produces incomplete. Replay ignores provider and database environment variables. Verify offline behavior with these settings absent and network access disabled.
3. Compare the full normalized expected and computed decisions, including status, score, findings and references. A mismatch is a replay error and fails closed. The command returns the recomputed result only when the comparison succeeds. Audit output may display a caller-computed digest or verification status.

P0 ships one local engine version. An unsupported version requires the matching runnable release. Keep the bundle with the release identifier in reviewed fixture metadata to find that release. Exporting an earlier engine's report to a later engine is a compatibility test, with version upgrade work tracked separately.

## Recorded-failure regression

Promote only synthetic or explicitly cleared reports after checking all exported fields. Store reviewed bundles under `tests/fixtures/recorded/` with a version-controlled expectation for the original report digest, expected blocking status, and required case/rule outcome codes. The regression command first checks the original replay and pinned expectation. It also runs the current evaluator for the fixture contract and checks the same expectation. A version change requires compatible candidate execution or a reviewed conversion step with the original preserved. The regression check fails closed if the candidate cannot consume the fixture. A legitimate semantic change requires a reviewed fixture expectation change with the original report preserved.

Pin the historical runnable artifact digest and engine version in fixture metadata. If the candidate cannot run the historical engine, run the historical artifact separately offline before checking the candidate against the same snapshot and pinned expectation. An unavailable historical artifact or unsupported conversion blocks regression.

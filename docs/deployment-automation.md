# Deployment and automation

## Deployment

The [deployment strategy](deployment-strategy.md) describes local Compose packaging and the separate Render demonstration. The following release automation is planned. Keep the worker non-root and verify the loopback boundary before shipping.

Build pinned application images using lockfiles on a standard Linux GitHub-hosted runner. Tag with the exact commit and release version. Verify the release candidate using an empty database and clean process, then archive sanitized reports and release notes. Before upgrades snapshot SQLite while the app is stopped or through a database-safe backup. Roll back using a compatible prior image and its matching snapshot. Avoid automatic downgrade of a changed schema.

## Current CI architecture

The [quality automation guide](quality-automation.md) covers local reproduction, the report schema, artifact retention and failure recovery.

```mermaid
flowchart LR
    Trigger[PR, main push or manual dispatch] --> Python[Python quality and offline regression]
    Trigger --> Windows[Windows fixture lifecycle]
    Trigger --> Dashboard[Dashboard quality]
    Trigger --> Dependencies[Dependency audit]
    Trigger --> Secrets[Secret scan]
    Python --> Report[Quality report]
    Windows --> Report
    Dashboard --> Report
    Dependencies --> Report
    Secrets --> Report
    Report --> Files[Markdown summary and JSON artifact]
```

The [Quality workflow](../.github/workflows/quality.yml) keeps the fixture gate in the Python job. The reporting job reads bounded step outputs from all five jobs, without a second checkout of a different revision or a second execution of the tests. A failed or incomplete verification cannot authorize publication. The owner reviews the exact candidate and approves merges separately.

## Future release automation

Scheduled maintenance and candidate publication remain separate work. When packaging exists, build pinned images, scan them and record digests, then run the clean-volume smoke tests and replay from the reviewed candidate. Require owner approval for any new write permission or publication. See the [release checklist](verification.md#release-readiness).

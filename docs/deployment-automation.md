# Deployment and automation

## Deployment

The [deployment strategy](deployment-strategy.md) describes local Compose packaging and the separate Render demonstration. The [container workflow](../.github/workflows/containers.yml) runs on pull requests, main pushes and manual dispatch with read-only repository permissions. It starts the full product on a fresh volume and a separate synthetic image with a non-default port. Two browser scenarios exercise the packaged services. The second workflow does not rerun the full native suites.

After browser tests, the job verifies database recovery, checks both access boundaries and exercises process failures. It exports each image to a temporary tar and runs pinned Trivy offline after downloading its database. Only counts and high or critical identifiers are printed. A secret match, incomplete package inventory or high or critical vulnerability fails the job. Raw reports remain on the disposable runner. Before upgrades snapshot SQLite while the app is stopped or through a database-safe backup. Roll back using a compatible prior image and its matching snapshot. Avoid automatic downgrade of a changed schema.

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

Scheduled maintenance and candidate publication remain separate work. Before publication, record the digests of the exact approved release artifacts and verify the restore procedure. Require owner approval for any new write permission or publication. See the [release checklist](verification.md#release-readiness).

# Deployment and automation

## Deployment

The [deployment strategy](deployment-strategy.md) describes local Compose packaging and the separate Render demonstration. The following release automation is planned. Keep the worker non-root and verify the loopback boundary before shipping.

Build pinned application images using lockfiles on a standard Linux GitHub-hosted runner. Tag with the exact commit and release version. Verify the release candidate using an empty database and clean process, then archive sanitized reports and release notes. Before upgrades snapshot SQLite while the app is stopped or through a database-safe backup. Roll back using a compatible prior image and its matching snapshot. Avoid automatic downgrade of a changed schema.

## Workflow architecture

```mermaid
flowchart LR
    PR[Pull request] --> Quality[Lint, typing, tests, scans and docs]
    PR --> Replay[Fixture gate and offline regressions]
    Quality --> Review[Owner review and Codex review if enabled]
    Replay --> Review
    Schedule[Weekly schedule or manual dispatch] --> Replay
    Review --> Candidate[Tagged release candidate and image build]
    Candidate --> Smoke[Clean Compose smoke and report replay]
    Smoke --> Approval[Owner publication approval]
```

| When | Work and evidence |
| --- | --- |
| First tested slice | GitHub Actions on PR and main for Ruff, mypy, pytest, lockfile install, UI lint/build/type check when present, dependency scans and secret scanning. Use `contents: read`, concurrency cancellation by ref, locked dependencies and pinned action revisions. |
| First end-to-end gate | Require the passing control to return exit 0 and a matching JSON pass verdict. Run the faulty, incomplete and malformed controls independently with their expected statuses and findings. A blocking or errored release check skips deployment. Retain JUnit, coverage and sanitized reports in an always-run artifact step. |
| First feature PR | Verify Codex review is enabled for this repository. Request review on supported PRs and preserve real findings and fixes. Owner approves significant merges. |
| Evidence and docs | Validate internal links, evidence metadata and OpenAPI. Generate a stable index from explicit evidence entries and links actually returned by Git or Actions. Fail if required fields are missing at a declared milestone. |
| Stable regression suite | Weekly and manual regression workflows run pinned failure bundles and optional dependency checks. Eligible account scheduling may add a Codex maintenance summary. Keep deterministic CI independent of that account feature. |
| Release candidate | Build images from the exact candidate commit. Run the gate, offline regressions and clean smoke tests on those image digests. Attach commit, digests and check results to the dry-run release package. Publish the verified artifacts only via an owner-approved job. |

## Observed environment and required setup

The [Quality workflow](../.github/workflows/quality.yml) runs five jobs on pull requests and pushes to main. Python quality covers migrations, CLI controls and isolated replay. Windows fixture lifecycle verifies platform behavior. Dashboard quality runs the production build and browser tests against a disposable API. Dependency audit and Secret scan run separately. Scheduled CI and release jobs remain planned.

Add repository skills for gate regression triage and sanitized evidence capture after their workflows are exercised. Use a `SKILL.md` inside each `.agents/skills/<skill-name>/` directory. Add a release preparation skill when the release workflow is stable. Skills document exact validation commands and all approval points. [Codex skills](https://learn.chatgpt.com/docs/build-skills) · [Codex reviews](https://learn.chatgpt.com/docs/third-party/github) · [Actions secure use](https://docs.github.com/en/actions/reference/security/secure-use)

## Workflow implementation plan

| Workflow | Trigger and job sequence | Release condition or artifact |
| --- | --- | --- |
| `quality.yml` | PRs and main pushes install locked dependencies and run Python, Windows, dashboard, dependency and secret checks. | Verify all five jobs on the reviewed head. Inspect sanitized Python reports. |
| `gate.yml` | On pull requests and candidate commits, execute the synthetic controls, offline replay and recorded regressions. Keep negative controls in a distinct test job. | Release requires the passing control and matching regression outcomes. Publish the normalized reports and fixture revision metadata. |
| `regression.yml` | Weekly on the default branch and manual dispatch. Rerun the pinned suite, record time and replay match rate, and check selected dependencies. | Store the actual baseline comparison and flag drift. Use mock providers by default. A separately approved paid run requires secrets, an explicit budget and an owner-controlled environment. |
| `release.yml` | Prepare from an identified candidate commit. Build pinned images, produce a dependency inventory, scan the images, start clean Compose, wait for readiness, run the gate and offline replay, then prepare notes and evidence links. | Bind verification to the image digests. Preserve short-retention dry-run artifacts. Production publication uses a distinct owner-approved step. |

The evidence script will index only existing artifact URLs and explicit stage records. Run it in check mode on PRs and generate the release index from verified workflow results. Keep permissions read-only for routine checks. Any release write permissions are isolated to the approved publishing job.

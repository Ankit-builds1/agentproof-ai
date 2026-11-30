# Deployment and automation

## Deployment

Ship a Docker Compose runnable release with a Next.js service and single FastAPI worker. Run Alembic before readiness, bind published ports to loopback and mount the local data directory. The API consumes a locally supplied bearer token and validates built-in adapters and revisions at startup. The worker runs as a non-root user. The web service uses an internal network route to fetch read-only results. Public hosting is optional and requires a separate design and approval for any write surface.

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

GitHub Actions is enabled for the public repository. No workflow is installed. GitHub CLI, Node, uv and Docker Compose respond locally. The Docker Engine was unreachable during the check, so a local build and smoke run require a running engine. The Codex environment exposes a scheduling action and supports repository skills. Account scheduling and repository-specific Codex review access remain unverified. Confirm GitHub app access and repository code review settings before requesting a PR review. Scheduled CI, benchmark, evidence and release jobs still require implementation and successful runs.

Add repository skills for gate regression triage and sanitized evidence capture after their workflows are exercised. Use a `SKILL.md` inside each `.agents/skills/<skill-name>/` directory. Add a release preparation skill when the release workflow is stable. Skills document exact validation commands and all approval points. [Codex skills](https://learn.chatgpt.com/docs/build-skills) · [Codex reviews](https://learn.chatgpt.com/docs/third-party/github) · [Actions secure use](https://docs.github.com/en/actions/reference/security/secure-use)

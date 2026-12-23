# Merge and release plan

Updated on 23 December 2026, after the first merge. **Every open step below needs its own approval from the owner.**

## Done

[Pull request 18](https://github.com/Ankit-builds1/agentproof-ai/pull/18) was merged into `main` as `661df70` with the owner's approval. It brought the dashboard pages, the static demo source, the browser notices and the README. It published no image, package, tag or release. The images built from `main` no longer include sharp.

## Remaining work

The rest of the work from pull requests 13 to 17 is combined in one branch, `codex/main-compliance-records`. The branch is a normal merge of `main` and `codex/static-demo`, so it keeps all 33 original commits. It adds the compliance records, the container checks and the release documents.

| Pull request | Branch | What is not on `main` yet |
| --- | --- | --- |
| [13](https://github.com/Ankit-builds1/agentproof-ai/pull/13) | `codex/v1-launch-preparation` | Image notices, component register, launch documents, stricter container start-up |
| [14](https://github.com/Ankit-builds1/agentproof-ai/pull/14) | `codex/v1-compliance-remediation` | Source evidence and the publication gate |
| [15](https://github.com/Ankit-builds1/agentproof-ai/pull/15) | `codex/ap-11-public` | AP-09 to AP-11 reports, rc4 records, staged HTTPS check |
| [16](https://github.com/Ankit-builds1/agentproof-ai/pull/16) | `codex/hosted-demo` | Container demo assessment and readiness report |
| [17](https://github.com/Ankit-builds1/agentproof-ai/pull/17) | `codex/static-demo` | Corrections to the documents above and the steadier HTTPS test |

Do not merge 13 to 17 one by one. 13 conflicts with `main` in six files, and two of its tests fail even after those are resolved.

1. Confirm that all eight checks pass on the combined pull request and that it still has no conflicts.
2. Merge it with a **merge commit**. Squash or rebase would lose the original commits.
3. Check `main` again. GitHub should then show 13 as merged, because its commits are in `main`. 14 to 17 target other branches and stay open. Close them only after confirming that nothing unique is left.

Never force-push, bypass a check or push `codex/ap-11-controlled-rc`.

**Undo.** Revert the merge commit through a new pull request.

## Release steps, with separate approvals

None of these has been carried out. Do not start before the [external requirements](release-readiness.md#remaining-external-requirements) for the chosen route are met.

| Step | Before it | Check after it |
| --- | --- | --- |
| Annotated tag `v1.0.0` | `main` verified, tag name unused | Tag points to the approved commit |
| GitHub Release | Reviewer cleared route B. [Release text](../launch/README.md) links checked | Install from the tag in an empty folder |
| Container demo on Render | Reviewer cleared route A. [Render guide](../launch/render.md). Not needed for the [static demo](AGENTPROOF-LIVE-VERIFICATION.md), which is already live | Twelve hosted checks, then share the link |
| Container images | Reviewer cleared route C and the [source delivery](source-delivery-proposal.md). Source published first | Pulled digests equal the [rc4 manifest](rc4-manifest.json) |

On the release day, rerun the container workflow first. It rebuilds from pinned Alpine package versions, which Alpine can remove from its mirrors, and scans with a current vulnerability database. If a pin has gone or a fix is listed, make a new candidate. Do not change rc4.

# Merge and release plan

**Not authorized.** Every step below needs its own explicit approval from the owner. Nothing here has been carried out. Do not start before the [external requirements](release-readiness.md#remaining-external-requirements) for the chosen route are met.

## Pull requests

| PR | Branch | Merges into | Content |
| --- | --- | --- | --- |
| [#13](https://github.com/Ankit-builds1/agentproof-ai/pull/13) | `codex/v1-launch-preparation` | `main` | Launch preparation. Its image build still includes sharp |
| [#14](https://github.com/Ankit-builds1/agentproof-ai/pull/14) | `codex/v1-compliance-remediation` | #13's branch | Compliance evidence and gate. Its image build still includes sharp |
| [#15](https://github.com/Ankit-builds1/agentproof-ai/pull/15) | `codex/ap-11-public` | #14's branch | sharp removed, AP-11 evidence, rc4 |

## Order

Merge from the inside out: **#15, then #14, then #13.** `main` then changes once, straight to the reviewed files. Merging #13 first would put two versions on `main` whose images contain sharp.

A rehearsal in a throwaway clone found no conflicts. The final files on `main` were identical to #15, every reviewed commit was kept, and one revert restored the current `main`.

1. Record the approved head commit of #15 and confirm it equals the commit the reviewer assessed.
2. Confirm that all seven checks pass on that commit and that `git diff --stat 7b9406b HEAD` lists no file from rc4's build context. The full list is in the private rc4 folder.
3. Mark #15 ready and merge it with a **merge commit**. Squash or rebase would break the stack and the recorded commit IDs.
4. Wait for all seven checks on #14, then merge it the same way.
5. Wait for all seven checks on #13. The `main` ruleset requires five. Also require **Container build and security** and **Quality report**. Then merge.
6. Check that `git rev-parse main^{tree}` equals the tree of the approved #15 commit, and that all seven checks pass on `main`.

Never force-push, bypass a check or push `codex/ap-11-controlled-rc`.

**Undo.** Before a tag exists, revert the single merge of #13 through a new pull request.

## After the merge, with separate approvals

| Step | Before it | Check after it |
| --- | --- | --- |
| Annotated tag `v1.0.0` | `main` verified, tag name unused | Tag points to the approved commit |
| GitHub Release | Reviewer cleared route B. [Release text](../launch/README.md) links checked | Install from the tag in an empty folder |
| Container demo on Render | Reviewer cleared route A. [Render guide](../launch/render.md). Not needed for the [static demo](AGENTPROOF-LIVE-VERIFICATION.md), which is already live | Twelve hosted checks, then share the link |
| Container images | Reviewer cleared route C and the [source delivery](source-delivery-proposal.md). Source published first | Pulled digests equal the [rc4 manifest](rc4-manifest.json) |

On the release day, rerun the container workflow first. It rebuilds from pinned Alpine package versions, which Alpine can remove from its mirrors, and scans with a current vulnerability database. If a pin has gone or a fix is listed, make a new candidate. Do not change rc4.

The README says the tag is pending and binary redistribution is blocked. Update it in a separate change after the release, because it is part of the local image's build context.

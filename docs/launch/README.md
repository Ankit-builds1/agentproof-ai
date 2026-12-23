# AgentProof AI 1.0.0 launch checklist

**Candidate only.** The Python project and dashboard declare 1.0.0. The label in the sidebar identifies the application version. It does not establish the existence of a tag, release, registry image or public service. Nothing on this page authorizes publication.

The current candidate is rc4. Start with the [release-readiness report](../release/release-readiness.md), then follow the [merge and release plan](../release/merge-plan.md).

## Proposed annotated tag

Use `v1.0.0` on the exact approved, merged and verified `main` commit. Record its full SHA in the approval and confirm the tag name is unused. Proposed annotation follows.

> AgentProof AI 1.0.0
>
> Evaluate trusted support fixtures locally, inspect their recorded decisions and replay portable failure reports. The separate read-only demonstration contains synthetic data.

## GitHub Release draft

**AgentProof AI v1.0.0**

Run two support agents against the same versioned policy. Reference passes at 100%. Faulty scores 79.41% and the gate blocks it. Open Trace Explorer to see which recorded tool call explains a finding. Compare the two runs, then export the failure and reproduce the decision offline. These scores describe the packaged examples only.

- The CLI, local API, Python SDK and dashboard share the same Python evaluation logic.
- Local Docker Compose keeps history in a named volume. Use it on a trusted single-owner computer. Do not expose it on a public network or run untrusted adapters.
- The separate demo build displays a synthetic snapshot and a sample report. Execution, uploads and replay require the local installation.
- Neither image includes sharp or libvips. Containers start faster because Python bytecode is prepared during the build.

Known limits: Linux x86-64 images only, one trusted owner per installation, and synthetic support fixtures only. Image builds are not bit-for-bit reproducible.

### Install from source

After the release is published, install Git and Docker with Compose on a Linux x86-64 host or use Docker Desktop with Linux containers. In a new directory run

```sh
git clone --branch v1.0.0 --depth 1 https://github.com/Ankit-builds1/agentproof-ai.git
cd agentproof-ai
docker compose config -q
docker compose up --build -d --wait
```

Open [the local dashboard](http://127.0.0.1:3000). Select **New run** and confirm Reference, then Faulty. Stop with `docker compose down` to keep history. Building requires network access to the pinned package and base image sources. See the [installation guide](../ap-08-release.md) for port changes, storage and troubleshooting.

Original code uses Apache-2.0. See the [third-party notices and conditions](../../release/compliance/REDISTRIBUTION.md). This draft release text includes no prebuilt images or hosted demo URL. The [static demo](https://agentproof-demo.onrender.com) is live separately.

## Maintainer verification before publication

For candidate testing today use `docker compose up --build` from the reviewed checkout. The draft clone command depends on a future tag. At publication, convert relative links in the release body to absolute links to the approved tag and test them.

- [ ] Resolve independent findings and review the [launch evidence](../../codex-evidence/07-ship/launch.md). Confirm the exact PR head, approvals, all five protected checks, Quality report, Container build and security, zero unresolved threads and a clean merge state. Obtain explicit merge approval.
- [ ] After merge, verify clean synchronized `main`, all seven jobs against the merge and the report's source and tested revisions. Repeat [the local and demo smoke checks](../ap-08-release.md) and verify the [decision pins](../../ci/controls.py). Preserve new digests and screenshots separately from this candidate.
- [ ] Review source-only distribution permissions, version labels, lockfiles, notices, changes and security support. Verify the repository archive and all links. Resolve applicable blockers before requesting separate approval to create the annotated tag. Verify the resulting tag targets the approved SHA.
- [ ] Complete [the image checklist](../../release/compliance/REDISTRIBUTION.md#binary-release-checklist-and-unresolved-work) separately for each platform and image. **Binary publication is blocked.** Use only the digests in the [rc4 manifest](../release/rc4-manifest.json), never an image from the [historical register](../release/image-register.json). Follow the [source delivery proposal](../release/source-delivery-proposal.md) once a reviewer has approved it. Exclude Docker layers, private scans, local source caches, credentials, databases and raw traces from the release. Obtain separate authorization for any registry push or other binary distribution.
- [x] Publish the static demo with the owner's approval. See the [live verification report](../release/AGENTPROOF-LIVE-VERIFICATION.md).
- [ ] Obtain separate approval for a container deployment on Render. Follow the [environment matrix and twelve hosted acceptance checks](render.md) before requesting permission to publicize a URL. Never substitute the local target.
- [ ] Before publishing the GitHub Release, verify the tag, release text, links, approved assets and checksums. Obtain separate publication approval. Confirm installation from the published source in an empty workspace.
- [ ] Review the [eight-stage competition evidence index](../../codex-evidence/README.md) and [candidate screenshots](../../codex-evidence/07-ship/launch.md#screenshots) for privacy and accuracy. Submit only with separate authorization.

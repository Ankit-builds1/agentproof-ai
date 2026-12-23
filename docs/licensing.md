# Licensing

The owner approved Apache-2.0 for AgentProof AI's original work. The root [LICENSE](../LICENSE) is the Apache Software Foundation's published text. Licenses for third-party code, container layers, data and model weights remain with those components. [Apache licensing FAQ](https://www.apache.org/foundation/license-faq.html)

## AP-08 packaging

The [Dockerfile](../Dockerfile) pins the Python and Node Alpine images and the uv build tool by digest. The Python and dashboard dependency sources are [uv.lock](../uv.lock) and [package-lock.json](../frontend/package-lock.json). Runtime images contain the Python environment, the Node executable, the standalone dashboard and bundled fonts. The demo contains generated projections of the two original synthetic fixtures. No pretrained weights, external datasets or provider SDK credentials are needed.

Keep the original Apache license and upstream notices. The image scan checks package presence and security findings. It does not establish redistribution rights. Before publication, inventory the final images and browser assets, verify license texts and source obligations for Alpine packages, Python libraries, Node and bundled JavaScript, and include the Manrope and JetBrains Mono font notices. Image redistribution still requires that review.

## Planned dependency review

This is a first-party source review of planned direct dependencies. The AP-01 lockfile pins the registry packages. The release inventory will cover the final transitive dependencies and distributed artifacts. The licenses below present no identified conflict with Apache-2.0 for AgentProof code, subject to the obligations of the artifacts actually shipped.

| Planned component | Upstream license at review |
| --- | --- |
| FastAPI, Pydantic, SQLAlchemy and Alembic | MIT. [FastAPI](https://github.com/fastapi/fastapi/blob/master/LICENSE) · [Pydantic](https://github.com/pydantic/pydantic/blob/main/LICENSE) · [SQLAlchemy](https://github.com/sqlalchemy/sqlalchemy/blob/main/LICENSE) · [Alembic](https://github.com/sqlalchemy/alembic/blob/main/LICENSE) |
| SQLite core | Public domain. Check the terms for bundled extensions. [SQLite](https://sqlite.org/copyright.html) |
| rfc8785 | Apache-2.0. Check the pinned wheel and preserve its license on distribution. [Package metadata](https://pypi.org/project/rfc8785/) |
| Next.js, React and Tailwind CSS | MIT. [Next.js](https://github.com/vercel/next.js/blob/canary/license.md) · [React](https://github.com/facebook/react/blob/main/LICENSE) · [Tailwind CSS](https://github.com/tailwindlabs/tailwindcss/blob/main/LICENSE) |
| AP-06.1 direct npm dependencies | The [lockfile](../frontend/package-lock.json) records exact versions and package integrity. Radix Dialog, server-only, Vitest, Testing Library, jsdom, PostCSS, the Tailwind plugin and type definitions declare MIT. Lucide React declares ISC. The Manrope and JetBrains Mono font packages declare OFL-1.1. Retain the installed license and copyright notices for icons and fonts when redistributing the web build. |
| AP-06.6 browser tests | `axe-core` 4.14.1 declares MPL-2.0 in the npm lockfile. Playwright injects the installed script only during tests. Keep it out of the application bundle and review source and notice obligations before distributing test tooling. |
| pytest | MIT. [pytest](https://github.com/pytest-dev/pytest/blob/main/LICENSE) |
| AP-07 contract tests | jsonschema 4.26.0 and PyYAML 6.0.4 declare MIT in installed distribution metadata. Both were already locked as transitive development dependencies. |
| Development toolchain | Ruff and mypy publish MIT terms for their project code. uv offers MIT or Apache-2.0. Keep any bundled third-party notices. [Ruff](https://github.com/astral-sh/ruff#license) · [mypy](https://github.com/python/mypy/blob/master/LICENSE) · [uv](https://github.com/astral-sh/uv#license) |
| TypeScript, Playwright and Compose | Apache-2.0. Review Playwright browser binaries and desktop tooling separately. [TypeScript](https://github.com/microsoft/TypeScript/blob/main/LICENSE.txt) · [Playwright](https://github.com/microsoft/playwright/blob/main/LICENSE) · [Compose](https://github.com/docker/compose/blob/main/LICENSE) |
| LangGraph and Z3 candidates | MIT. Review hosted offerings independently. [LangGraph](https://github.com/langchain-ai/langgraph/blob/main/LICENSE) · [Z3](https://github.com/Z3Prover/z3/blob/master/LICENSE.txt) |
| Qdrant and Transformers candidates | Apache-2.0. A library license does not grant redistribution rights for weights. [Qdrant](https://github.com/qdrant/qdrant/blob/master/LICENSE) · [Transformers](https://github.com/huggingface/transformers/blob/main/LICENSE) |
| scikit-learn and PyTorch candidates | BSD-3-Clause for project code. Check bundled PyTorch components and their notices. [scikit-learn](https://github.com/scikit-learn/scikit-learn/blob/main/COPYING) · [PyTorch](https://github.com/pytorch/pytorch/blob/main/LICENSE) |

Pin versions and image digests when implementing. Before release, inventory direct and transitive packages, base images and OS packages, fonts, browser binaries and redistributed assets. Verify actual packaged licenses and preserve required license texts, attribution and applicable NOTICE entries. Escalate unknown or conflicting terms to the owner before inclusion.

## Candidate image review

The [compliance review](../release/compliance/CLOSURE.md) retains every original flag and records source gaps, evidence and remaining decisions. See the [verification record](../codex-evidence/07-ship/compliance.md) for local results and package hashes.

See the [component register](../release/compliance/components.json), [obligations and publication checklist](../release/compliance/REDISTRIBUTION.md) and [source and replacement guide](../release/compliance/SOURCES.md). The notice archive is a review aid. Binary publication for both targets remains blocked.

The [AP-11 report](ap-11-controlled-rebuild-compliance.md) covers the rebuilt candidate without sharp, the reconciled inventory and the [brief for the licensing reviewer](release/licensing-review-brief.md). The [release-readiness report](release/release-readiness.md) lists what is still required.

## Dataset and model acceptance

Use project-authored synthetic fixtures for P0. Before adding any other dataset, embedding or pretrained weight, record the exact artifact revision, origin, license text, upstream data terms where relevant, permitted uses and redistribution rights. Keep data cards or model cards with the approved inventory. Review whether cached embeddings, derived artifacts and public benchmark disclosures are permitted. If redistribution is prohibited but local use is permitted, keep the asset out of source, images and release bundles and use an owner-supplied path only after review. Exclude assets with unclear rights. Provider API access and credit eligibility are separate from permission to publish data or outputs. [Hugging Face repository license guidance](https://huggingface.co/docs/hub/repositories-licenses)

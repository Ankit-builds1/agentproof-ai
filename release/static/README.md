# AgentProof AI demo files

This branch holds the finished files of the read-only demo and nothing else. It has no server program, container, database or package list.

- `site/` is the website. It shows two recorded runs of a synthetic support agent.
- `SHA256SUMS` lists every file in `site/`.
- `render.yaml` tells a static host to serve `site/` as it is.
- `site/third-party-notices.txt` has the licences and notices for the third-party code and fonts in these files.

Do not edit these files here. They are built from the [`codex/static-demo`](https://github.com/Ankit-builds1/agentproof-ai/tree/codex/static-demo) branch, and a GitHub check builds them again and compares every file.

AgentProof AI's own code is licensed under Apache-2.0. The text is in `LICENSE`.

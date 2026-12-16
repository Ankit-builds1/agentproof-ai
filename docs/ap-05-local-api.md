# AP-05 local API and Python SDK

Migrate the database before serving. Set `AGENTPROOF_API_TOKEN` in your local environment to a strong bearer token, and optionally set `AGENTPROOF_DATABASE_URL` to a file-backed SQLite URL. The server uses one worker on `127.0.0.1:8000`.

```text
uv sync --locked
uv run --locked python -m alembic upgrade head
uv run --locked python -m agentproof.api.main
```

`GET /healthz` and `GET /readyz` expose liveness and readiness. Every versioned route requires the owner bearer. See the [OpenAPI contract](openapi.yaml) for request and response schemas.

The server registers the two packaged support versions and their suite and policy on startup. The SDK can also register agent identities and versions using the installed support adapter and approved configuration. The API reserves runs in SQLite before returning 202. Poll the run ID returned in the response. Retrying the same request key and inputs returns the original run, including its persisted decision after completion. An interrupted reservation is recovered as abandoned on restart.

```python
import os
from uuid import uuid4

from agentproof.domain.contracts import RunRequest
from agentproof.sdk import AgentProofClient

client = AgentProofClient("http://127.0.0.1:8000", os.environ["AGENTPROOF_API_TOKEN"])
catalog = client.get_catalog()
agent = next(item for item in catalog.agent_versions if item.revision == "faulty-2")
suite = next(item for item in catalog.suite_revisions if item.revision == "2")
policy = next(item for item in catalog.policy_revisions if item.revision == "2")
run = client.start_run(
    RunRequest(
        request_key=uuid4(),
        agent_version_id=agent.id,
        suite_revision_id=suite.id,
        policy_revision_id=policy.id,
    )
)
print(run.id)
```

Read the run through `client.get_run(run.id)` to obtain its terminal state and decision. Context and event pages connect findings to the pinned sources and redacted observations. The API permits portable exports for finalized blocked or incomplete runs with the exact packaged manifest, which keeps locally registered identifiers out of shared bundles. A passing run or a run without verified decision evidence has no failure report.

```text
uv run --locked agentproof export --run RUN_UUID --out failure.agentproof.json
uv run --locked agentproof replay failure.agentproof.json --json
```

API and CLI runs share the deterministic evaluator. Tests compare full decision bytes for both packaged profiles and the complete portable report bytes for the faulty profile.

To import a report through the local API, post its JSON bytes to `/v1/reports/replay`. For metadata only, use `/v1/reports/inspect`. The SDK methods are `client.replay_report(raw)` and `client.inspect_report(raw)`. The service verifies and recomputes the report in memory without creating a run, re-executing the fixture or contacting another service. The body limit is 16 MiB, and the local server admits one report verification at a time.

```sh
curl --fail-with-body http://127.0.0.1:8000/readyz
curl --fail-with-body http://127.0.0.1:8000/v1/reports/replay \
  -H "Authorization: Bearer $AGENTPROOF_API_TOKEN" \
  -H 'Content-Type: application/json' --data-binary @failure.agentproof.json
```

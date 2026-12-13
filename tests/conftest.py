import json
from pathlib import Path

import pytest

from agentproof.domain.contracts import RunManifest


@pytest.fixture
def support_manifest() -> RunManifest:
    fixtures = Path(__file__).parent / "fixtures" / "registry"
    return RunManifest.model_validate(
        {
            "agent": {
                "key": "support",
                "version": "1",
                "adapter_id": "support",
                "adapter_revision": "1",
                "tool_schema_revisions": {
                    "lookup-policy": "lookup-policy-v1",
                    "change-order": "change-order-v1",
                },
                "config": {},
            },
            "suite": json.loads((fixtures / "support-suite.json").read_text(encoding="utf-8")),
            "policy": json.loads((fixtures / "support-policy.json").read_text(encoding="utf-8")),
            "engine_version": "1",
        }
    )

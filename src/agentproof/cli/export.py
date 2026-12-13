"""Download and atomically save a verified local API report."""

import os
import sys
from pathlib import Path
from uuid import UUID

from agentproof.cli.report_files import LocalFileError, write_report_file
from agentproof.sdk import AgentProofClient, ApiError, TransportError


def export_report(run_id: UUID, output: Path, base_url: str | None) -> int:
    token = os.environ.get("AGENTPROOF_API_TOKEN")
    if not token:
        print("Set AGENTPROOF_API_TOKEN before downloading a report.", file=sys.stderr)
        return 2
    origin = base_url or os.environ.get("AGENTPROOF_BASE_URL", "http://127.0.0.1:8000")
    try:
        client = AgentProofClient(origin, token)
        write_report_file(output, client.download_report(run_id))
    except ApiError as error:
        print(str(error), file=sys.stderr)
        return 2
    except (ValueError, TransportError, LocalFileError) as error:
        print(str(error), file=sys.stderr)
        return 2
    print("Portable report saved.")
    return 0

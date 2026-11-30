"""Stable errors for callers of the domain and registry."""


class AgentProofError(Exception):
    code = "agentproof_error"


class InvalidInput(AgentProofError, ValueError):
    code = "invalid_input"


class Conflict(AgentProofError):
    code = "request_conflict"


class NotFound(AgentProofError):
    code = "not_found"


class StorageUnavailable(AgentProofError):
    code = "storage_unavailable"

from __future__ import annotations


class ToolRejected(Exception):
    def __init__(self, reason: str, status: int, *, code: str = "MCP_TOOL_REJECTED") -> None:
        self.reason = reason
        self.status = status
        self.code = code
        super().__init__(reason)
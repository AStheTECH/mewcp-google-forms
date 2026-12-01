"""Schema package — base classes are re-exported; group modules import from _base."""

from . import forms, responses
from ._base import ToolError, ToolResult

__all__ = ["ToolError", "ToolResult", "forms", "responses"]

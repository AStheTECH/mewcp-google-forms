"""MewCP Google Forms tool registration."""

from fastmcp import FastMCP

from .forms_tools import register_forms_tools
from .responses_tools import register_responses_tools


def register_tools(mcp: FastMCP) -> None:
    register_forms_tools(mcp)
    register_responses_tools(mcp)

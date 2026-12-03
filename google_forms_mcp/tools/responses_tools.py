"""Responses group: get_response, list_responses"""

import logging
from urllib.parse import quote

from fastmcp import FastMCP
from mcp.types import ToolAnnotations
from pydantic import Field

from .. import service
from ..config import CONNECT_TIMEOUT, READ_TIMEOUT
from ..logging_utils import ToolLogger
from ..schemas.responses import (
    GetResponseData,
    GetResponseResult,
    ResponseListData,
    ResponseListResult,
)
from ._helpers import _err, _handle_request_exc, _upstream_err

logger = logging.getLogger("google-forms-mcp.tools.responses")

_TIMEOUT = (CONNECT_TIMEOUT, READ_TIMEOUT)


def register_responses_tools(mcp: FastMCP) -> None:

    @mcp.tool(
        name="get_response",
        description=(
            "Returns one response submitted to a form, with its answers keyed by questionId. "
            "The response_id comes from list_responses and question IDs come from get_form. "
            "In a quiz, a wrong or ungraded answer has an empty grade object and a score of 0 is not shown: an answer's grade holds score and correct only when the score is above 0, and totalScore is missing or null when the total is 0, so treat a missing grade or totalScore as 0 and not as an error."
        ),
        annotations=ToolAnnotations(readOnlyHint=True, destructiveHint=False, openWorldHint=True),
    )
    def get_response(
        form_id: str = Field(description="The form ID."),
        response_id: str = Field(description="The response ID within the form, from list_responses."),
    ) -> GetResponseResult:
        tlog = ToolLogger(logger, "get_response")

        if not form_id or not form_id.strip():
            return _err(GetResponseResult, tlog, "VALIDATION_ERROR", "form_id must not be empty", 400)
        if not response_id or not response_id.strip():
            return _err(GetResponseResult, tlog, "VALIDATION_ERROR", "response_id must not be empty", 400)

        try:
            data, status, retry_after = service.api_request(
                "GET",
                f"/v1/forms/{quote(form_id.strip(), safe='')}/responses/{quote(response_id.strip(), safe='')}",
                timeout=_TIMEOUT,
            )
            if 200 <= status < 300:
                tlog.success()
                return GetResponseResult(success=True, statusCode=status, data=GetResponseData(**data))
            return _upstream_err(GetResponseResult, tlog, status, data, retry_after)
        except Exception as exc:
            return _handle_request_exc(GetResponseResult, tlog, exc)

    @mcp.tool(
        name="list_responses",
        description=(
            "Lists a form's responses, with optional timestamp filtering and pagination via nextPageToken. "
            "The filter supports only 'timestamp > N' or 'timestamp >= N' (N in RFC3339 UTC Zulu format), "
            "with no upper bound and no other field; timestamp is compared with each response's "
            "lastSubmittedTime. List items do not include formId, and when a "
            "page_token is passed the form and filter must match the original request. "
            "In a quiz, a wrong or ungraded answer has an empty grade object and a score of 0 is not shown: an answer's grade holds score and correct only when the score is above 0, and totalScore is missing or null when the total is 0, so treat a missing grade or totalScore as 0 and not as an error."
        ),
        annotations=ToolAnnotations(readOnlyHint=True, destructiveHint=False, openWorldHint=True),
    )
    def list_responses(
        form_id: str = Field(description="ID of the form whose responses to list."),
        filter: str | None = Field(
            default=None,
            description=(
                "Which responses to return. Only 'timestamp > N' (submitted after, not at, N) and "
                "'timestamp >= N' (submitted at and after N) are supported, with N in RFC3339 UTC Zulu "
                "format, e.g. \"2014-10-02T15:01:23Z\" or \"2014-10-02T15:01:23.045123456Z\". "
                "Omit to return all responses."
            ),
        ),
        page_size: int | None = Field(
            default=None,
            description=(
                "Maximum number of responses to return; the service may return fewer. "
                "If omitted or zero, at most 5000 responses are returned."
            ),
        ),
        page_token: str | None = Field(
            default=None,
            description=(
                "Page token from nextPageToken of a previous list response. The form and the filter "
                "value must be the same as for the original request. Omit for the first page."
            ),
        ),
    ) -> ResponseListResult:
        tlog = ToolLogger(logger, "list_responses")

        if not form_id or not form_id.strip():
            return _err(ResponseListResult, tlog, "VALIDATION_ERROR", "form_id must not be empty", 400)
        if page_size is not None and page_size < 0:
            return _err(ResponseListResult, tlog, "VALIDATION_ERROR", "page_size must not be negative", 400)

        params: dict = {}
        if filter:
            params["filter"] = filter
        if page_size is not None:
            params["pageSize"] = page_size
        if page_token:
            params["pageToken"] = page_token

        try:
            data, status, retry_after = service.api_request(
                "GET", f"/v1/forms/{quote(form_id.strip(), safe='')}/responses",
                params=params or None, timeout=_TIMEOUT,
            )
            if 200 <= status < 300:
                tlog.success()
                return ResponseListResult(success=True, statusCode=status, data=ResponseListData(**data))
            return _upstream_err(ResponseListResult, tlog, status, data, retry_after)
        except Exception as exc:
            return _handle_request_exc(ResponseListResult, tlog, exc)

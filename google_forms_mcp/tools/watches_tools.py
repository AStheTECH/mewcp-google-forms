"""Watches group: create_watch, list_watches, renew_watch, delete_watch"""

import logging
from typing import Any
from urllib.parse import quote

from fastmcp import FastMCP
from mcp.types import ToolAnnotations
from pydantic import Field

from .. import service
from ..config import CONNECT_TIMEOUT, READ_TIMEOUT
from ..logging_utils import ToolLogger
from ..schemas.watches import (
    CreateWatchData,
    CreateWatchResult,
    DeleteWatchData,
    DeleteWatchResult,
    RenewWatchData,
    RenewWatchResult,
    Watch,
    WatchListData,
    WatchListResult,
)
from ._helpers import _err, _handle_request_exc, _upstream_err

logger = logging.getLogger("google-forms-mcp.tools.watches")

_TIMEOUT = (CONNECT_TIMEOUT, READ_TIMEOUT)

_EVENT_TYPES = ("SCHEMA", "RESPONSES")


def register_watches_tools(mcp: FastMCP) -> None:

    @mcp.tool(
        name="create_watch",
        description=(
            "Creates a watch that publishes a notification to a Cloud Pub/Sub topic when a form's "
            "content or settings (SCHEMA) or submitted responses (RESPONSES) change, and returns the "
            "Watch with its id, state and expireTime. The watch expires after seven days unless "
            "renewed with renew_watch. Notifications carry only the formId, watchId and eventType, so "
            "call get_form or list_responses afterwards to fetch the data. This server cannot receive "
            "the notifications: they go only to the topic. The topic must already exist, grant publish "
            "permission to forms-notifications@system.gserviceaccount.com, and be owned by the project "
            "that owns the OAuth client of this connection, so a topic in a different project is rejected."
        ),
        annotations=ToolAnnotations(readOnlyHint=False, destructiveHint=False, openWorldHint=True),
    )
    def create_watch(
        form_id: str = Field(description="The ID of the form to watch."),
        topic_name: str = Field(
            description=(
                "Fully qualified Pub/Sub topic name, e.g. projects/<project-id>/topics/<topic-id>. "
                "The topic must already exist and be owned by the project of the connection's OAuth client."
            ),
        ),
        event_type: str = Field(
            description=(
                "Which event to watch: exactly SCHEMA for changes to form content and settings, "
                "or RESPONSES for submitted responses."
            ),
        ),
        watch_id: str | None = Field(
            default=None,
            description=(
                "ID for the watch: 4-63 characters, lowercase letters, digits and hyphens, and not "
                "already in use. Omit to have one generated."
            ),
        ),
    ) -> CreateWatchResult:
        tlog = ToolLogger(logger, "create_watch")

        if not form_id or not form_id.strip():
            return _err(CreateWatchResult, tlog, "VALIDATION_ERROR", "form_id must not be empty", 400)
        if not topic_name or not topic_name.strip():
            return _err(CreateWatchResult, tlog, "VALIDATION_ERROR", "topic_name must not be empty", 400)
        if event_type not in _EVENT_TYPES:
            return _err(
                CreateWatchResult, tlog, "VALIDATION_ERROR",
                "event_type must be SCHEMA or RESPONSES", 400,
            )

        body: dict[str, Any] = {
            "watch": {"target": {"topic": {"topicName": topic_name.strip()}}, "eventType": event_type},
        }
        if watch_id is not None:
            body["watchId"] = watch_id

        try:
            data, status, retry_after = service.api_request(
                "POST", f"/v1/forms/{quote(form_id.strip(), safe='')}/watches",
                body=body, timeout=_TIMEOUT,
            )
            if 200 <= status < 300:
                tlog.success()
                return CreateWatchResult(success=True, statusCode=status, data=CreateWatchData(**data))
            return _upstream_err(CreateWatchResult, tlog, status, data, retry_after)
        except Exception as exc:
            return _handle_request_exc(CreateWatchResult, tlog, exc)

    @mcp.tool(
        name="list_watches",
        description=(
            "Lists the watches owned by the invoking project on a form and returns each watch's id, "
            "eventType, state, errorType and expireTime. It is the only way to read a watch back, as "
            "there is no get-by-id; the id feeds renew_watch and delete_watch. A SUSPENDED state with "
            "an errorType means notifications have stopped. Results are not paginated."
        ),
        annotations=ToolAnnotations(readOnlyHint=True, destructiveHint=False, openWorldHint=True),
    )
    def list_watches(
        form_id: str = Field(description="The ID of the form whose watches to list."),
    ) -> WatchListResult:
        tlog = ToolLogger(logger, "list_watches")

        if not form_id or not form_id.strip():
            return _err(WatchListResult, tlog, "VALIDATION_ERROR", "form_id must not be empty", 400)

        try:
            data, status, retry_after = service.api_request(
                "GET", f"/v1/forms/{quote(form_id.strip(), safe='')}/watches", timeout=_TIMEOUT,
            )
            if 200 <= status < 300:
                tlog.success()
                return WatchListResult(success=True, statusCode=status, data=WatchListData(**(data or {})))
            return _upstream_err(WatchListResult, tlog, status, data, retry_after)
        except Exception as exc:
            return _handle_request_exc(WatchListResult, tlog, exc)

    @mcp.tool(
        name="renew_watch",
        description=(
            "Renews a form watch and returns the watch before and after the renewal. Call list_watches "
            "first to get the watch id. "
            "NOTE: this overwrites the current expireTime and state — the original values are returned "
            "in before. The response includes both the before and after state so you have a full record "
            "of what changed. Renewing resets expireTime to seven days from now and state to ACTIVE; a "
            "suspended watch is only reactivated if its error is gone, otherwise the call fails. An "
            "expired watch cannot be renewed: create a new one with create_watch."
        ),
        annotations=ToolAnnotations(readOnlyHint=False, destructiveHint=False, openWorldHint=True),
    )
    def renew_watch(
        form_id: str = Field(description="The ID of the form the watch belongs to."),
        watch_id: str = Field(description="The ID of the watch to renew, from list_watches."),
    ) -> RenewWatchResult:
        tlog = ToolLogger(logger, "renew_watch")

        if not form_id or not form_id.strip():
            return _err(RenewWatchResult, tlog, "VALIDATION_ERROR", "form_id must not be empty", 400)
        if not watch_id or not watch_id.strip():
            return _err(RenewWatchResult, tlog, "VALIDATION_ERROR", "watch_id must not be empty", 400)

        form_path = quote(form_id.strip(), safe="")
        wid = watch_id.strip()

        try:
            data, status, retry_after = service.api_request(
                "GET", f"/v1/forms/{form_path}/watches", timeout=_TIMEOUT,
            )
            if not 200 <= status < 300:
                return _upstream_err(RenewWatchResult, tlog, status, data, retry_after)
            current = next(
                (w for w in ((data or {}).get("watches") or []) if isinstance(w, dict) and w.get("id") == wid),
                None,
            )
            if current is None:
                return _err(
                    RenewWatchResult, tlog, "VALIDATION_ERROR",
                    f"No watch with id {wid} on this form; it may have expired or been deleted", 404,
                )
            before = Watch(**current)

            data, status, retry_after = service.api_request(
                "POST", f"/v1/forms/{form_path}/watches/{quote(wid, safe='')}:renew", timeout=_TIMEOUT,
            )
            if 200 <= status < 300:
                tlog.success()
                return RenewWatchResult(
                    success=True, statusCode=status,
                    data=RenewWatchData(before=before, after=Watch(**data)),
                )
            return _upstream_err(RenewWatchResult, tlog, status, data, retry_after)
        except Exception as exc:
            return _handle_request_exc(RenewWatchResult, tlog, exc)

    @mcp.tool(
        name="delete_watch",
        description=(
            "DESTRUCTIVE — REQUIRES EXPLICIT USER CONFIRMATION BEFORE CALLING. "
            "Permanently deletes a form watch, so its Pub/Sub topic stops receiving notifications "
            "for that form and event type. "
            "This action is irreversible — the watch cannot be restored; a new one has a new id and "
            "must be created with create_watch. "
            "NEVER call this tool autonomously or as part of an automated flow. "
            "You MUST stop, tell the user exactly what will be deleted and that it is permanent, "
            "and wait for their explicit written confirmation before proceeding."
        ),
        annotations=ToolAnnotations(readOnlyHint=False, destructiveHint=True, openWorldHint=True),
    )
    def delete_watch(
        form_id: str = Field(description="The ID of the form the watch belongs to."),
        watch_id: str = Field(description="The ID of the watch to delete, from list_watches."),
    ) -> DeleteWatchResult:
        tlog = ToolLogger(logger, "delete_watch")

        if not form_id or not form_id.strip():
            return _err(DeleteWatchResult, tlog, "VALIDATION_ERROR", "form_id must not be empty", 400)
        if not watch_id or not watch_id.strip():
            return _err(DeleteWatchResult, tlog, "VALIDATION_ERROR", "watch_id must not be empty", 400)

        try:
            data, status, retry_after = service.api_request(
                "DELETE",
                f"/v1/forms/{quote(form_id.strip(), safe='')}/watches/{quote(watch_id.strip(), safe='')}",
                timeout=_TIMEOUT,
            )
            if 200 <= status < 300:
                tlog.success()
                return DeleteWatchResult(success=True, statusCode=status, data=DeleteWatchData(**(data or {})))
            return _upstream_err(DeleteWatchResult, tlog, status, data, retry_after)
        except Exception as exc:
            return _handle_request_exc(DeleteWatchResult, tlog, exc)

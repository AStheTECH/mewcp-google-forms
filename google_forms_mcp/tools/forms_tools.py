"""Forms group: create_form, get_form, batch_update_form, set_form_publish_settings"""

import logging
from typing import Any
from urllib.parse import quote

from fastmcp import FastMCP
from mcp.types import ToolAnnotations
from pydantic import Field

from .. import service
from ..config import CONNECT_TIMEOUT, READ_TIMEOUT
from ..logging_utils import ToolLogger
from ..schemas.forms import (
    BatchUpdateFormData,
    BatchUpdateFormResult,
    CreateFormData,
    CreateFormResult,
    GetFormData,
    GetFormResult,
    SetFormPublishSettingsData,
    SetFormPublishSettingsResult,
)
from ._helpers import _err, _handle_request_exc, _upstream_err

logger = logging.getLogger("google-forms-mcp.tools.forms")

_TIMEOUT = (CONNECT_TIMEOUT, READ_TIMEOUT)


def register_forms_tools(mcp: FastMCP) -> None:

    @mcp.tool(
        name="create_form",
        description=(
            "Creates a new form from a title and optional document title and returns the new Form, "
            "including its formId. Only info.title and info.documentTitle are copied, so items, "
            "settings and the description must be added afterwards with batch_update_form. "
            "Unless unpublished is true, the form has so far been created already published and "
            "accepting responses, but check publishSettings in the result because Google may change "
            "that default; with unpublished true, publish it later with set_form_publish_settings. "
            "title is what responders see; the file name in Drive is document_title, which stays "
            "\"Untitled form\" if omitted, so set document_title too if the form must be found in Drive "
            "later. Remember the returned formId: this server cannot list or delete forms. To find "
            "forms that already exist, use the Google Drive server and search for files of type "
            "application/vnd.google-apps.form."
        ),
        annotations=ToolAnnotations(readOnlyHint=False, destructiveHint=False, openWorldHint=True),
    )
    def create_form(
        title: str = Field(description="Title of the form, visible to responders (sent as info.title)."),
        document_title: str | None = Field(
            default=None,
            description=(
                "File name of the form in Drive (sent as info.documentTitle); if omitted it stays "
                "\"Untitled form\" and Drive searches by title will not find the form. Can be set "
                "on create but cannot be changed later by batch_update_form."
            ),
        ),
        unpublished: bool | None = Field(
            default=None,
            description=(
                "If true, the form is created unpublished and doesn't accept responses. "
                "If false or omitted, the form is published and accepts responses."
            ),
        ),
    ) -> CreateFormResult:
        tlog = ToolLogger(logger, "create_form")

        if not title or not title.strip():
            return _err(CreateFormResult, tlog, "VALIDATION_ERROR", "title must not be empty", 400)

        info: dict[str, Any] = {"title": title}
        if document_title is not None:
            info["documentTitle"] = document_title
        params = {"unpublished": "true" if unpublished else "false"} if unpublished is not None else None

        try:
            data, status, retry_after = service.api_request(
                "POST", "/v1/forms", body={"info": info}, params=params, timeout=_TIMEOUT,
            )
            if 200 <= status < 300:
                tlog.success()
                return CreateFormResult(success=True, statusCode=status, data=CreateFormData(**data))
            return _upstream_err(CreateFormResult, tlog, status, data, retry_after)
        except Exception as exc:
            return _handle_request_exc(CreateFormResult, tlog, exc)

    @mcp.tool(
        name="get_form",
        description=(
            "Returns a form, including its info, settings, items (with itemId and questionId), "
            "revisionId, responderUri, linkedSheetId and publishSettings. Use its revisionId in "
            "batch_update_form write_control and its questionIds to read answers from responses; "
            "publishSettings is not set for legacy forms. The form_id is the id in the form's edit "
            "URL (docs.google.com/forms/d/<form_id>/edit) or the formId from create_form. This server "
            "cannot list forms: to find an existing form, use the Google Drive server and search for "
            "files of type application/vnd.google-apps.form. Boolean fields that are false are omitted from the output, "
            "so a missing isPublished or isAcceptingResponses means false."
        ),
        annotations=ToolAnnotations(readOnlyHint=True, destructiveHint=False, openWorldHint=True),
    )
    def get_form(
        form_id: str = Field(description="The form ID."),
    ) -> GetFormResult:
        tlog = ToolLogger(logger, "get_form")

        if not form_id or not form_id.strip():
            return _err(GetFormResult, tlog, "VALIDATION_ERROR", "form_id must not be empty", 400)

        try:
            data, status, retry_after = service.api_request(
                "GET", f"/v1/forms/{quote(form_id.strip(), safe='')}", timeout=_TIMEOUT,
            )
            if 200 <= status < 300:
                tlog.success()
                return GetFormResult(success=True, statusCode=status, data=GetFormData(**data))
            return _upstream_err(GetFormResult, tlog, status, data, retry_after)
        except Exception as exc:
            return _handle_request_exc(GetFormResult, tlog, exc)

    @mcp.tool(
        name="batch_update_form",
        description=(
            "Applies a batch of updates to a form (updateFormInfo, updateSettings, createItem, "
            "moveItem, deleteItem, updateItem) and returns the replies, optionally with the updated form. "
            "NOTE: this overwrites the current values of whatever the requests change, and by design "
            "it does not return the before-state; call get_form first for current item indexes and the "
            "revisionId, and pass that revisionId in write_control; a stale revisionId is checked against "
            "the revision you name, so a request can fail as invalid instead of as a revision mismatch. "
            "The batch is atomic: if any request is invalid nothing is applied. info.documentTitle "
            "cannot be changed here, and a quiz can only be created by setting "
            "settings.quizSettings.isQuiz to true on an existing form. Request examples: "
            "{\"updateFormInfo\": {\"info\": {\"description\": \"...\"}, \"updateMask\": \"description\"}}; "
            "{\"createItem\": {\"item\": {\"title\": \"Name\", \"questionItem\": {\"question\": "
            "{\"required\": true, \"textQuestion\": {}}}}, \"location\": {\"index\": 0}}}; "
            "{\"moveItem\": {\"originalLocation\": {\"index\": 2}, \"newLocation\": {\"index\": 0}}}; "
            "{\"updateItem\": {\"item\": {\"title\": \"New title\", \"questionItem\": {\"question\": "
            "{\"textQuestion\": {}}}}, \"location\": {\"index\": 0}, \"updateMask\": \"title\"}}; "
            "{\"deleteItem\": {\"location\": {\"index\": 0}}}. An updateItem item must keep the same "
            "kind (question stays a question), so always include its questionItem even when only changing "
            "the title, or Google rejects it as changing the item type; updateMask names the fields to change."
        ),
        annotations=ToolAnnotations(readOnlyHint=False, destructiveHint=False, openWorldHint=True),
    )
    def batch_update_form(
        form_id: str = Field(description="The form ID."),
        requests: list[dict] = Field(
            description=(
                "The update requests of this batch. Each object has exactly one of updateFormInfo, "
                "updateSettings, createItem, moveItem, deleteItem or updateItem; updateFormInfo and "
                "updateSettings need an updateMask (\"*\" updates every field), and deleteItem/updateItem "
                "address the item by location.index."
            ),
        ),
        include_form_in_response: bool | None = Field(
            default=None,
            description=(
                "Whether to return the updated form in the response. It is the form after the updates, "
                "not the state before. Omit to leave it out."
            ),
        ),
        write_control: dict | None = Field(
            default=None,
            description=(
                "Controls how the write is applied, with exactly one of requiredRevisionId (rejected with "
                "a 400 if the form is no longer at that revision) or targetRevisionId (changes are merged "
                "against later changes; rejected with a 400 if the revision is too far behind). "
                "Omit to apply the write without a revision check."
            ),
        ),
    ) -> BatchUpdateFormResult:
        tlog = ToolLogger(logger, "batch_update_form")

        if not form_id or not form_id.strip():
            return _err(BatchUpdateFormResult, tlog, "VALIDATION_ERROR", "form_id must not be empty", 400)
        if not requests:
            return _err(BatchUpdateFormResult, tlog, "VALIDATION_ERROR", "requests must not be empty", 400)

        body: dict[str, Any] = {"requests": requests}
        if include_form_in_response is not None:
            body["includeFormInResponse"] = include_form_in_response
        if write_control is not None:
            body["writeControl"] = write_control

        try:
            data, status, retry_after = service.api_request(
                "POST", f"/v1/forms/{quote(form_id.strip(), safe='')}:batchUpdate",
                body=body, timeout=_TIMEOUT,
            )
            if 200 <= status < 300:
                tlog.success()
                return BatchUpdateFormResult(
                    success=True, statusCode=status, data=BatchUpdateFormData(**data),
                )
            return _upstream_err(BatchUpdateFormResult, tlog, status, data, retry_after)
        except Exception as exc:
            return _handle_request_exc(BatchUpdateFormResult, tlog, exc)

    @mcp.tool(
        name="set_form_publish_settings",
        description=(
            "Updates the publish settings of a form and returns the formId and resulting publishSettings. "
            "NOTE: this overwrites the current publish settings named by update_mask, and the previous "
            "values are not returned. When updating publishState both isPublished and isAcceptingResponses "
            "must be set; isAcceptingResponses true with isPublished false returns an error, and "
            "legacy forms without publishSettings are not supported. False values are omitted from the "
            "returned publishSettings, so a missing isAcceptingResponses means false."
        ),
        annotations=ToolAnnotations(readOnlyHint=False, destructiveHint=False, openWorldHint=True),
    )
    def set_form_publish_settings(
        form_id: str = Field(description="The ID of the form, from the Form.formId field."),
        publish_settings: dict = Field(
            description=(
                "The desired publish settings to apply, e.g. "
                "{\"publishState\": {\"isPublished\": true, \"isAcceptingResponses\": true}}."
            ),
        ),
        update_mask: str | None = Field(
            default=None,
            description=(
                "The publishSettings fields to update, as a comma-separated field mask. Accepts "
                "\"publishState\" (updates or replaces all publishState settings) or \"*\" (all "
                "publishSettings fields). Omit to let the API apply its default."
            ),
        ),
    ) -> SetFormPublishSettingsResult:
        tlog = ToolLogger(logger, "set_form_publish_settings")

        if not form_id or not form_id.strip():
            return _err(
                SetFormPublishSettingsResult, tlog, "VALIDATION_ERROR", "form_id must not be empty", 400,
            )
        if not publish_settings:
            return _err(
                SetFormPublishSettingsResult, tlog, "VALIDATION_ERROR",
                "publish_settings must not be empty", 400,
            )

        body: dict[str, Any] = {"publishSettings": publish_settings}
        if update_mask is not None:
            body["updateMask"] = update_mask

        try:
            data, status, retry_after = service.api_request(
                "POST", f"/v1/forms/{quote(form_id.strip(), safe='')}:setPublishSettings",
                body=body, timeout=_TIMEOUT,
            )
            if 200 <= status < 300:
                tlog.success()
                return SetFormPublishSettingsResult(
                    success=True, statusCode=status, data=SetFormPublishSettingsData(**data),
                )
            return _upstream_err(SetFormPublishSettingsResult, tlog, status, data, retry_after)
        except Exception as exc:
            return _handle_request_exc(SetFormPublishSettingsResult, tlog, exc)

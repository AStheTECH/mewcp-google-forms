from pydantic import BaseModel, ConfigDict, Field

from ._base import ToolResult


class CreateFormData(BaseModel):
    model_config = ConfigDict(extra="allow")

    formId: str
    info: dict | None = None
    settings: dict | None = None
    items: list[dict] | None = None
    revisionId: str | None = Field(
        default=None,
        description="Opaque revision ID; pass it in write_control of batch_update_form.",
    )
    responderUri: str | None = None
    linkedSheetId: str | None = None
    publishSettings: dict | None = None


class CreateFormResult(ToolResult):
    data: CreateFormData | None = None


class GetFormData(BaseModel):
    model_config = ConfigDict(extra="allow")

    formId: str
    info: dict | None = None
    settings: dict | None = None
    items: list[dict] | None = None
    revisionId: str | None = Field(
        default=None,
        description="Opaque revision ID; pass it in write_control of batch_update_form.",
    )
    responderUri: str | None = None
    linkedSheetId: str | None = None
    publishSettings: dict | None = Field(
        default=None,
        description="Not set for legacy forms.",
    )


class GetFormResult(ToolResult):
    data: GetFormData | None = None


class BatchUpdateFormData(BaseModel):
    model_config = ConfigDict(extra="allow")

    form: dict | None = Field(
        default=None,
        description="The form after the updates; present only when include_form_in_response is true.",
    )
    replies: list[dict] | None = Field(
        default=None,
        description="One reply per request, in order; only createItem produces a non-empty reply.",
    )
    writeControl: dict | None = None


class BatchUpdateFormResult(ToolResult):
    data: BatchUpdateFormData | None = None


class SetFormPublishSettingsData(BaseModel):
    model_config = ConfigDict(extra="allow")

    formId: str
    publishSettings: dict | None = None


class SetFormPublishSettingsResult(ToolResult):
    data: SetFormPublishSettingsData | None = None

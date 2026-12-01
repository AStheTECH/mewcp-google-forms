from pydantic import BaseModel, ConfigDict, Field

from ._base import ToolResult


class Watch(BaseModel):
    model_config = ConfigDict(extra="allow")

    id: str | None = Field(default=None, description="The watch ID; pass it to renew_watch or delete_watch.")
    target: dict | None = Field(
        default=None,
        description="Where notifications are sent, e.g. {\"topic\": {\"topicName\": \"projects/...\"}}.",
    )
    eventType: str | None = Field(
        default=None,
        description="SCHEMA (form content and settings changes) or RESPONSES (submitted responses).",
    )
    createTime: str | None = Field(default=None, description="RFC 3339 timestamp of when the watch was created.")
    expireTime: str | None = Field(
        default=None,
        description="RFC 3339 timestamp of when the watch expires; each renew resets it to seven days ahead.",
    )
    errorType: str | None = Field(
        default=None,
        description=(
            "Most recent delivery error: PROJECT_NOT_AUTHORIZED, NO_USER_ACCESS or OTHER_ERRORS. "
            "renew_watch clears it if the error is gone."
        ),
    )
    state: str | None = Field(
        default=None,
        description="ACTIVE, or SUSPENDED after a delivery error; check errorType for details.",
    )


class CreateWatchData(Watch):
    pass


class CreateWatchResult(ToolResult):
    data: CreateWatchData | None = None


class WatchListData(BaseModel):
    model_config = ConfigDict(extra="allow")

    watches: list[Watch] = Field(default_factory=list)


class WatchListResult(ToolResult):
    data: WatchListData | None = None


class RenewWatchData(BaseModel):
    model_config = ConfigDict(extra="allow")

    before: Watch
    after: Watch


class RenewWatchResult(ToolResult):
    data: RenewWatchData | None = None


class DeleteWatchData(BaseModel):
    model_config = ConfigDict(extra="allow")


class DeleteWatchResult(ToolResult):
    data: DeleteWatchData | None = None

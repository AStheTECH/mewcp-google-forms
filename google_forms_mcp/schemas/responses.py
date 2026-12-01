from pydantic import BaseModel, ConfigDict, Field

from ._base import ToolResult


class GetResponseData(BaseModel):
    model_config = ConfigDict(extra="allow")

    formId: str | None = None
    responseId: str
    createTime: str | None = Field(
        default=None, description="RFC 3339 timestamp of the first submission."
    )
    lastSubmittedTime: str | None = Field(
        default=None,
        description="RFC 3339 timestamp of the most recent submission; does not track grade changes.",
    )
    respondentEmail: str | None = Field(
        default=None, description="Set only if the form collected the respondent's email."
    )
    answers: dict | None = Field(
        default=None, description="Answer objects keyed by questionId."
    )
    totalScore: float | None = Field(
        default=None,
        description="Set only for a graded quiz response.",
    )


class GetResponseResult(ToolResult):
    data: GetResponseData | None = None


class ResponseListData(BaseModel):
    model_config = ConfigDict(extra="allow")

    responses: list[dict] = Field(
        default_factory=list,
        description="Form responses; items do not include formId.",
    )
    nextPageToken: str | None = Field(
        default=None,
        description="Pass as page_token to fetch the next page; absent on the last page.",
    )


class ResponseListResult(ToolResult):
    data: ResponseListData | None = None

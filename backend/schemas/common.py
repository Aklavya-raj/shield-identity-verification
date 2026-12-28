from typing import Annotated

from pydantic import BaseModel, ConfigDict, Field


class RequestModel(BaseModel):
    """Unknown fields are refused, so private or real data is not silently accepted."""

    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)


class ResponseModel(BaseModel):
    model_config = ConfigDict(from_attributes=True)


StudentId = Annotated[str, Field(pattern=r"^stu_[0-9a-f]{32}$")]
KeyId = Annotated[str, Field(pattern=r"^key_[0-9a-f]{32}$")]
CredentialId = Annotated[str, Field(pattern=r"^crd_[0-9a-f]{32}$")]
SessionId = Annotated[str, Field(pattern=r"^ses_[0-9a-f]{32}$")]
ChallengeId = Annotated[str, Field(pattern=r"^chl_[0-9a-f]{32}$")]


class ErrorField(BaseModel):
    field: str
    message: str


class ErrorDetail(BaseModel):
    code: str
    message: str
    fields: list[ErrorField]


class ErrorBody(BaseModel):
    error: ErrorDetail

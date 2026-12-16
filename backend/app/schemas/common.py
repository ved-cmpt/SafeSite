"""Shared schema types."""

from __future__ import annotations

import re
import uuid
from typing import Annotated

from pydantic import AfterValidator, BaseModel, ConfigDict, Field

_CONTROL = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]")


def clean_text(value: str) -> str:
    """Strip control characters (keeping newlines and tabs) and surrounding whitespace."""
    return _CONTROL.sub("", value).strip()


def clean_line(value: str) -> str:
    return " ".join(clean_text(value).split())


ShortText = Annotated[str, AfterValidator(clean_line), Field(max_length=140)]
LongText = Annotated[str, AfterValidator(clean_text), Field(max_length=4000)]
Reason = Annotated[str, AfterValidator(clean_text), Field(max_length=1000)]


class ApiModel(BaseModel):
    model_config = ConfigDict(from_attributes=True)


class Page[T](ApiModel):
    items: list[T]
    total: int
    page: int
    page_size: int


class Ref(ApiModel):
    id: uuid.UUID
    name: str


class ErrorOut(BaseModel):
    code: str
    message: str
    field_errors: dict[str, str]
    request_id: str


class TransitionIn(BaseModel):
    action: Annotated[str, Field(min_length=2, max_length=40, pattern=r"^[a-z_]+$")]
    expected_version: int | None = Field(default=None, ge=1)
    reason: Reason = ""

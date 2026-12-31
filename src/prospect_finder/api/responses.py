from typing import Literal

from pydantic import BaseModel


class Success[T](BaseModel):
    success: Literal[True] = True
    message: str
    data: T
    error: None = None


class InvalidField(BaseModel):
    location: list[str | int]
    type: str


class ErrorDetail(BaseModel):
    code: str
    fields: list[InvalidField] | None = None


class Failure(BaseModel):
    success: Literal[False] = False
    message: str
    data: None = None
    error: ErrorDetail

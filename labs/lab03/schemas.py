from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field

from labs.lab03.config import (
    BULK_MAX_ITEMS,
    BULK_MIN_ITEMS,
    SQLITE_INT_MAX,
    VALUE_MIN,
)

Status = Literal["new", "in_progress", "done"]
PositiveId = Annotated[int, Field(strict=True, gt=0, le=SQLITE_INT_MAX)]


class InputModel(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")


class CategoryCreate(InputModel):
    name: str = Field(min_length=2, max_length=40, examples=["quarantine"])


class CategoryRead(BaseModel):
    id: int
    name: str


class RecordCreate(InputModel):
    code: str = Field(min_length=3, max_length=40, examples=["V06-TEST"])
    title: str = Field(
        min_length=3, max_length=120, examples=["Спостереження пошти тест"]
    )
    category_id: PositiveId = Field(examples=[1])
    value: int = Field(
        strict=True,
        ge=VALUE_MIN,
        le=SQLITE_INT_MAX,
        description="Кількість виявлених подій (events)",
        examples=[11],
    )
    status: Status


class RecordReplace(RecordCreate):
    pass


class RecordRead(BaseModel):
    id: int
    code: str
    title: str
    category_id: int
    value: int
    status: Status
    category_name: str


RecordBatch = Annotated[
    list[RecordCreate],
    Field(min_length=BULK_MIN_ITEMS, max_length=BULK_MAX_ITEMS),
]


class SeedCategory(InputModel):
    id: PositiveId
    name: str = Field(min_length=2, max_length=40)


class SeedData(InputModel):
    categories: list[SeedCategory] = Field(min_length=1)
    records: list[RecordCreate] = Field(min_length=1)


class PingRead(BaseModel):
    status: str


class StudentRead(BaseModel):
    student_name: str
    group_name: str
    variant_number: int


class ErrorRead(BaseModel):
    detail: str

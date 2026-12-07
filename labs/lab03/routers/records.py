from typing import Annotated

from fastapi import APIRouter, Path, Query, Response

from labs.lab03 import repository
from labs.lab03.config import (
    LIST_DEFAULT_LIMIT,
    LIST_MAX_LIMIT,
    SQLITE_INT_MAX,
    VALUE_MIN,
)
from labs.lab03.schemas import (
    ErrorRead,
    RecordBatch,
    RecordCreate,
    RecordRead,
    RecordReplace,
    Status,
)

router = APIRouter(prefix="/records", tags=["records"])

RecordId = Annotated[
    int, Path(gt=0, le=SQLITE_INT_MAX, description="Ідентифікатор запису")
]

NOT_FOUND = {
    404: {"model": ErrorRead, "description": "Запис або категорію не знайдено"}
}
CONFLICT = {409: {"model": ErrorRead, "description": "Дублікат code"}}


@router.get(
    "",
    response_model=list[RecordRead],
    summary="Список записів із фільтрами",
    description="Фільтри об'єднуються через AND, результат упорядковано за id.",
)
def list_records(
    category_id: Annotated[
        int | None,
        Query(gt=0, le=SQLITE_INT_MAX, description="Лише записи цієї категорії"),
    ] = None,
    status: Annotated[
        Status | None, Query(description="Лише записи з цим статусом")
    ] = None,
    min_value: Annotated[
        int | None,
        Query(
            ge=VALUE_MIN,
            le=SQLITE_INT_MAX,
            description="Мінімальна кількість подій (value >= min_value)",
        ),
    ] = None,
    q: Annotated[
        str | None,
        Query(
            min_length=1,
            max_length=120,
            description="Буквальний підрядок у title з урахуванням регістру",
        ),
    ] = None,
    limit: Annotated[
        int, Query(ge=1, le=LIST_MAX_LIMIT, description="Максимальна кількість")
    ] = LIST_DEFAULT_LIMIT,
    offset: Annotated[
        int,
        Query(ge=0, le=SQLITE_INT_MAX, description="Кількість пропущених записів"),
    ] = 0,
) -> list[dict]:
    return repository.list_records(category_id, status, min_value, q, limit, offset)


@router.post(
    "/bulk",
    response_model=list[RecordRead],
    status_code=201,
    summary="Пакетне створення записів",
    description="Зберігає всі записи пакета в одній транзакції або жодного.",
    responses={**NOT_FOUND, **CONFLICT},
)
def create_records_bulk(records: RecordBatch) -> list[dict]:
    return repository.create_records_bulk([item.model_dump() for item in records])


@router.get(
    "/{record_id}",
    response_model=RecordRead,
    summary="Отримати запис",
    responses={404: {"model": ErrorRead, "description": "Запис не знайдено"}},
)
def get_record(record_id: RecordId) -> dict:
    return repository.get_record(record_id)


@router.post(
    "",
    response_model=RecordRead,
    status_code=201,
    summary="Створити запис",
    responses={**NOT_FOUND, **CONFLICT},
)
def create_record(payload: RecordCreate) -> dict:
    return repository.create_record(payload.model_dump())


@router.put(
    "/{record_id}",
    response_model=RecordRead,
    summary="Повністю замінити змінювані поля запису",
    responses={**NOT_FOUND, **CONFLICT},
)
def replace_record(record_id: RecordId, payload: RecordReplace) -> dict:
    return repository.replace_record(record_id, payload.model_dump())


@router.delete(
    "/{record_id}",
    status_code=204,
    response_class=Response,
    summary="Видалити запис",
    responses={404: {"model": ErrorRead, "description": "Запис не знайдено"}},
)
def delete_record(record_id: RecordId) -> Response:
    repository.delete_record(record_id)
    return Response(status_code=204)

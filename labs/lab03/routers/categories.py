from typing import Annotated

from fastapi import APIRouter, Path, Response

from labs.lab03 import repository
from labs.lab03.config import SQLITE_INT_MAX
from labs.lab03.schemas import CategoryCreate, CategoryRead, ErrorRead

router = APIRouter(prefix="/categories", tags=["categories"])

CategoryId = Annotated[
    int, Path(gt=0, le=SQLITE_INT_MAX, description="Ідентифікатор категорії")
]


@router.get(
    "",
    response_model=list[CategoryRead],
    summary="Список категорій",
    description="Повертає всі категорії за зростанням id.",
)
def list_categories() -> list[dict]:
    return repository.list_categories()


@router.post(
    "",
    response_model=CategoryRead,
    status_code=201,
    summary="Створити категорію",
    responses={409: {"model": ErrorRead, "description": "Категорія вже існує"}},
)
def create_category(payload: CategoryCreate) -> dict:
    return repository.create_category(payload.name)


@router.delete(
    "/{category_id}",
    status_code=204,
    response_class=Response,
    summary="Видалити порожню категорію",
    responses={
        404: {"model": ErrorRead, "description": "Категорію не знайдено"},
        409: {"model": ErrorRead, "description": "Категорія містить записи"},
    },
)
def delete_category(category_id: CategoryId) -> Response:
    repository.delete_category(category_id)
    return Response(status_code=204)

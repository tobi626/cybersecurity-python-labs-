import sqlite3
from contextlib import closing
from typing import Any

from labs.lab03.database import get_connection

RECORD_SELECT = (
    "SELECT r.id, r.code, r.title, r.category_id, r.value, r.status, "
    "c.name AS category_name "
    "FROM records AS r JOIN categories AS c ON c.id = r.category_id"
)
RECORD_INSERT = (
    "INSERT INTO records (code, title, category_id, value, status) "
    "VALUES (?, ?, ?, ?, ?)"
)


class RepositoryError(Exception):
    pass


class NotFoundError(RepositoryError):
    pass


class ConflictError(RepositoryError):
    pass


def _connect() -> sqlite3.Connection:
    connection = get_connection()
    connection.row_factory = sqlite3.Row
    return connection


def _record_params(data: dict[str, Any]) -> tuple:
    return (
        data["code"],
        data["title"],
        data["category_id"],
        data["value"],
        data["status"],
    )


def _fetch_record(connection: sqlite3.Connection, record_id: int) -> dict[str, Any]:
    row = connection.execute(f"{RECORD_SELECT} WHERE r.id = ?", (record_id,)).fetchone()
    if row is None:
        raise NotFoundError("Запис не знайдено")
    return dict(row)


def _ensure_category(connection: sqlite3.Connection, category_id: int) -> None:
    row = connection.execute(
        "SELECT 1 FROM categories WHERE id = ?", (category_id,)
    ).fetchone()
    if row is None:
        raise NotFoundError(f"Категорію з id={category_id} не знайдено")


def _ensure_record(connection: sqlite3.Connection, record_id: int) -> None:
    row = connection.execute(
        "SELECT 1 FROM records WHERE id = ?", (record_id,)
    ).fetchone()
    if row is None:
        raise NotFoundError("Запис не знайдено")


def _code_conflict(code: str) -> ConflictError:
    return ConflictError(f"Запис із code '{code}' уже існує")


def list_categories() -> list[dict[str, Any]]:
    with closing(_connect()) as connection:
        rows = connection.execute(
            "SELECT id, name FROM categories ORDER BY id"
        ).fetchall()
    return [dict(row) for row in rows]


def create_category(name: str) -> dict[str, Any]:
    with closing(_connect()) as connection:
        try:
            with connection:
                cursor = connection.execute(
                    "INSERT INTO categories (name) VALUES (?)", (name,)
                )
        except sqlite3.IntegrityError as error:
            raise ConflictError(f"Категорія '{name}' уже існує") from error
        row = connection.execute(
            "SELECT id, name FROM categories WHERE id = ?", (cursor.lastrowid,)
        ).fetchone()
    return dict(row)


def delete_category(category_id: int) -> None:
    with closing(_connect()) as connection:
        try:
            with connection:
                _ensure_category(connection, category_id)
                used = connection.execute(
                    "SELECT 1 FROM records WHERE category_id = ? LIMIT 1",
                    (category_id,),
                ).fetchone()
                if used is not None:
                    raise ConflictError("Категорія містить записи")
                connection.execute(
                    "DELETE FROM categories WHERE id = ?", (category_id,)
                )
        except sqlite3.IntegrityError as error:
            raise ConflictError("Категорія містить записи") from error


def get_record(record_id: int) -> dict[str, Any]:
    with closing(_connect()) as connection:
        return _fetch_record(connection, record_id)


def list_records(
    category_id: int | None = None,
    status: str | None = None,
    min_value: int | None = None,
    q: str | None = None,
    limit: int = 20,
    offset: int = 0,
) -> list[dict[str, Any]]:
    clauses: list[str] = []
    params: list[Any] = []
    if category_id is not None:
        clauses.append("r.category_id = ?")
        params.append(category_id)
    if status is not None:
        clauses.append("r.status = ?")
        params.append(status)
    if min_value is not None:
        clauses.append("r.value >= ?")
        params.append(min_value)
    if q is not None:
        clauses.append("instr(r.title, ?) > 0")
        params.append(q)
    sql = RECORD_SELECT
    if clauses:
        sql += " WHERE " + " AND ".join(clauses)
    sql += " ORDER BY r.id LIMIT ? OFFSET ?"
    params.extend([limit, offset])
    with closing(_connect()) as connection:
        rows = connection.execute(sql, params).fetchall()
    return [dict(row) for row in rows]


def count_records() -> int:
    with closing(_connect()) as connection:
        return connection.execute("SELECT COUNT(*) FROM records").fetchone()[0]


def create_record(data: dict[str, Any]) -> dict[str, Any]:
    with closing(_connect()) as connection:
        try:
            with connection:
                _ensure_category(connection, data["category_id"])
                cursor = connection.execute(RECORD_INSERT, _record_params(data))
        except sqlite3.IntegrityError as error:
            raise _code_conflict(data["code"]) from error
        return _fetch_record(connection, cursor.lastrowid)


def replace_record(record_id: int, data: dict[str, Any]) -> dict[str, Any]:
    with closing(_connect()) as connection:
        try:
            with connection:
                _ensure_record(connection, record_id)
                _ensure_category(connection, data["category_id"])
                connection.execute(
                    "UPDATE records SET code = ?, title = ?, category_id = ?, "
                    "value = ?, status = ? WHERE id = ?",
                    (*_record_params(data), record_id),
                )
        except sqlite3.IntegrityError as error:
            raise _code_conflict(data["code"]) from error
        return _fetch_record(connection, record_id)


def delete_record(record_id: int) -> None:
    with closing(_connect()) as connection, connection:
        _ensure_record(connection, record_id)
        connection.execute("DELETE FROM records WHERE id = ?", (record_id,))


def create_records_bulk(items: list[dict[str, Any]]) -> list[dict[str, Any]]:
    seen: set = set()
    for item in items:
        if item["code"] in seen:
            raise ConflictError(f"code '{item['code']}' повторюється в пакеті")
        seen.add(item["code"])
    with closing(_connect()) as connection:
        created_ids: list[int] = []
        with connection:
            for item in items:
                _ensure_category(connection, item["category_id"])
                try:
                    cursor = connection.execute(RECORD_INSERT, _record_params(item))
                except sqlite3.IntegrityError as error:
                    raise _code_conflict(item["code"]) from error
                created_ids.append(cursor.lastrowid)
        return [_fetch_record(connection, record_id) for record_id in created_ids]

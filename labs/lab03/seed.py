import json
import sqlite3
import sys
from contextlib import closing
from pathlib import Path

from pydantic import ValidationError

from labs.lab03.database import get_connection, initialize_database
from labs.lab03.schemas import SeedData

SEED_PATH = Path(__file__).resolve().parent / "data" / "seed.json"


def load_seed(path: Path = SEED_PATH) -> SeedData:
    raw = json.loads(path.read_text(encoding="utf-8"))
    data = SeedData.model_validate(raw)
    category_ids = [category.id for category in data.categories]
    category_names = [category.name for category in data.categories]
    codes = [record.code for record in data.records]
    if len(set(category_ids)) != len(category_ids):
        raise ValueError("id категорій у seed.json повторюються")
    if len(set(category_names)) != len(category_names):
        raise ValueError("Назви категорій у seed.json повторюються")
    if len(set(codes)) != len(codes):
        raise ValueError("code записів у seed.json повторюються")
    unknown = {record.category_id for record in data.records} - set(category_ids)
    if unknown:
        raise ValueError(f"Записи посилаються на невідомі категорії: {sorted(unknown)}")
    return data


def seed_database(data: SeedData) -> bool:
    with closing(get_connection()) as connection:
        categories_count = connection.execute(
            "SELECT COUNT(*) FROM categories"
        ).fetchone()[0]
        records_count = connection.execute("SELECT COUNT(*) FROM records").fetchone()[0]
        if categories_count or records_count:
            return False
        with connection:
            connection.executemany(
                "INSERT INTO categories (id, name) VALUES (?, ?)",
                [(category.id, category.name) for category in data.categories],
            )
            connection.executemany(
                "INSERT INTO records (code, title, category_id, value, status) "
                "VALUES (?, ?, ?, ?, ?)",
                [
                    (
                        record.code,
                        record.title,
                        record.category_id,
                        record.value,
                        record.status,
                    )
                    for record in data.records
                ],
            )
    return True


def main() -> int:
    try:
        data = load_seed()
    except FileNotFoundError:
        print(f"Файл початкових даних не знайдено: {SEED_PATH.name}")
        return 1
    except json.JSONDecodeError as error:
        print(f"Некоректний JSON у seed.json: {error}")
        return 1
    except ValidationError as error:
        print(f"Початкові дані не пройшли перевірку:\n{error}")
        return 1
    except ValueError as error:
        print(f"Початкові дані некоректні: {error}")
        return 1
    try:
        initialize_database()
        inserted = seed_database(data)
    except sqlite3.IntegrityError as error:
        print(f"Початкові дані порушують обмеження бази, зміни скасовано: {error}")
        return 1
    except sqlite3.Error as error:
        print(f"Помилка роботи з базою даних: {error}")
        return 1
    if not inserted:
        print("База вже містить дані, повторне заповнення не виконано.")
        return 0
    print(
        f"Базу заповнено: категорій — {len(data.categories)}, "
        f"записів — {len(data.records)}."
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())

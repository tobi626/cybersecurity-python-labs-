from pathlib import Path

import pandas as pd
from bs4 import BeautifulSoup

CONTAINER_SELECTOR = "main#measurements"
CARD_SELECTOR = "article.measurement"
PAGE_FILES = ("page_1.html", "page_2.html")
RAW_COLUMNS = (
    "source_file",
    "card_index",
    "record_id",
    "observed_at",
    "group",
    "x",
    "y",
)


class PageStructureError(ValueError):
    """Сторінка не містить очікуваного контейнера або карток."""


def _field_text(card, selector: str) -> str:
    """Повертає текст поля картки без крайніх пробілів або порожній рядок."""
    element = card.select_one(selector)
    if element is None:
        return ""
    return element.get_text(" ", strip=True)


def parse_page(html: str, source_file: str) -> list[dict[str, object]]:
    """Перетворює текст HTML на первинні записи карток.

    Записи беруться лише з карток main#measurements article.measurement.
    Значення x і y лишаються рядками; відсутнє поле дає порожній рядок.
    """
    soup = BeautifulSoup(html, "html.parser")
    container = soup.select_one(CONTAINER_SELECTOR)
    if container is None:
        raise PageStructureError(
            f"{source_file}: не знайдено контейнер {CONTAINER_SELECTOR}"
        )
    cards = container.select(CARD_SELECTOR)
    if not cards:
        raise PageStructureError(
            f"{source_file}: у контейнері немає карток {CARD_SELECTOR}"
        )

    records = []
    for index, card in enumerate(cards, start=1):
        time_element = card.select_one("time")
        observed_at = "" if time_element is None else time_element.get("datetime", "")
        records.append(
            {
                "source_file": source_file,
                "card_index": index,
                "record_id": str(card.get("data-id", "")).strip(),
                "observed_at": str(observed_at).strip(),
                "group": _field_text(card, ".group"),
                "x": _field_text(card, ".x"),
                "y": _field_text(card, ".y"),
            }
        )
    return records


def read_pages(input_dir: Path) -> pd.DataFrame:
    """Читає page_1.html і page_2.html у UTF-8 та повертає первинну таблицю."""
    records: list[dict[str, object]] = []
    for name in PAGE_FILES:
        html = (Path(input_dir) / name).read_text(encoding="utf-8")
        records.extend(parse_page(html, name))
    return pd.DataFrame(records, columns=list(RAW_COLUMNS))

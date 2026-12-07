import argparse
import json
import re
import sys
from pathlib import Path
from typing import Any

import requests

from labs.lab04 import analysis, api_client
from shared.student import VARIANT_NUMBER

CVE_PATTERN = re.compile(r"CVE-[0-9]{4}-[0-9]{4,}")
VARIANT_MIN = 1
VARIANT_MAX = 15

EXIT_OK = 0
EXIT_DATA_ERROR = 1
EXIT_USAGE_ERROR = 2


def cve_identifier(value: str) -> str:
    """Тип argparse: приймає лише повний збіг із CVE-РРРР-NNNN..."""
    if not CVE_PATTERN.fullmatch(value):
        raise argparse.ArgumentTypeError(
            f"неправильний ідентифікатор {value!r}, очікується формат CVE-2021-44228"
        )
    return value


def build_parser() -> argparse.ArgumentParser:
    """Створює парсер аргументів командного рядка."""
    parser = argparse.ArgumentParser(
        prog="python -m labs.lab04.main",
        description="Перегляд запису NVD про вразливість і правило варіанта.",
    )
    parser.add_argument(
        "--cve", required=True, type=cve_identifier, help="ідентифікатор CVE"
    )
    parser.add_argument(
        "--input",
        type=Path,
        help="локальна відповідь NVD у JSON (без мережевого запиту)",
    )
    return parser


def load_response(path: Path) -> Any:
    """Читає UTF-8 JSON-файл із відповіддю NVD і повертає декодований об'єкт."""
    return json.loads(Path(path).read_text(encoding="utf-8"))


def _is_valid_variant(value: Any) -> bool:
    return (
        isinstance(value, int)
        and not isinstance(value, bool)
        and VARIANT_MIN <= value <= VARIANT_MAX
    )


def _error(message: str) -> None:
    print(f"Помилка: {message}", file=sys.stderr)


def _read_local(path: Path) -> tuple[Any, str | None]:
    """Повертає (дані, None) або (None, повідомлення про помилку файла)."""
    try:
        return load_response(path), None
    except FileNotFoundError:
        return None, f"файл {path} не знайдено"
    except UnicodeDecodeError:
        return None, f"файл {path} не є текстом у кодуванні UTF-8"
    except json.JSONDecodeError as error:
        return None, f"файл {path} містить неправильний JSON (рядок {error.lineno})"
    except OSError as error:
        return None, f"не вдалося прочитати файл {path} ({error.strerror})"


def _fetch_remote(cve_id: str) -> tuple[Any, str | None]:
    """Повертає (дані, None) або (None, повідомлення про мережеву помилку)."""
    try:
        return api_client.fetch_response(cve_id), None
    except requests.exceptions.Timeout:
        return None, "NVD не відповів у межах таймауту"
    except requests.exceptions.ConnectionError:
        return None, "не вдалося з'єднатися з NVD"
    except requests.exceptions.HTTPError as error:
        status = getattr(error.response, "status_code", None)
        return None, f"NVD повернув HTTP-помилку {status}"
    except api_client.UnexpectedStatusError as error:
        return None, f"NVD повернув неочікуваний HTTP-статус {error.status_code}"
    except requests.exceptions.JSONDecodeError:
        return None, "відповідь NVD не є коректним JSON"
    except requests.exceptions.RequestException as error:
        return None, f"запит до NVD не виконано ({type(error).__name__})"


def main(argv: list[str] | None = None) -> int:
    """Запускає утиліту й повертає код завершення (0, 1 або 2)."""
    variant = VARIANT_NUMBER
    if not _is_valid_variant(variant):
        _error(
            f"номер варіанта в shared/student.py має бути цілим числом "
            f"від {VARIANT_MIN} до {VARIANT_MAX}"
        )
        return EXIT_USAGE_ERROR

    args = build_parser().parse_args(argv)
    if args.input is not None:
        payload, problem = _read_local(args.input)
    else:
        payload, problem = _fetch_remote(args.cve)
    if problem is not None:
        _error(problem)
        return EXIT_DATA_ERROR

    try:
        record = analysis.extract_record(payload, args.cve)
        report = analysis.build_report(record, args.cve, variant)
    except ValueError as error:
        _error(f"дані NVD не відповідають очікуваній структурі: {error}")
        return EXIT_DATA_ERROR

    print(json.dumps(report, ensure_ascii=False, indent=2))
    return EXIT_OK


if __name__ == "__main__":
    raise SystemExit(main())

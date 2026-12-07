import argparse
import json
import sys
from pathlib import Path

from labs.lab05.analysis import (
    AnalysisResult,
    ComputationError,
    NoValidRowsError,
    analyze,
)
from labs.lab05.parsing import PageStructureError, read_pages
from shared.student import VARIANT_NUMBER

VARIANT_THRESHOLDS = {6: 20000}

EXIT_OK = 0
EXIT_ERROR = 1
EXIT_USAGE_ERROR = 2

OUTPUT_FILES = ("clean.csv", "rejected.csv", "group_summary.csv", "summary.json")


def build_parser() -> argparse.ArgumentParser:
    """Створює парсер аргументів командного рядка."""
    parser = argparse.ArgumentParser(
        prog="python -m labs.lab05.main",
        description="Парсинг HTML-сторінок і аналітичний звіт за варіантом.",
    )
    parser.add_argument(
        "--input-dir",
        required=True,
        type=Path,
        help="каталог із page_1.html і page_2.html",
    )
    parser.add_argument(
        "--output-dir",
        required=True,
        type=Path,
        help="новий або порожній каталог для результатів",
    )
    return parser


def render_outputs(result: AnalysisResult) -> dict[str, str]:
    """Готує вміст чотирьох вихідних файлів до запису."""
    return {
        "clean.csv": result.clean.to_csv(index=False, date_format="%Y-%m-%d"),
        "rejected.csv": result.rejected.to_csv(index=False),
        "group_summary.csv": result.group_summary.to_csv(index=False),
        "summary.json": json.dumps(
            result.summary, ensure_ascii=False, indent=2, allow_nan=False
        )
        + "\n",
    }


def write_outputs(output_dir: Path, contents: dict[str, str]) -> None:
    """Створює каталог результатів і записує файли у UTF-8."""
    output_dir.mkdir(parents=True, exist_ok=True)
    for name in OUTPUT_FILES:
        (output_dir / name).write_text(contents[name], encoding="utf-8")


def _error(message: str) -> None:
    print(f"Помилка: {message}", file=sys.stderr)


def _output_dir_problem(output_dir: Path) -> str | None:
    """Повертає причину, з якої каталог результатів не можна використати."""
    if not output_dir.exists():
        return None
    if not output_dir.is_dir():
        return f"{output_dir} існує і не є каталогом"
    if any(output_dir.iterdir()):
        return f"каталог {output_dir} не порожній; виберіть новий або порожній каталог"
    return None


def main(argv: list[str] | None = None) -> int:
    """Запускає обробку й повертає код завершення."""
    args = build_parser().parse_args(argv)
    variant = VARIANT_NUMBER
    if isinstance(variant, bool) or variant not in VARIANT_THRESHOLDS:
        _error(f"для варіанта {variant!r} не задано налаштувань")
        return EXIT_USAGE_ERROR
    threshold = VARIANT_THRESHOLDS[variant]

    problem = _output_dir_problem(args.output_dir)
    if problem is not None:
        _error(problem)
        return EXIT_ERROR

    try:
        raw = read_pages(args.input_dir)
        result = analyze(raw, threshold, variant)
        contents = render_outputs(result)
    except FileNotFoundError as error:
        _error(f"файл не знайдено: {error.filename}")
        return EXIT_ERROR
    except UnicodeDecodeError:
        _error(f"файл у {args.input_dir} не є текстом у кодуванні UTF-8")
        return EXIT_ERROR
    except PageStructureError as error:
        _error(f"неправильна структура сторінки: {error}")
        return EXIT_ERROR
    except NoValidRowsError as error:
        _error(f"{error} ({args.input_dir})")
        return EXIT_ERROR
    except ComputationError as error:
        _error(f"помилка обчислення: {error}")
        return EXIT_ERROR
    except OSError as error:
        _error(f"не вдалося прочитати {error.filename}: {error.strerror}")
        return EXIT_ERROR

    try:
        write_outputs(args.output_dir, contents)
    except OSError as error:
        _error(
            f"не вдалося записати {error.filename or args.output_dir}: "
            f"{error.strerror}; результат неповний"
        )
        return EXIT_ERROR

    quality = result.summary["quality"]
    print(
        f"Готово: карток — {quality['raw_count']}, чистих рядків — "
        f"{quality['clean_count']}. Результати записано в {args.output_dir}"
    )
    return EXIT_OK


if __name__ == "__main__":
    raise SystemExit(main())

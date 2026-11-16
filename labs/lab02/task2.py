from __future__ import annotations

import argparse
import json
import logging
import re
import sys
from collections import Counter
from collections.abc import Iterator, Sequence
from dataclasses import asdict, dataclass
from datetime import datetime, timezone
from pathlib import Path

logger = logging.getLogger("lab02.password_audit")

DEFAULT_WORDLIST = Path(__file__).parent / "data" / "data_v06" / "passwords.txt"
DEFAULT_OUTPUT = Path(__file__).parent / "data" / "mask_audit_report.json"
DEFAULT_MIN_LENGTH = 8
DEFAULT_TOP_MASKS = 5
DEFAULT_PROGRESS_EVERY = 10_000

CHAR_CLASSES = (
    ("u", re.compile(r"[A-ZА-ЯЁІЇЄҐ]")),
    ("l", re.compile(r"[a-zа-яёіїєґ]")),
    ("d", re.compile(r"[0-9]")),
)
RUN_PATTERN = re.compile(r"(.)\1*")
CLASS_NAMES = {"u": "Upper", "l": "Lower", "d": "Digit", "s": "Special"}
CLASS_ORDER = "ulds"


@dataclass(frozen=True)
class PasswordInfo:
    length: int
    mask: str
    structure: str
    category: str
    is_weak: bool


@dataclass
class MaskStat:
    mask: str
    count: int
    percent: float
    example: str


def char_class(char: str) -> str:
    for name, pattern in CHAR_CLASSES:
        if pattern.fullmatch(char):
            return name
    return "s"


def password_mask(password: str) -> str:
    return "".join(char_class(c) for c in password)


def collapse_mask(mask: str) -> str:
    return RUN_PATTERN.sub(r"\1", mask)


def mask_category(mask: str) -> str:
    present = [CLASS_NAMES[c] for c in CLASS_ORDER if c in mask]
    if len(present) == 1:
        return f"All-{present[0]}"
    return "-".join(present)


def analyze_password(password: str, min_length: int) -> PasswordInfo:
    mask = password_mask(password)
    return PasswordInfo(
        length=len(password),
        mask=mask,
        structure=collapse_mask(mask),
        category=mask_category(mask),
        is_weak=len(password) < min_length,
    )


def read_wordlist(path: Path) -> Iterator[str]:
    with path.open("r", encoding="utf-8") as handle:
        for line_no, line in enumerate(handle, start=1):
            password = line.rstrip("\r\n")
            if not password:
                logger.debug("Рядок %d порожній — пропущено", line_no)
                continue
            yield password


def mask_example(password: str) -> str:
    return password if len(password) <= 12 else password[:10] + "…"


class PasswordAuditor:
    def __init__(self, min_length: int, progress_every: int = DEFAULT_PROGRESS_EVERY):
        self.min_length = min_length
        self.progress_every = progress_every
        self.total = 0
        self.weak = 0
        self.total_length = 0
        self.min_len: int | None = None
        self.max_len = 0
        self.structures: Counter = Counter()
        self.categories: Counter = Counter()
        self.lengths: Counter = Counter()
        self.examples: dict[str, str] = {}
        self.category_examples: dict[str, str] = {}
        self.strong = 0

    def feed(self, passwords: Iterator[str]) -> None:
        for password in passwords:
            info = analyze_password(password, self.min_length)
            self.total += 1
            self.total_length += info.length
            self.max_len = max(self.max_len, info.length)
            self.min_len = (
                info.length if self.min_len is None else min(self.min_len, info.length)
            )
            self.lengths[info.length] += 1
            self.structures[info.structure] += 1
            self.categories[info.category] += 1
            self.examples.setdefault(info.structure, mask_example(password))
            self.category_examples.setdefault(info.category, mask_example(password))
            if info.is_weak:
                self.weak += 1
            elif len(set(info.mask)) == 4:
                self.strong += 1
            if self.total % self.progress_every == 0:
                logger.info("Оброблено %d паролів...", self.total)

    @property
    def average_length(self) -> float:
        return self.total_length / self.total if self.total else 0.0

    def percent(self, value: int) -> float:
        return round(value * 100 / self.total, 1) if self.total else 0.0

    def top(self, counter: Counter, examples: dict[str, str], n: int) -> list[MaskStat]:
        return [
            MaskStat(key, count, self.percent(count), examples[key])
            for (key, count) in counter.most_common(n)
        ]

    def report(self, source: Path, top_n: int) -> dict:
        return {
            "generated_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
            "source_file": str(source),
            "parameters": {"min_length": self.min_length, "top_masks": top_n},
            "summary": {
                "total_passwords": self.total,
                "weak_passwords": self.weak,
                "weak_percent": self.percent(self.weak),
                "strong_passwords": self.strong,
                "strong_percent": self.percent(self.strong),
                "average_length": round(self.average_length, 2),
                "min_length": self.min_len,
                "max_length": self.max_len,
                "unique_structure_masks": len(self.structures),
            },
            "top_structure_masks": [
                asdict(m) for m in self.top(self.structures, self.examples, top_n)
            ],
            "top_categories": [
                asdict(m)
                for m in self.top(self.categories, self.category_examples, top_n)
            ],
            "length_distribution": {
                str(k): v for (k, v) in sorted(self.lengths.items())
            },
        }


def print_summary(auditor: PasswordAuditor, top_n: int) -> None:
    t = auditor.total
    print("\n Password Dictionary Audit Summary")
    print(f"Total Passwords      : {t:,}")
    weak_label = f"Weak Passwords (<{auditor.min_length})"
    print(f"{weak_label:<21}: {auditor.weak:,} ({auditor.percent(auditor.weak)}%)")
    print(
        f"Strong (all 4 classes): {auditor.strong:,} ({auditor.percent(auditor.strong)}%)"
    )
    print(f"Average Length       : {auditor.average_length:.1f} characters")
    print(f"Length range         : {auditor.min_len}..{auditor.max_len}")
    print(f"\n Top-{top_n} Password Masks (u=Upper l=lower d=digit s=special) ")
    for i, m in enumerate(auditor.top(auditor.structures, auditor.examples, top_n), 1):
        label = f"{mask_category(m.mask)} ({m.mask})"
        print(f"{i}. {label:<36}: {m.count:,} ({m.percent}%) [e.g. {m.example}]")
    print(f"\n Top-{top_n} Character-Class Categories ")
    cats = auditor.top(auditor.categories, auditor.category_examples, top_n)
    for i, m in enumerate(cats, 1):
        print(f"{i}. {m.mask:<36}: {m.count:,} ({m.percent}%) [e.g. {m.example}]")


def positive_int(value: str) -> int:
    try:
        number = int(value)
    except ValueError:
        raise argparse.ArgumentTypeError(f"очікується ціле число, отримано {value!r}")
    if number <= 0:
        raise argparse.ArgumentTypeError(f"значення має бути > 0, отримано {number}")
    return number


def build_parser(parser: argparse.ArgumentParser | None = None):
    parser = parser or argparse.ArgumentParser(
        description="Аудитор надійності та масок словників паролів (варіант 6)"
    )
    parser.add_argument(
        "--wordlist",
        type=Path,
        default=DEFAULT_WORDLIST,
        help="шлях до словника паролів (один пароль на рядок, UTF-8)",
    )
    parser.add_argument(
        "--min-length",
        type=positive_int,
        default=DEFAULT_MIN_LENGTH,
        help=f"паролі коротші за це значення вважаються слабкими (дефолт: {DEFAULT_MIN_LENGTH})",
    )
    parser.add_argument(
        "--top-masks",
        type=positive_int,
        default=DEFAULT_TOP_MASKS,
        help=f"кількість найпоширеніших масок у звіті (дефолт: {DEFAULT_TOP_MASKS})",
    )
    parser.add_argument(
        "--output-stats",
        type=Path,
        default=DEFAULT_OUTPUT,
        help="шлях до JSON-файлу зі статистикою",
    )
    parser.add_argument(
        "--progress-every",
        type=positive_int,
        default=DEFAULT_PROGRESS_EVERY,
        help="як часто логувати прогрес (кількість паролів)",
    )
    parser.add_argument(
        "--log-level",
        default="INFO",
        choices=["DEBUG", "INFO", "WARNING", "ERROR"],
        help="рівень логування",
    )
    return parser


def setup_logging(level: str) -> None:
    logging.basicConfig(
        level=getattr(logging, level),
        format="[%(levelname)s] %(message)s",
        stream=sys.stdout,
    )


def run(args: argparse.Namespace) -> int:
    wordlist: Path = args.wordlist
    if not wordlist.exists():
        logger.error("Файл словника не знайдено: %s", wordlist)
        return 2
    if not wordlist.is_file():
        logger.error("Шлях не є файлом: %s", wordlist)
        return 2
    logger.info("Processing dictionary file %s using generators...", wordlist)
    auditor = PasswordAuditor(args.min_length, args.progress_every)
    try:
        auditor.feed(read_wordlist(wordlist))
    except UnicodeDecodeError as exc:
        logger.error("Файл не в кодуванні UTF-8 (%s): %s", wordlist, exc)
        return 3
    except OSError as exc:
        logger.error("Помилка читання %s: %s", wordlist, exc)
        return 3
    if auditor.total == 0:
        logger.error("Словник %s не містить жодного пароля", wordlist)
        return 4
    logger.info("Analyzed %s passwords.", f"{auditor.total:,}")
    if auditor.percent(auditor.weak) >= 30:
        logger.warning(
            "Високий відсоток слабких паролів: %s%%", auditor.percent(auditor.weak)
        )
    print_summary(auditor, args.top_masks)
    report = auditor.report(wordlist, args.top_masks)
    output: Path = args.output_stats
    try:
        output.parent.mkdir(parents=True, exist_ok=True)
        output.write_text(
            json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8"
        )
    except OSError as exc:
        logger.error("Не вдалося записати звіт %s: %s", output, exc)
        return 5
    print()
    logger.info("Dictionary statistics saved to %s", output)
    return 0


def main(argv: Sequence[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    setup_logging(args.log_level)
    return run(args)


if __name__ == "__main__":
    sys.exit(main())
